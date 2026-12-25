"""Live queries: check while typing, run, read the rows, stop, and the history."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import QueryRecord, StreamTable
from ..flink.errors import FlinkError
from ..flink.statements import NotAllowed, one_select, words
from ..functions.store import called_by
from ..queries.runner import Query, TooMany
from ..tables.ddl import ReadFrom
from .code import Check, Problem, Sql, checked
from .deps import Db, Me, Platform

router = APIRouter(prefix="/queries", tags=["queries"])


class Run(Sql):
    read_from: ReadFrom = "earliest"


class QueryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    status: str
    note: str
    error: Problem | None
    columns: list[dict[str, str]]
    rows: list[list[Any]]
    changes: int
    version: int
    started_at: datetime
    ended_at: datetime | None


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    sql: str
    status: str
    note: str
    row_count: int
    started_at: datetime
    ended_at: datetime | None


@router.post("/check")
async def check(body: Sql, _: Me, db: Db, platform: Platform) -> Check:
    """Ask Flink to plan the query without running it."""
    return await checked(_explain(body.sql, db, platform))


@router.post("", status_code=201)
async def run(body: Run, me: Me, db: Db, platform: Platform) -> QueryOut:
    try:
        sql = _live_select(body.sql, db)
        return _out(platform.queries.start(me.id, sql, _tables(db, sql, body.read_from, platform)))
    except NotAllowed as error:
        raise HTTPException(422, str(error)) from error
    except TooMany as error:
        raise HTTPException(409, str(error)) from error


@router.get("")
def history(me: Me, db: Db) -> list[HistoryItem]:
    mine = select(QueryRecord).where(QueryRecord.user_id == me.id).order_by(QueryRecord.started_at.desc()).limit(100)
    return [HistoryItem.model_validate(record) for record in db.scalars(mine)]


@router.get("/{query_id}", response_model=QueryOut)
async def read(query_id: str, me: Me, platform: Platform, version: int = -1) -> QueryOut | Response:
    """The rows as they are now, or 204 when nothing changed since `version`."""
    query = _find(platform, me.id, query_id)
    return Response(status_code=204) if query.version == version else _out(query)


@router.post("/{query_id}/stop")
async def stop(query_id: str, me: Me, platform: Platform) -> QueryOut:
    query = _find(platform, me.id, query_id)
    await platform.queries.stop(query)
    return _out(query)


async def _explain(written: str, db: Session, platform: Platform) -> None:
    sql = _live_select(written, db)
    try:
        async with platform.live.session() as session:
            for statement in _tables(db, sql, "latest", platform):
                await session.run(statement)
            await session.run(f"EXPLAIN\n{sql}")
    except FlinkError as error:
        error.line = error.line - 1 if error.line else None  # the line of EXPLAIN is ours
        raise


def _live_select(written: str, db: Session) -> str:
    sql = one_select(written)
    if functions := called_by(db, sql):
        name = min(functions)
        raise NotAllowed(f"{name} is a Python function. It runs in jobs, not in a worksheet: save this query as a job")
    return sql


def _find(platform: Platform, user_id: str, query_id: str) -> Query:
    query = platform.queries.get(user_id, query_id)
    if query is None:
        raise HTTPException(404, "The rows of this query are gone. Run it again")
    return query


def _out(query: Query) -> QueryOut:
    return QueryOut(
        rows=query.live.rows,
        **{name: getattr(query, name) for name in QueryOut.model_fields if name != "rows"},
    )


def _tables(db: Session, sql: str, read_from: ReadFrom, platform: Platform) -> list[str]:
    """CREATE TABLE for each saved table that the query names."""
    named = db.scalars(select(StreamTable).where(StreamTable.name.in_(words(sql))))
    return [platform.ddl.create(table, read_from) for table in named]
