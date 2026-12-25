"""Tables: Kafka topics that SQL can read."""

import time
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import StreamTable
from ..tables.ddl import FIELD, NAME, TOPIC, check_type, create_table
from ..tables.infer import columns_of
from .deps import Db, Me, Platform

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
    topic: str
    columns: list[Column] = Field(min_length=1, max_length=500)
    time_column: str | None = None
    late_seconds: int = Field(5, ge=0, le=86400)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        if not NAME.fullmatch(value):
            raise ValueError("The name starts with a small letter; then small letters, digits and _")
        return value

    @field_validator("topic")
    @classmethod
    def _topic(cls, value: str) -> str:
        if not TOPIC.fullmatch(value):
            raise ValueError("This is not the name of a Kafka topic")
        return value

    @model_validator(mode="after")
    def _together(self) -> "TableInput":
        types = {column.name: column.type for column in self.columns}
        if len(types) != len(self.columns):
            raise ValueError("Two columns have the same name")
        if self.time_column and not types.get(self.time_column, "").upper().startswith("TIMESTAMP"):
            raise ValueError("The time column must be one of the columns, with a TIMESTAMP type")
        return self


class TableOut(TableInput):
    model_config = ConfigDict(from_attributes=True)
    id: str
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
async def create(body: TableInput, me: Me, db: Db, platform: Platform) -> TableOut:
    if db.scalar(select(StreamTable).where(StreamTable.name == body.name)):
        raise HTTPException(409, f"There is already a table {body.name}")
    table = StreamTable(created_by=me.email, **body.model_dump())
    return await _save(table, db, platform)


@router.put("/tables/{table_id}")
async def change(table_id: str, body: TableInput, _: Me, db: Db, platform: Platform) -> TableOut:
    table = _find(db, table_id)
    if body.name != table.name:
        raise HTTPException(422, "A table keeps its name, because saved queries use it")
    for field, value in body.model_dump().items():
        setattr(table, field, value)
    return await _save(table, db, platform)


@router.delete("/tables/{table_id}", status_code=204)
def delete(table_id: str, _: Me, db: Db) -> None:
    db.delete(_find(db, table_id))
    db.commit()


@router.get("/topics")
def topics(_: Me, db: Db, platform: Platform) -> list[Topic]:
    used: dict[str, list[str]] = {}
    for table in db.scalars(select(StreamTable).order_by(StreamTable.name)):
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


async def _save(table: StreamTable, db: Session, platform: Platform) -> TableOut:
    """Flink checks the table first, by planning a query on it: CREATE TABLE alone does not find every mistake."""
    statement = create_table(table, platform.settings.kafka_bootstrap, "latest", time.time())
    async with platform.live.session() as session:
        await session.run(statement)
        await session.run(f"EXPLAIN SELECT * FROM `{table.name}`")
    db.add(table)
    db.commit()
    return TableOut.model_validate(table)


def _find(db: Session, table_id: str) -> StreamTable:
    table = db.get(StreamTable, table_id)
    if table is None:
        raise HTTPException(404, "This table does not exist")
    return table
