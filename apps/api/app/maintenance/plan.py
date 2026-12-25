"""Decides what a table of the lake needs. Work that does not pay off is not done."""

from datetime import datetime, timedelta
from typing import Literal

from ..db.lake import MaintenanceRun
from .numbers import Numbers

Action = Literal["merge", "expire", "clean"]
MERGE: Action = "merge"  # many small files into few large ones, without the rows that were replaced
EXPIRE: Action = "expire"  # forget old versions of the table, and delete the files that only they need
CLEAN: Action = "clean"  # delete files that no version knows, such as those of a job that was lost while it wrote

QUEUED, RUNNING, SUCCEEDED, FAILED = "queued", "running", "succeeded", "failed"

SMALL = 32 * 1024**2  # bytes
_MANY_DELETES = 0.1  # of the rows
_PAUSES = {MERGE: timedelta(0), EXPIRE: timedelta(days=1), CLEAN: timedelta(days=1)}
_AFTER_A_FAILURE = timedelta(hours=6)


def needed(
    now: Numbers, last: dict[str, MaintenanceRun], at: datetime, new_files: int, keep: timedelta
) -> Action | None:
    """The one thing to do next, or nothing. `last` has the newest ended run of each action."""
    wanted: list[tuple[Action, bool]] = [
        (MERGE, now.new_files + now.new_delete_files >= new_files and (_small(now) or many_deletes(now))),
        (EXPIRE, now.oldest_ms is not None and now.oldest_ms < (at - keep).timestamp() * 1000),
        (CLEAN, EXPIRE in last and last[EXPIRE].status == SUCCEEDED),  # so the table is not a new one
    ]
    return next((action for action, is_needed in wanted if is_needed and _may_start(action, last, at)), None)


def many_deletes(now: Numbers) -> bool:
    """Then large files are written again too. For a few replaced rows that would be too much work."""
    return now.deletes > 0 and now.deletes >= now.rows * _MANY_DELETES


def _small(now: Numbers) -> bool:
    return now.new_files > 0 and now.new_bytes / now.new_files < SMALL


def _may_start(action: Action, last: dict[str, MaintenanceRun], at: datetime) -> bool:
    if (run := last.get(action)) is None or run.ended_at is None:
        return True
    return at - run.ended_at >= (_AFTER_A_FAILURE if run.status == FAILED else _PAUSES[action])
