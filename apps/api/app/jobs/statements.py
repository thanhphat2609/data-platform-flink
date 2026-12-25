"""From a version of a job to what is sent to Flink to start it."""

from dataclasses import dataclass, field
from typing import Any

from ..db.models import Deployment, Job, JobVersion, StreamTable
from ..tables.ddl import Ddl, ReadFrom, Use

BATCH = {"execution.runtime-mode": "batch"}

# The clusters that run jobs.
JOBS = "jobs"
PYTHON = "python"


@dataclass(frozen=True)
class Query:
    """What a job computes: one SELECT, or Python with a function job(t_env) that returns a table."""

    sql: str
    python: str = ""
    functions: dict[str, int] = field(default_factory=dict)  # the versions of the Python functions that it calls

    @property
    def cluster(self) -> str:
        return PYTHON if self.python or self.functions else JOBS


@dataclass(frozen=True)
class Start:
    """Where a deployment starts: from the state of an earlier one, or without state from a place in the topic."""

    state_of: str | None = None  # the id of a deployment
    read_from: ReadFrom = "earliest"


@dataclass(frozen=True)
class Script:
    """Everything that Flink needs."""

    settings: dict[str, str]
    tables: list[str]  # CREATE TABLE statements
    sql: str
    python: str
    functions: dict[str, str]  # the code of each function
    output: str
    # The columns that the table had when the query was saved. It may have got more since then.
    output_columns: list[str] = field(default_factory=list)


def query_of(version: JobVersion) -> Query:
    return Query(version.sql, version.python, version.functions)


def query_of_task(task: dict[str, Any]) -> Query:
    """Of a task of a batch job."""
    return Query(task["sql"], functions=task["functions"])


def create_tables(
    ddl: Ddl, tables: list[StreamTable], output: str, use: Use, read_from: ReadFrom = "earliest", group: str = ""
) -> list[str]:
    """What a job writes to is never followed."""
    return [
        ddl.create(table, read_from, group, "live" if table.name == output and use == "stream" else use)
        for table in tables
    ]


def flink_name(job: Job, deployment: Deployment) -> str:
    """The id makes it possible to find a job again after a restart of this server."""
    return f"{job.name} v{deployment.version} [{deployment.id}]"


def script(
    job: Job,
    version: JobVersion,
    deployment: Deployment,
    tables: list[StreamTable],
    functions: dict[str, str],
    state_path: str | None,
    read_from: ReadFrom,
    ddl: Ddl,
) -> Script:
    settings = {
        "pipeline.name": flink_name(job, deployment),
        "parallelism.default": str(version.parallelism),
        "table.exec.state.ttl": f"{version.forget_after_days} d",
        # Without this, one quiet Kafka partition holds back every time window.
        "table.exec.source.idle-timeout": "60 s",
    }
    if state_path:
        settings["execution.state-recovery.path"] = state_path
    return Script(
        settings=settings,
        tables=create_tables(ddl, tables, version.output, "stream", read_from, f"data-platform-flink-{job.id}"),
        sql=version.sql,
        python=version.python,
        functions=functions,
        output=version.output,
        output_columns=version.output_columns,
    )
