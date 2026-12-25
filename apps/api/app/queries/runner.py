"""Runs live queries, and keeps the rows of the last ones of each user.

A query on Kafka never ends by itself. So every query stops at one of: enough rows, the time limit, the user, or
nobody looking at it any more.
"""

import asyncio
import time
from contextlib import aclosing
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from ..config import Settings
from ..db.base import new_id, utcnow
from ..db.models import QueryRecord
from ..flink.errors import FlinkError
from ..flink.gateway import Gateway
from .changelog import LiveRows

KEPT_PER_USER = 10
UNWATCHED_AFTER = 30  # seconds. An open page asks every second


class TooMany(Exception):
    pass


@dataclass
class Query:
    id: str
    user_id: str
    sql: str
    live: LiveRows
    status: str = "starting"  # starting, running, finished, stopped, failed
    note: str = ""  # why it ended
    error: dict[str, Any] | None = None
    columns: list[dict[str, str]] = field(default_factory=list)
    changes: int = 0
    version: int = 0  # grows with every change, so that the page can ask "anything new?"
    started_at: datetime = field(default_factory=utcnow)
    ended_at: datetime | None = None
    task: asyncio.Task[None] | None = None
    last_look: float = field(default_factory=time.monotonic)

    @property
    def active(self) -> bool:
        return self.ended_at is None


class QueryRunner:
    def __init__(self, gateway: Gateway, sessions: sessionmaker[Session], settings: Settings) -> None:
        self._gateway = gateway
        self._sessions = sessions
        self._settings = settings
        self._queries: dict[str, Query] = {}

    def start(self, user_id: str, sql: str, tables: list[str]) -> Query:
        """`tables` are the CREATE TABLE statements that the query needs."""
        mine = [query for query in self._queries.values() if query.user_id == user_id]
        if sum(query.active for query in mine) >= self._settings.queries_per_user:
            raise TooMany(f"You already have {self._settings.queries_per_user} queries running. Stop one first")
        for old in [query for query in mine if not query.active][: -KEPT_PER_USER + 1]:
            del self._queries[old.id]
        query = Query(new_id(), user_id, sql, LiveRows(self._settings.query_max_rows))
        with self._sessions() as db:
            db.add(QueryRecord(id=query.id, user_id=user_id, sql=sql, status="running", started_at=query.started_at))
            db.commit()
        self._queries[query.id] = query
        query.task = asyncio.create_task(self._run(query, tables))
        return query

    def get(self, user_id: str, query_id: str) -> Query | None:
        query = self._queries.get(query_id)
        if query is None or query.user_id != user_id:
            return None
        query.last_look = time.monotonic()
        return query

    async def stop(self, query: Query, note: str = "Stopped by you") -> None:
        if query.active and query.task:
            query.note = note
            query.task.cancel()
            await asyncio.wait([query.task])

    async def close(self) -> None:
        for query in list(self._queries.values()):
            await self.stop(query, "Stopped: the server restarted")

    async def _run(self, query: Query, tables: list[str]) -> None:
        status, note = "failed", ""
        try:
            async with asyncio.timeout(self._settings.query_max_seconds):
                status, note = await self._read(query, tables)
        except TimeoutError:
            status, note = "finished", f"Time limit reached ({self._settings.query_max_seconds // 60} minutes)"
        except asyncio.CancelledError:
            status, note = "stopped", query.note
        except FlinkError as error:
            query.error = {"message": error.message, "line": error.line, "column": error.column}
            note = error.message
        finally:
            query.status, query.note, query.ended_at = status, note, utcnow()
            query.version += 1
            await asyncio.to_thread(self._record_end, query)

    async def _read(self, query: Query, tables: list[str]) -> tuple[str, str]:
        settings = {
            "pipeline.name": f"live query {query.id}",
            # Without this, one quiet Kafka partition holds back every time window of the query.
            "table.exec.source.idle-timeout": "5 s",
        }
        async with self._gateway.session(settings) as session:
            for statement in tables:
                await session.run(statement)
            async with aclosing(session.stream(query.sql)) as pages:
                async for page in pages:
                    self._take(query, page.columns, page.changes)
                    if time.monotonic() - query.last_look > UNWATCHED_AFTER:
                        return "stopped", "Stopped: its page was closed"
                    if query.live.full:
                        return "finished", f"Row limit reached ({self._settings.query_max_rows:,} rows)"
        return "finished", "All rows are here"

    @staticmethod
    def _take(query: Query, columns: list[dict[str, str]], changes: list[tuple[str, list[Any]]]) -> None:
        if columns and not query.columns:
            query.columns, query.status = columns, "running"
            query.version += 1
        for kind, row in changes:
            query.live.apply(kind, row)
        if changes:
            query.changes += len(changes)
            query.version += 1

    def _record_end(self, query: Query) -> None:
        with self._sessions() as db:
            db.execute(
                update(QueryRecord)
                .where(QueryRecord.id == query.id)
                .values(status=query.status, note=query.note, row_count=len(query.live.rows), ended_at=query.ended_at)
            )
            db.commit()


def close_forgotten(db: Session) -> None:
    """Queries that ran when the server was lost: they are over, so the history must not say "running"."""
    db.execute(
        update(QueryRecord)
        .where(QueryRecord.ended_at.is_(None))
        .values(status="stopped", note="Stopped: the server restarted", ended_at=utcnow())
    )
    db.commit()
