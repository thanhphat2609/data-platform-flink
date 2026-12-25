"""Column types of the lake. Iceberg has fewer types than Flink, so a column gets the nearest one that loses nothing."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

_TOKEN = re.compile(r"\s*(?:`([^`]+)`|([A-Za-z_]\w*)|(\d+)|([<>(),]))")
_SAME = {
    "BOOLEAN": "boolean",
    "INT": "int",
    "BIGINT": "long",
    "FLOAT": "float",
    "DOUBLE": "double",
    "DATE": "date",
    "STRING": "string",
    "BYTES": "binary",
    "TIME(0)": "time",
    "TIMESTAMP(6)": "timestamp",
    "TIMESTAMP_LTZ(6)": "timestamptz",
}
_NEAREST = {
    "TINYINT": "INT",
    "SMALLINT": "INT",
    "INTEGER": "INT",
    "CHAR": "STRING",
    "VARCHAR": "STRING",
    "BINARY": "BYTES",
    "VARBINARY": "BYTES",
    "TIME": "TIME(0)",
    "TIMESTAMP": "TIMESTAMP(6)",
    "TIMESTAMP_LTZ": "TIMESTAMP_LTZ(6)",
}
_WIDER = {("INT", "BIGINT"), ("FLOAT", "DOUBLE")}
_KEYS = {"BOOLEAN", "INT", "BIGINT", "DATE", "STRING", "BYTES", "TIME(0)", "TIMESTAMP(6)", "TIMESTAMP_LTZ(6)"}

Column = dict[str, str]  # {"name": ..., "type": ...}


@dataclass(frozen=True)
class LakeType:
    name: str  # as Flink writes it, without the types inside: "BIGINT", "DECIMAL", "ROW"
    numbers: tuple[int, ...] = ()  # of a DECIMAL
    inside: tuple[tuple[str, "LakeType"], ...] = ()  # the types inside, with the names that a ROW gives them

    def __str__(self) -> str:
        if self.name == "DECIMAL":
            return f"DECIMAL({self.numbers[0]}, {self.numbers[1]})"
        if self.name == "ROW":
            return f"ROW<{', '.join(f'`{name}` {kind}' for name, kind in self.inside)}>"
        return f"{self.name}<{', '.join(str(kind) for _, kind in self.inside)}>" if self.inside else self.name

    def iceberg(self, ids: Iterator[int]) -> str | dict[str, Any]:
        """As the catalog writes it. Every field inside gets a number of its own."""
        if self.name == "DECIMAL":
            return f"decimal({self.numbers[0]},{self.numbers[1]})"
        numbered = [(next(ids), name, kind.iceberg(ids)) for name, kind in self.inside]
        if self.name == "ROW":
            fields = [{"id": place, "name": name, "type": kind, "required": False} for place, name, kind in numbered]
            return {"type": "struct", "fields": fields}
        if self.name == "ARRAY":
            [(place, _, kind)] = numbered
            return {"type": "list", "element-id": place, "element": kind, "element-required": False}
        if self.name == "MAP":
            [(key_id, _, key), (value_id, _, value)] = numbered
            kinds = {"key-id": key_id, "key": key, "value-id": value_id, "value": value}
            return {"type": "map", **kinds, "value-required": False}
        return _SAME[self.name]


def lake_type(written: str) -> LakeType:
    """ValueError if the lake cannot store it."""
    reader = _Reader(written)
    found = reader.type()
    reader.must_be_over()
    return found


def lake_columns(columns: list[Column]) -> list[Column]:
    return [{"name": column["name"], "type": str(lake_type(column["type"]))} for column in columns]


def can_be_key(written: str) -> bool:
    kind = lake_type(written)
    return kind.name in _KEYS or kind.name == "DECIMAL"


def after_change(stored: str, source: str) -> str | None:
    """The type of a lake column once its source has another type, or None if the new values do not fit into it."""
    old, new = lake_type(stored), lake_type(source)
    if old == new or (new.name, old.name) in _WIDER:
        return stored
    if (old.name, new.name) in _WIDER:
        return str(new)
    if old.name == new.name == "DECIMAL" and old.numbers[1] == new.numbers[1]:
        return str(max(old, new, key=lambda kind: kind.numbers[0]))
    return None


class _Reader:
    def __init__(self, written: str) -> None:
        self._written = written
        self._tokens: list[tuple[str, bool]] = []  # the text, and whether it was in quotes
        place = 0
        text = written.rstrip()
        while place < len(text):
            found = _TOKEN.match(text, place)
            if not found:
                raise self._wrong()
            self._tokens.append((next(filter(None, found.groups())), found[1] is not None))
            place = found.end()

    def type(self) -> LakeType:
        name = self._next().upper()
        if name in ("ARRAY", "MAP"):
            self._expect("<")
            inside = [("", self.type())]
            if name == "MAP":
                self._expect(",")
                inside.append(("", self.type()))
            self._expect(">")
            found = LakeType(name, inside=tuple(inside))
        elif name == "ROW":
            self._expect("<")
            fields = [(self._next(), self.type())]
            while self._skip(","):
                fields.append((self._next(), self.type()))
            self._expect(">")
            found = LakeType(name, inside=tuple(fields))
        else:
            numbers = self._numbers()
            if self._skip("WITH"):
                for word in ("LOCAL", "TIME", "ZONE"):
                    self._expect(word)
                name += "_LTZ"
            found = self._plain(name, numbers)
        if self._skip("NOT"):
            self._expect("NULL")
        return found

    def must_be_over(self) -> None:
        if self._tokens:
            raise self._wrong()

    def _plain(self, name: str, numbers: tuple[int, ...]) -> LakeType:
        if name in ("DECIMAL", "NUMERIC", "DEC"):
            return LakeType("DECIMAL", (*numbers, *(10, 0)[len(numbers) :])[:2])
        name = _NEAREST.get(name, name)
        if name not in _SAME:
            raise self._wrong()
        return LakeType(name)

    def _numbers(self) -> tuple[int, ...]:
        found: list[int] = []
        if self._skip("("):
            while not self._skip(")"):
                text = self._next()
                if text.isdigit():
                    found.append(int(text))
                elif text != ",":
                    raise self._wrong()
        return tuple(found)

    def _next(self) -> str:
        if not self._tokens:
            raise self._wrong()
        return self._tokens.pop(0)[0]

    def _skip(self, text: str) -> bool:
        if self._tokens and not self._tokens[0][1] and self._tokens[0][0].upper() == text:
            self._tokens.pop(0)
            return True
        return False

    def _expect(self, text: str) -> None:
        if not self._skip(text):
            raise self._wrong()

    def _wrong(self) -> ValueError:
        return ValueError(f"The lake cannot store the type {self._written}")
