"""What has changed in a source, and what a copy makes of it."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from ..flink.errors import FlinkError
from ..lake.types import Column, after_change, lake_type

COPIED_AT = "_ingested_at"
Known = dict[str, str | None]  # the type of each column. None: Flink cannot read it


@dataclass(frozen=True)
class Change:
    column: str
    kind: Literal["gone", "type", "new"]
    before: str | None
    now: str | None

    @property
    def breaks(self) -> bool:
        """The copy would go on with wrong or missing values."""
        return self.kind != "new"

    def __str__(self) -> str:
        if self.kind == "gone":
            return f"{self.column} is gone"
        return f"{self.column} is new" if self.kind == "new" else f"{self.column} was {self.before} and is {self.now}"


def compare(known: Known, now: Known, copied: Iterable[str]) -> list[Change]:
    """A column that is not copied may change as it likes."""
    found = []
    for name in copied:
        if name not in now:
            found.append(Change(name, "gone", known.get(name), None))
        elif now[name] != known.get(name):
            found.append(Change(name, "type", known.get(name), now[name]))
    return found + [Change(name, "new", None, kind) for name, kind in now.items() if kind and name not in known]


@dataclass(frozen=True)
class Accepted:
    """The columns of both tables after somebody has accepted the changes."""

    source: list[Column]
    lake: list[Column]


def accept(changes: list[Change], source: list[Column], lake: list[Column], key: list[str]) -> Accepted:
    """FlinkError if the copy cannot go on, because the key is not the same any more."""
    read, stored = types_of(source), types_of(lake)
    for change in changes:
        kept = result(change, stored)
        if kept is None:
            if change.column in key:
                raise FlinkError(f"{change}. It is a part of the key, so make a new copy", from_statement=True)
            read.pop(change.column, None)
        else:
            read[change.column] = change.now or ""
            stored[change.column] = kept
    if not read:
        raise FlinkError("None of the columns is there any more. Make a new copy", from_statement=True)
    return Accepted(_columns(read), _columns(stored))


def result(change: Change, stored: dict[str, str]) -> str | None:
    """The type in the lake that takes the new values, or None: the column is left out from now on."""
    if change.now is None:
        return None
    try:
        if change.column in stored:  # also a new column with the name of one that was left out before
            return after_change(stored[change.column], change.now)
        return str(lake_type(change.now))
    except ValueError:
        return None


def query(source: str, columns: list[Column], lake: list[Column]) -> str:
    """The copy, as SQL. A column that is left out stays in the lake, and is empty in new rows."""
    read = types_of(columns)

    def line(column: Column) -> str:
        if column["name"] == COPIED_AT:
            return f"  CURRENT_TIMESTAMP AS `{COPIED_AT}`"
        if column["name"] in read:
            return f"  `{column['name']}`"
        return f"  CAST(NULL AS {column['type']}) AS `{column['name']}`"

    return "SELECT\n" + ",\n".join(map(line, lake)) + f"\nFROM {source}"


def types_of(columns: list[Column]) -> dict[str, str]:
    return {column["name"]: column["type"] for column in columns}


def _columns(types: dict[str, str]) -> list[Column]:
    return [{"name": name, "type": kind} for name, kind in types.items()]
