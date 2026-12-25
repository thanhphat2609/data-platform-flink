"""From a saved table to Flink's CREATE TABLE. Options are written here only: a user never types them."""

import re
import time
from dataclasses import dataclass
from typing import Literal

from ..connections import cdc, jdbc
from ..connections.secrets import Secrets
from ..db.models import StreamTable
from ..lake.options import Lake, follow

NAME = re.compile(r"[a-z][a-z0-9_]{0,62}")
FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_\-]{0,127}")
TOPIC = re.compile(r"[A-Za-z0-9._\-]{1,249}")
DATABASE_TABLE = re.compile(r"[\w$ \-]{1,128}(\.[\w$ \-]{1,128})?")
_TYPE = re.compile(r"[A-Za-z][\w<>(),` ]{0,2000}")

ReadFrom = Literal["earliest", "latest", "15m", "1h", "24h"]
# What reads or writes a table: a worksheet, a streaming job or a batch job. Only a streaming job follows changes.
Use = Literal["live", "stream", "batch"]


@dataclass(frozen=True)
class Stretch:
    """A part of the input, so that two jobs read exactly the same, and end.

    A topic ends at a fixed place, not at a time: a message can arrive later than its time says.
    """

    start: int | None  # in milliseconds. None: from the oldest message
    end: int  # in milliseconds, for the version of a table in the lake
    ends: dict[str, dict[int, int]]  # topic → partition → the first message that is not read any more

    @classmethod
    def until_now(cls, read_from: ReadFrom, ends: dict[str, dict[int, int]]) -> "Stretch":
        return cls(_since(read_from), int(time.time() * 1000), ends)


_BACK = {"15m": 15 * 60, "1h": 3600, "24h": 24 * 3600}


def check_type(written: str) -> str:
    """Only characters that types are made of, and no bracket that closes the column list early."""
    if not _TYPE.fullmatch(written):
        raise ValueError(f"Not a type: {written}")
    depth = 0
    for character in written:
        depth += (character in "(<") - (character in ")>")
        if depth < 0:
            raise ValueError(f"Brackets do not match in the type {written}")
    if depth or written.count("`") % 2:
        raise ValueError(f"Brackets or quotes do not match in the type {written}")
    return written


@dataclass(frozen=True)
class Ddl:
    """Writes the CREATE TABLE of every saved table. `kafka` is the address of Kafka."""

    kafka: str
    secrets: Secrets
    lake: Lake

    def create(self, table: StreamTable, read_from: ReadFrom = "latest", group: str = "", use: Use = "live") -> str:
        """`group` is the name under which Kafka's tools show how far a job has read."""
        return self._create(table, self._options(table, read_from, group, use))

    def create_bounded(self, table: StreamTable, stretch: Stretch) -> str:
        """To read a part of a topic. Other tables, and topics with a key, are read as a whole."""
        if table.topic:
            return self._create(table, self._kafka(table, _part(table, stretch)))
        options = self._options(table, "earliest", "", "live")
        return self._create(table, {**options, **({"as-of-timestamp": str(stretch.end)} if table.lake else {})})

    @staticmethod
    def _create(table: StreamTable, options: dict[str, str]) -> str:
        lines = [f"`{column['name']}` {column['type']}" for column in table.columns]
        if table.time_column:
            late = _interval(table.late_seconds)
            lines.append(f"WATERMARK FOR `{table.time_column}` AS `{table.time_column}` - {late}")
        if table.key_columns:
            lines.append(f"PRIMARY KEY ({', '.join(f'`{name}`' for name in table.key_columns)}) NOT ENFORCED")
        return create_table(table.name, lines, options)

    def _options(self, table: StreamTable, read_from: ReadFrom, group: str, use: Use) -> dict[str, str]:
        if table.lake:
            followed = use == "stream" and not table.key_columns
            return {**self.lake.options(table.name), **(follow(read_from, _since(read_from)) if followed else {})}
        if table.connection:
            password = self.secrets.unlock(table.connection.password)
            followed = use == "stream" and table.connection.follow and table.key_columns
            return (cdc if followed else jdbc).options(table.connection, table.database_table or "", password)
        # A batch job reads a topic from its start to the message that is the newest one when the job starts.
        batch = use == "batch"
        start = "earliest" if batch else read_from
        reading = {} if table.key_columns else _start(_since(start), start == "latest")
        named = {"properties.group.id": group} if group else {}
        return self._kafka(table, {**named, **reading, **({"scan.bounded.mode": "latest-offset"} if batch else {})})

    def _kafka(self, table: StreamTable, reading: dict[str, str]) -> dict[str, str]:
        return {
            "topic": table.topic or "",
            "properties.bootstrap.servers": self.kafka,
            **(_latest_of_each_key() if table.key_columns else {"connector": "kafka", **_json()}),
            **reading,
        }


def create_table(name: str, lines: list[str], options: dict[str, str]) -> str:
    written = ",\n  ".join(f"'{key}' = {text(value)}" for key, value in options.items())
    body = ",\n  ".join(lines)
    return f"CREATE TEMPORARY TABLE `{name}` (\n  {body}\n) WITH (\n  {written}\n)"


def text(value: str) -> str:
    """A text in SQL."""
    return "'" + value.replace("'", "''") + "'"


def _interval(seconds: int) -> str:
    """Written with days, because Flink takes no more than three digits of seconds."""
    minutes, second = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    day, hour = divmod(hours, 24)
    return f"INTERVAL '{day} {hour:02}:{minute:02}:{second:02}' DAY TO SECOND"


def _json(prefix: str = "") -> dict[str, str]:
    return {
        f"{prefix}format": "json",
        f"{prefix}json.timestamp-format.standard": "ISO-8601",
        f"{prefix}json.ignore-parse-errors": "true",  # one bad message must not stop a query
    }


def _latest_of_each_key() -> dict[str, str]:
    """This connector always reads the whole topic: only then it knows the row of every key."""
    return {"connector": "upsert-kafka", **_json("key."), **_json("value.")}


def _since(read_from: ReadFrom) -> int | None:
    """In milliseconds. None for a start that is not a moment."""
    return int((time.time() - _BACK[read_from]) * 1000) if read_from in _BACK else None


def _start(since: int | None, latest: bool = False) -> dict[str, str]:
    if since:
        return {"scan.startup.mode": "timestamp", "scan.startup.timestamp-millis": str(since)}
    return {"scan.startup.mode": "latest-offset" if latest else "earliest-offset"}


def _part(table: StreamTable, stretch: Stretch) -> dict[str, str]:
    places = stretch.ends[table.topic or ""].items()
    end = ";".join(f"partition:{partition},offset:{offset}" for partition, offset in places)
    return {
        **({} if table.key_columns else _start(stretch.start)),
        "scan.bounded.mode": "specific-offsets",
        "scan.bounded.specific-offsets": end,
    }
