"""The tasks of a batch job: which comes after which, and the SQL of each for one period."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from ..db.models import BatchJob, Run, StreamTable, TaskRun
from ..flink.statements import NotAllowed
from ..jobs.statements import BATCH, Script, create_tables
from ..tables.ddl import Ddl

_VALUE = re.compile(r"\{\{\s*(\w*)\s*\}\}")


class WrongTasks(NotAllowed):
    pass


def in_order(after: dict[str, list[str]]) -> list[str]:
    """Names of tasks, each after the ones it depends on. `after` says for each task which come before it."""
    if unknown := {name for names in after.values() for name in names} - after.keys():
        raise WrongTasks(f"There is no task {min(unknown)}")
    done: list[str] = []
    while len(done) < len(after):
        ready = [name for name, before in after.items() if name not in done and set(before) <= set(done)]
        if not ready:
            raise WrongTasks(f"These tasks wait for each other: {', '.join(n for n in after if n not in done)}")
        done += ready
    return done


def fill(sql: str, start: datetime, end: datetime, zone: str) -> str:
    """Put the period of the run into the SQL, in the time zone of the job."""
    local_start, local_end = (moment.astimezone(ZoneInfo(zone)) for moment in (start, end))
    values = {
        "start": f"TIMESTAMP '{local_start:%Y-%m-%d %H:%M:%S}'",
        "end": f"TIMESTAMP '{local_end:%Y-%m-%d %H:%M:%S}'",
        "day": f"DATE '{local_start:%Y-%m-%d}'",
    }

    def value(found: re.Match[str]) -> str:
        if found[1] not in values:
            raise WrongTasks(f"{found[0]} is not known. Use {{{{ start }}}}, {{{{ end }}}} or {{{{ day }}}}")
        return values[found[1]]

    return _VALUE.sub(value, sql)


def flink_id(task: TaskRun) -> str:
    """At the end of the name in Flink, to find the job again after a restart of this server."""
    return f"[{task.id}-{task.attempt}]"


def script(
    job: BatchJob, run: Run, task: TaskRun, wanted: dict, tables: list[StreamTable], functions: dict[str, str], ddl: Ddl
) -> Script:
    return Script(
        settings={
            **BATCH,
            "pipeline.name": f"{job.name}: {task.name} {flink_id(task)}",
            "parallelism.default": str(wanted["parallelism"]),
            "table.local-time-zone": job.time_zone,
            "restart-strategy.type": "none",  # the platform tries again itself, and shows each time
        },
        tables=create_tables(ddl, tables, wanted["output"], "batch"),
        sql=fill(wanted["sql"], run.period_start, run.period_end, job.time_zone),
        python="",
        functions=functions,
        output=wanted["output"],
        replace=wanted.get("replace", False),  # tasks from before this choice do not have it
    )
