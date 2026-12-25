"""Compare what two versions of a job have made of the same input."""

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

from ..ingestion.changes import COPIED_AT

_EXAMPLES = 20

Row = dict[str, Any]
Message = tuple[bytes | None, bytes | None]  # the key, and the row or None when the row was deleted


@dataclass
class Difference:
    """`same`, `changed` and so on count rows. Without a key, a changed row is one missing and one new row."""

    rows: int  # of the new version
    same: int = 0
    changed: int = 0
    missing: int = 0  # only the old version has them
    added: int = 0  # only the new version has them
    columns: dict[str, int] = field(default_factory=dict)  # in how many rows a column has changed
    new_columns: list[str] = field(default_factory=list)
    gone_columns: list[str] = field(default_factory=list)
    examples: list[dict[str, Row | None]] = field(default_factory=list)  # each with "old" and "new"

    def as_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Results:
    """What one version has written, with the columns and the key of its table."""

    columns: list[str]
    key: list[str]
    messages: list[Message]

    def rows(self) -> list[Row]:
        """With a key, only the last row of each one counts."""
        if not self.key:
            return [json.loads(row) for _, row in self.messages if row]
        last = dict(self.messages)
        return [json.loads(row) for row in last.values() if row]


def alone(new: Results) -> Difference:
    """There is no other version to compare with."""
    rows = new.rows()
    return Difference(rows=len(rows), examples=[{"old": None, "new": row} for row in rows[:_EXAMPLES]])


def compare(old: Results, new: Results) -> Difference:
    """Only by the columns that both have. The time of copying is always another one."""
    both = [name for name in new.columns if name in old.columns and name != COPIED_AT]
    difference = Difference(
        rows=0,
        new_columns=[name for name in new.columns if name not in old.columns],
        gone_columns=[name for name in old.columns if name not in new.columns],
    )
    before, after = _only(old.rows(), both), _only(new.rows(), both)
    difference.rows = len(after)
    if new.key and new.key == old.key:
        _by_key(difference, before, after, new.key)
    else:
        _as_a_whole(difference, before, after)
    return difference


def _by_key(difference: Difference, before: list[Row], after: list[Row], key: list[str]) -> None:
    olds = {_text({name: row.get(name) for name in key}): row for row in before}
    news = {_text({name: row.get(name) for name in key}): row for row in after}
    for which in olds | news:
        old, new = olds.get(which), news.get(which)
        if old and new and all(_equal(old.get(name), new[name]) for name in new):
            difference.same += 1
            continue
        if old is None:
            difference.added += 1
        elif new is None:
            difference.missing += 1
        else:
            difference.changed += 1
            for name in new:
                if not _equal(old.get(name), new[name]):
                    difference.columns[name] = difference.columns.get(name, 0) + 1
        if len(difference.examples) < _EXAMPLES:
            difference.examples.append({"old": old, "new": new})


def _as_a_whole(difference: Difference, before: list[Row], after: list[Row]) -> None:
    olds, news = (
        Counter(_text({name: _rounded(row[name]) for name in row}) for row in rows) for rows in (before, after)
    )
    missing, added = olds - news, news - olds
    difference.missing, difference.added = missing.total(), added.total()
    difference.same = difference.rows - difference.added
    half = _EXAMPLES // 2
    difference.examples = [{"old": json.loads(row), "new": None} for row in list(missing.elements())[:half]]
    difference.examples += [{"old": None, "new": json.loads(row)} for row in list(added.elements())[:half]]


def _equal(old: Any, new: Any) -> bool:
    return old == new or _rounded(old) == _rounded(new)


def _rounded(value: Any) -> Any:
    """The last digits of a sum depend on the order of the rows, and that is never the same twice."""
    return float(f"{value:.11g}") if isinstance(value, float) else value


def _only(rows: Iterable[Row], columns: list[str]) -> list[Row]:
    return [{name: row.get(name) for name in columns} for row in rows]


def _text(row: Row) -> str:
    return json.dumps(row, sort_keys=True)
