"""Which tables a database has, and their columns.

Flink itself asks. So a connection that works here also works for the jobs: the same driver, from the same machines.
"""

from typing import Any

from pydantic import BaseModel

from ..db.models import Connection
from ..flink.gateway import Gateway
from ..jobs.statements import BATCH
from ..tables.ddl import create_table, text
from . import jdbc
from .types import mysql_type, sqlserver_type

_WHERE = ["`TABLE_SCHEMA` STRING", "`TABLE_NAME` STRING"]
_COLUMNS = [*_WHERE, "`COLUMN_NAME` STRING", "`ORDINAL_POSITION` {position}"]
_MYSQL_COLUMNS = [*_COLUMNS, "`COLUMN_TYPE` STRING", "`COLUMN_KEY` STRING"]
_SQLSERVER_COLUMNS = [
    *_COLUMNS,
    "`DATA_TYPE` STRING",
    "`NUMERIC_PRECISION` SMALLINT",
    "`NUMERIC_SCALE` INT",
    "`DATETIME_PRECISION` SMALLINT",
]
_KEYS = [*_WHERE, "`CONSTRAINT_NAME` STRING", "`COLUMN_NAME` STRING"]
_CONSTRAINTS = [*_WHERE, "`CONSTRAINT_NAME` STRING", "`CONSTRAINT_TYPE` STRING"]


class DatabaseTable(BaseModel):
    columns: list[dict[str, str]]
    key_columns: list[str]
    skipped: list[str]  # columns with a type that Flink cannot read


async def tables(gateway: Gateway, connection: Connection, password: str) -> list[str]:
    view = _view(connection, "TABLES", _WHERE, password)
    rows = await _ask(gateway, [view], f"SELECT * FROM `TABLES`{_mine(connection)}")
    return sorted(name if connection.kind == "mysql" else f"{schema}.{name}" for schema, name in rows)


async def describe(gateway: Gateway, connection: Connection, password: str, table: str) -> DatabaseTable:
    schema, _, name = table.rpartition(".")
    where = f" WHERE `TABLE_SCHEMA` = {text(schema or connection.database)} AND `TABLE_NAME` = {text(name)}"
    if connection.kind == "mysql":
        view = _view(connection, "COLUMNS", _fill(_MYSQL_COLUMNS, "BIGINT"), password)
        rows = sorted(await _ask(gateway, [view], f"SELECT * FROM `COLUMNS`{where}"), key=lambda row: row[3])
        types = {row[2]: mysql_type(row[4]) for row in rows}
        key = [row[2] for row in rows if row[5] == "PRI"]
    else:
        views = [
            _view(connection, "COLUMNS", _fill(_SQLSERVER_COLUMNS, "INT"), password),
            _view(connection, "KEY_COLUMN_USAGE", _KEYS, password),
            _view(connection, "TABLE_CONSTRAINTS", _CONSTRAINTS, password),
        ]
        rows = sorted(await _ask(gateway, views, f"SELECT * FROM `COLUMNS`{where}"), key=lambda row: row[3])
        types = {row[2]: sqlserver_type(*row[4:]) for row in rows}
        primary = f"SELECT `CONSTRAINT_NAME` FROM `TABLE_CONSTRAINTS`{where} AND `CONSTRAINT_TYPE` = 'PRIMARY KEY'"
        keys = f"SELECT `COLUMN_NAME` FROM `KEY_COLUMN_USAGE`{where} AND `CONSTRAINT_NAME` IN ({primary})"
        found = {row[0] for row in await _ask(gateway, views, keys)}
        key = [column for column in types if column in found]
    return DatabaseTable(
        columns=[{"name": column, "type": kind} for column, kind in types.items() if kind],
        key_columns=key if all(types[column] for column in key) else [],
        skipped=[column for column, kind in types.items() if not kind],
    )


def _view(connection: Connection, name: str, columns: list[str], password: str) -> str:
    return create_table(name, columns, jdbc.catalog_options(connection, name, password))


def _mine(connection: Connection) -> str:
    """One MySQL server shows the tables of all of its databases."""
    return f" WHERE `TABLE_SCHEMA` = {text(connection.database)}" if connection.kind == "mysql" else ""


def _fill(columns: list[str], position: str) -> list[str]:
    return [column.format(position=position) for column in columns]


async def _ask(gateway: Gateway, views: list[str], sql: str) -> list[list[Any]]:
    async with gateway.session(BATCH) as session:
        for view in views:
            await session.run(view)
        return [row for page in await session.run(sql) for _, row in page.changes]
