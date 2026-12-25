"""Tables: Kafka topics, and tables of databases, that SQL can read."""

import asyncio
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Connection, StreamTable
from ..jobs.store import jobs_with
from ..operations.audit import record
from ..tables.ddl import DATABASE_TABLE, FIELD, NAME, TOPIC, check_type
from ..tables.infer import columns_of
from .deps import Db, Editor, Me, Platform, must_be_theirs

router = APIRouter(tags=["tables"])


class Column(BaseModel):
    name: str
    type: str

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        if not FIELD.fullmatch(value):
            raise ValueError(f"The column name {value!r} may only have letters, digits, - and _")
        return value

    @field_validator("type")
    @classmethod
    def _type(cls, value: str) -> str:
        return check_type(value.strip())


class TableInput(BaseModel):
    name: str
    description: str = Field("", max_length=500)
    topic: str | None = None  # this, or the next two
    connection_id: str | None = None
    database_table: str | None = None
    columns: list[Column] = Field(min_length=1, max_length=500)
    time_column: str | None = None
    late_seconds: int = Field(5, ge=0, le=86400)
    key_columns: list[str] = Field([], max_length=20)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        if not NAME.fullmatch(value):
            raise ValueError("The name starts with a small letter; then small letters, digits and _")
        return value

    @field_validator("topic")
    @classmethod
    def _topic(cls, value: str | None) -> str | None:
        if value is not None and not TOPIC.fullmatch(value):
            raise ValueError("This is not the name of a Kafka topic")
        return value

    @field_validator("database_table")
    @classmethod
    def _database_table(cls, value: str | None) -> str | None:
        if value is not None and not DATABASE_TABLE.fullmatch(value):
            raise ValueError("The name of the database table may only have letters, digits, spaces, $, - and _")
        return value

    @model_validator(mode="after")
    def _together(self) -> "TableInput":
        if (self.topic is None) == (self.connection_id is None or self.database_table is None):
            raise ValueError("Choose a Kafka topic, or a table of a database")
        if self.topic is None and self.time_column:
            raise ValueError("Only a Kafka topic has a time column")
        types = {column.name: column.type for column in self.columns}
        if len(types) != len(self.columns):
            raise ValueError("Two columns have the same name")
        if self.time_column and not types.get(self.time_column, "").upper().startswith("TIMESTAMP"):
            raise ValueError("The time column must be one of the columns, with a TIMESTAMP type")
        if len(set(self.key_columns)) != len(self.key_columns) or not types.keys() >= set(self.key_columns):
            raise ValueError("The key must be some of the columns")
        return self


class NewTable(TableInput):
    create_topic: bool = False  # for the results of a job: the topic does not exist yet


class TableOut(TableInput):
    model_config = ConfigDict(from_attributes=True)
    id: str
    team: str
    created_by: str
    updated_at: datetime


class Topic(BaseModel):
    name: str
    tables: list[str]


class Preview(BaseModel):
    columns: list[Column]
    messages: list[str]


@router.get("/tables")
def list_tables(_: Me, db: Db) -> list[TableOut]:
    return [TableOut.model_validate(table) for table in db.scalars(select(StreamTable).order_by(StreamTable.name))]


@router.post("/tables", status_code=201)
async def create(body: NewTable, me: Editor, db: Db, platform: Platform) -> TableOut:
    if db.scalar(select(StreamTable).where(StreamTable.name == body.name)):
        raise HTTPException(409, f"There is already a table {body.name}")
    _connection_exists(body, db)
    if body.create_topic and body.topic in await asyncio.to_thread(platform.topics.names):
        raise HTTPException(409, f"There is already a topic {body.topic}. Add it under Tables, or take another name")
    table = StreamTable(created_by=me.email, team=me.team, **body.model_dump(exclude={"create_topic"}))
    if body.connection_id:
        table.connection = db.get_one(Connection, body.connection_id)
    await _check(table, platform)
    if body.create_topic and body.topic:
        size = platform.settings.topic_partitions, platform.settings.topic_replication
        await asyncio.to_thread(platform.topics.create, body.topic, *size, bool(body.key_columns))
    record(
        db,
        me,
        "added",
        f"table {table.name}",
        f"topic {body.topic}" if body.topic else f"database table {body.database_table}",
    )
    return _save(table, db)


@router.put("/tables/{table_id}")
async def change(table_id: str, body: TableInput, me: Editor, db: Db, platform: Platform) -> TableOut:
    table = _find(db, table_id)
    must_be_theirs(me, table)
    if body.name != table.name:
        raise HTTPException(422, "A table keeps its name, because saved queries use it")
    _connection_exists(body, db)
    for field, value in body.model_dump().items():
        setattr(table, field, value)
    db.flush()
    db.expire(table, ["connection"])
    await _check(table, platform)
    record(db, me, "changed", f"table {table.name}")
    return _save(table, db)


@router.delete("/tables/{table_id}", status_code=204)
def delete(table_id: str, me: Editor, db: Db) -> None:
    table = _find(db, table_id)
    must_be_theirs(me, table)
    if users := jobs_with(db, table.name):
        raise HTTPException(409, f"Still used by: {', '.join(users)}. Change or delete these jobs first")
    db.delete(table)
    record(db, me, "deleted", f"table {table.name}")
    db.commit()


@router.get("/topics")
def topics(_: Me, db: Db, platform: Platform) -> list[Topic]:
    used: dict[str, list[str]] = {}
    for table in db.scalars(select(StreamTable).order_by(StreamTable.name)):
        if table.topic:
            used.setdefault(table.topic, []).append(table.name)
    return [Topic(name=name, tables=used.get(name, [])) for name in platform.topics.names()]


@router.get("/topics/{name}/preview")
def preview(name: str, _: Me, platform: Platform) -> Preview:
    """Some of the newest messages, and the columns that they seem to have."""
    if name not in platform.topics.names():
        raise HTTPException(404, f"There is no topic {name}")
    messages = platform.topics.newest(name)
    columns = [column for column in columns_of(messages) if FIELD.fullmatch(column["name"])]
    return Preview(
        columns=[Column(**column) for column in columns],
        messages=[message.decode(errors="replace")[:2000] for message in messages[-5:]],
    )


async def _check(table: StreamTable, platform: Platform) -> None:
    """Flink checks the table first, by planning a query on it: CREATE TABLE alone does not find every mistake."""
    async with platform.live.session() as session:
        await session.run(platform.ddl.create(table))
        await session.run(f"EXPLAIN SELECT * FROM `{table.name}`")


def _connection_exists(body: TableInput, db: Session) -> None:
    if body.connection_id and db.get(Connection, body.connection_id) is None:
        raise HTTPException(422, "This connection does not exist")


def _save(table: StreamTable, db: Session) -> TableOut:
    db.add(table)
    db.commit()
    return TableOut.model_validate(table)


def _find(db: Session, table_id: str) -> StreamTable:
    table = db.get(StreamTable, table_id)
    if table is None:
        raise HTTPException(404, "This table does not exist")
    return table
