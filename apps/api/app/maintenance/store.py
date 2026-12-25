"""Finds and saves the sizes of tables and the work on them."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from ..db.base import utcnow
from ..db.lake import MaintenanceRun, TableSize
from .plan import QUEUED, RUNNING


def save_size(db: Session, table_id: str, numbers: dict[str, Any]) -> None:
    db.merge(TableSize(table_id=table_id, at=utcnow(), numbers=numbers))


def open_run(db: Session, table_id: str) -> MaintenanceRun | None:
    """Work on this table that waits, or goes on now."""
    mine = MaintenanceRun.table_id == table_id
    return db.scalar(select(MaintenanceRun).where(mine, MaintenanceRun.status.in_((QUEUED, RUNNING))).limit(1))


def last_of_each(db: Session, table_id: str) -> dict[str, MaintenanceRun]:
    """By action, the newest run that has ended."""
    ended = (
        select(MaintenanceRun)
        .where(MaintenanceRun.table_id == table_id, MaintenanceRun.ended_at.is_not(None))
        .ext(distinct_on(MaintenanceRun.action))
        .order_by(MaintenanceRun.action, MaintenanceRun.ended_at.desc())
    )
    return {run.action: run for run in db.scalars(ended)}


def newest_of_each_table(db: Session) -> dict[str, MaintenanceRun]:
    newest = (
        select(MaintenanceRun)
        .ext(distinct_on(MaintenanceRun.table_id))
        .order_by(MaintenanceRun.table_id, MaintenanceRun.created_at.desc())
    )
    return {run.table_id: run for run in db.scalars(newest)}


def runs(db: Session, table_id: str, limit: int) -> list[MaintenanceRun]:
    mine = select(MaintenanceRun).where(MaintenanceRun.table_id == table_id)
    return list(db.scalars(mine.order_by(MaintenanceRun.created_at.desc()).limit(limit)))
