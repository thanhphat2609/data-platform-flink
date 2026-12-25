"""Guess the columns of a topic from some of its messages."""

import json
import re
from typing import Any

_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z")
_DATE = re.compile(r"\d{4}-\d\d-\d\d")


def columns_of(messages: list[bytes]) -> list[dict[str, str]]:
    """Columns of the JSON objects among the messages, in the order they first appear."""
    seen: dict[str, list[Any]] = {}
    for message in messages:
        try:
            value = json.loads(message)
        except ValueError:
            continue
        if isinstance(value, dict):
            for name, item in value.items():
                seen.setdefault(name, []).append(item)
    return [{"name": name, "type": type_of(values)} for name, values in seen.items()]


def type_of(values: list[Any]) -> str:
    """The narrowest type that fits all values. STRING fits everything."""
    values = [value for value in values if value is not None]
    if not values:
        return "STRING"
    if all(isinstance(value, bool) for value in values):
        return "BOOLEAN"
    if any(isinstance(value, bool) for value in values):
        return "STRING"
    if all(isinstance(value, int) for value in values):
        return "BIGINT"
    if all(isinstance(value, int | float) for value in values):
        return "DOUBLE"
    if all(isinstance(value, str) for value in values):
        return _text_type(values)
    if all(isinstance(value, list) for value in values):
        return f"ARRAY<{type_of([item for value in values for item in value])}>"
    if all(isinstance(value, dict) for value in values):
        return _row_type(values)
    return "STRING"


def _text_type(values: list[str]) -> str:
    if all(_TIME.fullmatch(value) for value in values):
        return "TIMESTAMP_LTZ(3)"
    if all(_DATE.fullmatch(value) for value in values):
        return "DATE"
    return "STRING"


def _row_type(values: list[dict[str, Any]]) -> str:
    names = list(dict.fromkeys(name for value in values for name in value if "`" not in name))
    if not names:
        return "STRING"
    return "ROW<" + ", ".join(f"`{n}` {type_of([value.get(n) for value in values])}" for n in names) + ">"
