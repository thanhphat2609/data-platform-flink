"""What a test sends to Flink. Nothing of it writes into the table of the job."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..db.models import Job, JobVersion, StreamTable
from ..db.trials import Trial
from ..flink.statements import names
from ..functions.store import code_of
from ..jobs import store
from ..jobs.statements import Script, create_tables, query_of, script
from ..tables.ddl import Ddl, Stretch


class NotTestable(Exception):
    pass


@dataclass(frozen=True)
class Side:
    """One of the two versions of a test."""

    number: int
    topic: str  # it writes here, and not into the table of the job
    cluster: str
    parallelism: int
    columns: list[str]
    key: list[str]
    bounded: Script  # over one part of the input, and then it ends
    endless: Script | None  # as it would really run, to try the saved state. None: see `why_no_state`


def topics_of(trial_id: str) -> list[str]:
    return [f"data-platform-flink-test-{trial_id}-{which}" for which in ("old", "new")]


def flink_name(trial: Trial, job: Job, number: int) -> str:
    """The id makes it possible to find what is left of a test."""
    return f"test of {job.name} v{number} [{trial.id}]"


def topics_read(db: Session, trial: Trial) -> set[str]:
    """By both versions."""
    found = set()
    for number in filter(None, (trial.version, trial.against)):
        version = db.get_one(JobVersion, (trial.job_id, number))
        tables = store.tables_of(db, query_of(version), version.output)
        found |= {table.topic for table in tables if table.topic and table.name != version.output}
    return found


def side(db: Session, ddl: Ddl, trial: Trial, number: int, topic: str, stretch: Stretch) -> Side:
    job, version = db.get_one(Job, trial.job_id), db.get_one(JobVersion, (trial.job_id, number))
    query = query_of(version)
    if version.output in names(query.sql, query.python):
        raise NotTestable(f"Version {number} reads the table that it writes to, so it cannot be tested")
    tables = store.tables_of(db, query, version.output)
    output = next((table for table in tables if table.name == version.output), None)
    if output is None:
        raise NotTestable(f"Version {number} writes into {version.output}, which is not there any more")
    sources = [table for table in tables if table is not output]
    scratch = ddl.create(_scratch(output, topic))
    bounded = [scratch, *(ddl.create_bounded(table, stretch) for table in sources)]
    name, functions = flink_name(trial, job, number), code_of(db, version.functions)
    endless = None
    if output.topic:
        followed = create_tables(ddl, sources, "", "stream", group=f"data-platform-flink-test-{trial.id}")
        endless = script(name, version, [scratch, *followed], functions)
    return Side(
        number=number,
        topic=topic,
        cluster=query.cluster,
        parallelism=version.parallelism,
        columns=version.output_columns or [column["name"] for column in output.columns],
        key=output.key_columns,
        bounded=script(name, version, bounded, functions),
        endless=endless,
    )


def _scratch(output: StreamTable, topic: str) -> StreamTable:
    """A topic with the columns and the key of the real table. It is never saved."""
    return StreamTable(name=output.name, topic=topic, columns=output.columns, key_columns=output.key_columns)
