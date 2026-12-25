"""Has the content of a Kafka topic changed? A topic has no list of columns, so its newest messages are asked."""

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from ..lake.types import Column, lake_type
from ..tables.infer import columns_of, type_of
from .changes import Known

_LOCAL = r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?"
_TEXTS = {
    "DATE": re.compile(r"\d{4}-\d\d-\d\d"),
    "TIME(0)": re.compile(r"\d\d:\d\d(:\d\d(\.\d+)?)?Z?"),
    "TIMESTAMP(6)": re.compile(_LOCAL),
    "TIMESTAMP_LTZ(6)": re.compile(_LOCAL + "Z"),
}


def look(messages: list[bytes], copied: list[Column], known: Known) -> Known:
    """The columns as they are now. One counts as changed when most of its newest values cannot be read any more.

    A field that is missing everywhere is no change: it may be one that is only sometimes there.
    """
    rows = [row for row in map(_row, messages) if row]
    now = {
        **known,
        **{column["name"]: column["type"] for column in columns_of(messages) if column["name"] not in known},
    }
    for column in copied:
        values = [row[column["name"]] for row in rows if row.get(column["name"]) is not None]
        unreadable = [value for value in values if not _fits(value, column["type"])]
        if len(unreadable) * 2 > len(values):
            now[column["name"]] = type_of(unreadable)
    return now


def _row(message: bytes) -> dict[str, Any]:
    try:
        found = json.loads(message)
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def _fits(value: Any, written: str) -> bool:
    """Would Flink read this value as this type? It is not as strict as JSON: "12" is a number for it."""
    kind = lake_type(written).name
    if kind in ("ROW", "MAP"):
        return isinstance(value, dict)
    if kind == "ARRAY":
        return isinstance(value, list)
    if kind in ("STRING", "BYTES"):
        return True
    if kind == "BOOLEAN":
        return isinstance(value, bool) or str(value).lower() in ("true", "false")
    if kind in _TEXTS:
        return isinstance(value, str) and _TEXTS[kind].fullmatch(value) is not None
    return not isinstance(value, bool) and _is_number(str(value), whole=kind in ("INT", "BIGINT"))


def _is_number(text: str, whole: bool) -> bool:
    try:
        number = Decimal(text)
    except InvalidOperation:
        return False
    return not whole or number == number.to_integral_value()
