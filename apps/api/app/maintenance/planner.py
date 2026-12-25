"""Measures all tables of the lake again and again, and asks for work where it pays off."""

import logging
from dataclasses import asdict
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from ..config import Settings
from ..db.base import utcnow
from ..db.lake import MaintenanceRun
from ..db.models import StreamTable
from ..lake.catalog import Catalog, LakeError
from . import store
from .numbers import numbers_of
from .plan import QUEUED, needed

log = logging.getLogger(__name__)
_REMEMBER = timedelta(days=90)


class Planner:
    def __init__(self, catalog: Catalog, sessions: sessionmaker[Session], settings: Settings) -> None:
        self._catalog = catalog
        self._sessions = sessions
        self._new_files = settings.lake_merge_after_files
        self._keep = timedelta(hours=settings.lake_keep_hours)

    async def look(self) -> None:
        with self._sessions() as db:
            db.execute(delete(MaintenanceRun).where(MaintenanceRun.created_at < utcnow() - _REMEMBER))
            db.commit()
            for table in list(db.scalars(select(StreamTable).where(StreamTable.lake))):
                try:
                    await self._look_at(db, table)
                except LakeError as error:
                    log.warning("Could not measure the table %s: %s", table.name, error)

    async def _look_at(self, db: Session, table: StreamTable) -> None:
        numbers = numbers_of(await self._catalog.metadata(table.name))
        if db.get(StreamTable, table.id, populate_existing=True) is None:
            return  # deleted just now
        store.save_size(db, table.id, asdict(numbers))
        if not store.open_run(db, table.id):
            action = needed(numbers, store.last_of_each(db, table.id), utcnow(), self._new_files, self._keep)
            if action:
                db.add(MaintenanceRun(table_id=table.id, action=action, status=QUEUED))
        db.commit()
