"""Turn Flink's long stack traces into one sentence and a place in the SQL."""

import json
import re

_NAME = r"(?:[\w$]+\.)+[\w$]*(?:Exception|Error|Throwable)"
_CAUSE = re.compile(rf"^(?:Caused by: )?{_NAME}: (.+?)(?=^\tat |^Caused by: |^\s*\.\.\. |\Z)", re.M | re.S)
_PLACE = re.compile(r"(?:From|At|at) line (\d+), column (\d+)(?: to line \d+, column \d+)?:?\s*")
_CLEARER = {
    "is not a parent ancestor of end snapshot": "The versions of the table in the lake that this job has not read yet "
    "are gone, because it did not run for too long. Deploy it from the start of the table",
}
_EXPECTED = re.compile(r"\s*Was expecting.*", re.S)


class FlinkError(Exception):
    """`from_statement`: Flink refused the SQL. Otherwise a part of the cluster does not answer."""

    def __init__(
        self, message: str, line: int | None = None, column: int | None = None, from_statement: bool = False
    ) -> None:
        super().__init__(message)
        self.message = message
        self.from_statement = from_statement
        self.line = line
        self.column = column


def from_gateway(body: str) -> FlinkError:
    try:
        text = "\n".join(json.loads(body)["errors"])
    except (ValueError, KeyError, TypeError):
        text = body
    return from_trace(text)


def from_trace(text: str) -> FlinkError:
    """The last cause says what is really wrong. The first one that names a place says where."""
    causes = [cause.strip() for cause in _CAUSE.findall(text)] or [text.strip().split("\n")[0]]
    placed = [match for match in map(_PLACE.search, causes) if match]
    message = _EXPECTED.sub("", _PLACE.sub("", causes[-1])).strip().rstrip(".") or "Flink could not run this"
    message = next((clear for part, clear in _CLEARER.items() if part in message), message)
    if not placed:
        return FlinkError(message, from_statement=True)
    return FlinkError(message, int(placed[-1][1]), int(placed[-1][2]), from_statement=True)
