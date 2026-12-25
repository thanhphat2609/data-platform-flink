"""Looks at the sources of all copies again and again, and pauses a copy before it writes wrong values for long."""

import logging
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..connections.secrets import Unreadable
from ..db.ingestion import Ingestion
from ..db.models import Job, StreamTable
from ..flink.errors import FlinkError
from ..jobs import store
from ..jobs.deployer import Deployer
from ..jobs.status import RUNNING
from ..operations.alerts import raise_alert
from ..tables.topics import KafkaDown
from .changes import Change, compare
from .sources import Sources

log = logging.getLogger(__name__)
PAGE = "/ingestion"


class SourceWatcher:
    def __init__(self, sources: Sources, sessions: sessionmaker[Session], deployer: Deployer) -> None:
        self._sources = sources
        self._sessions = sessions
        self._deployer = deployer

    async def look(self) -> None:
        with self._sessions() as db:
            for copy in list(db.scalars(select(Ingestion))):
                try:
                    await self._look_at(db, copy)
                except (FlinkError, KafkaDown, Unreadable) as error:
                    log.warning("Could not look at the source of job %s: %s", copy.job_id, error)
                db.commit()

    async def _look_at(self, db: Session, copy: Ingestion) -> None:
        source, job = db.get_one(StreamTable, copy.source_id), db.get_one(Job, copy.job_id)
        known = copy.known
        now = await self._sources.look(source, known)
        db.refresh(copy)
        if copy.known != known:
            return  # somebody has accepted the changes just now
        changes = compare(known, now, [column["name"] for column in source.columns])
        news = [change for change in changes if asdict(change) not in copy.changes]
        copy.changes = [asdict(change) for change in changes]
        breaking = [change for change in changes if change.breaks]
        paused = bool(breaking) and self._pause(db, job, breaking)
        if news or paused:
            what = f"{job.name}: the source has changed. {_text(changes)}"
            raise_alert(db, job.team, f"{what}. The copy is paused" if paused else what, PAGE)

    def _pause(self, db: Session, job: Job, breaking: list[Change]) -> bool:
        """Its state is saved, so later it goes on from the same place."""
        newest = store.deployments(db, job.id, 1)
        if not newest or newest[0].status != RUNNING or self._deployer.is_busy(job.id):
            return False
        self._deployer.stop(newest[0], f"Paused, because the source has changed: {_text(breaking)}")
        return True


def _text(changes: list[Change]) -> str:
    return ", ".join(map(str, changes))
