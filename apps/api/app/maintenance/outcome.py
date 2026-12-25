"""Did the work go well? Flink says that the job has finished, also when Iceberg could not do it.

Iceberg writes the truth into the log of the worker only, and not for all work in the same words.
"""

import re
from dataclasses import dataclass

_RESULT = re.compile(r"TaskResult\{.*?success=(true|false), exceptions=\[(.*?)\]", re.DOTALL)
_EXPIRED = "Successfully finished expiring snapshots"
_NOT_EXPIRED = re.compile(r"Failed to expiring snapshots.*(?:\n(.*))?")
_DELETED = re.compile(r"Deleted (?:only )?(\d+)(?: of (\d+))? files from table")


@dataclass(frozen=True)
class Outcome:
    problem: str  # empty: it went well
    deleted_files: int


def outcome(lines: list[str]) -> Outcome:
    log = "\n".join(lines)
    tries = _DELETED.findall(log)
    return Outcome(_problem(log, tries), sum(int(deleted) for deleted, _ in tries))


def _problem(log: str, tries: list[tuple[str, str]]) -> str:
    if failed := _NOT_EXPIRED.search(log):
        return _first_line(failed[1])
    results = _RESULT.findall(log)
    if results and results[-1][0] == "false":
        return _first_line(results[-1][1])
    if not results and _EXPIRED not in log:
        return "The log of the worker does not say how it ended"
    if tries and tries[-1][1]:  # it tries more than once, so only the last time counts
        return "Not all files could be deleted. The next cleaning tries it again"
    return ""


def _first_line(error: str) -> str:
    return error.strip().split("\n")[0][:500] or "Iceberg could not do it"
