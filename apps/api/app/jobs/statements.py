"""From a version of a job to the statements and settings that start it on Flink."""

import time
from dataclasses import dataclass, field

from ..db.models import Deployment, Job, JobVersion, StreamTable
from ..tables.ddl import ReadFrom, create_table


@dataclass(frozen=True)
class Start:
    """Where a deployment starts: from the state of an earlier one, or without state from a place in the topic."""

    state_of: str | None = None  # the id of a deployment
    read_from: ReadFrom = "earliest"


@dataclass(frozen=True)
class Script:
    settings: dict[str, str]
    tables: list[str] = field(default_factory=list)
    insert: str = ""


def flink_name(job: Job, deployment: Deployment) -> str:
    """The id makes it possible to find a job again after a restart of this server."""
    return f"{job.name} v{deployment.version} [{deployment.id}]"


def insert(sql: str, output: str) -> str:
    """The SQL stays on lines of its own, so that Flink's line numbers are the user's, plus one."""
    return f"INSERT INTO `{output}`\n{sql}"


def script(
    job: Job,
    version: JobVersion,
    deployment: Deployment,
    tables: list[StreamTable],
    state_path: str | None,
    read_from: ReadFrom,
    bootstrap: str,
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
    group, now = f"data-platform-flink-{job.id}", time.time()
    return Script(
        settings=settings,
        tables=[create_table(table, bootstrap, read_from, now, group) for table in tables],
        insert=insert(version.sql, version.output),
    )
