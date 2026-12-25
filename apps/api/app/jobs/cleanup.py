"""Deletes saved state that nobody goes back to: all of a deleted job, and the old ones of each job."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..db.models import Deployment, Job
from ..db.operations import UnusedState
from ..flink.errors import FlinkError
from ..flink.jobmanager import JobManager
from . import store
from .status import ACTIVE

log = logging.getLogger(__name__)


def forget_job(db: Session, job: Job) -> None:
    """Delete a job. Its saved states are deleted from the storage later."""
    for deployment in store.with_state(db, job.id):
        db.add(UnusedState(path=deployment.state_path))
    db.delete(job)


class Cleanup:
    def __init__(self, cluster: JobManager, sessions: sessionmaker[Session], keep: int) -> None:
        self._cluster = cluster
        self._sessions = sessions
        self._keep = keep

    async def look(self) -> None:
        with self._sessions() as db:
            for job_id in db.scalars(select(Job.id)):
                for deployment in self._old(store.with_state(db, job_id)):
                    db.add(UnusedState(path=deployment.state_path))
                    deployment.state_path = deployment.state_at = deployment.state_bytes = None
            db.commit()
            for state in db.scalars(select(UnusedState)):
                try:
                    await self._cluster.delete_state(state.path)
                except FlinkError as error:
                    if not error.from_statement:
                        raise  # the cluster does not answer: try again later
                    log.warning("Could not delete the state %s: %s", state.path, error.message)
                db.delete(state)
                db.commit()

    def _old(self, newest_first: list[Deployment]) -> list[Deployment]:
        return [one for one in newest_first[self._keep :] if one.status not in ACTIVE]
