"""Looks at a cluster all the time, and writes down how each of its jobs is doing. Each cluster has its own watcher."""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from ..db.base import utcnow
from ..db.models import Deployment
from ..flink.jobmanager import JobManager, RunningJob
from . import store
from .alerting import alert_about
from .deployer import Deployer
from .status import FAILED, FINISHED, RESTARTING, RUNNING, STOPPED

_GONE_AFTER = 12  # looks without the job. After a restart, a JobManager needs some time to load its jobs
_ENDS = {
    "FAILED": (FAILED, ""),
    "CANCELED": (STOPPED, "Stopped outside of the platform"),
    "FINISHED": (FINISHED, "Its source has ended"),
}


class Watcher:
    def __init__(
        self,
        name: str,
        cluster: JobManager,
        sessions: sessionmaker[Session],
        deployer: Deployer,
        patience_seconds: float,
    ) -> None:
        self._name = name  # "jobs" or "python"
        self._cluster = cluster
        self._sessions = sessions
        self._deployer = deployer
        self._patience = timedelta(seconds=patience_seconds)
        self._missing: dict[str, int] = {}  # by deployment id
        self._restarting: dict[str, datetime | None] = {}  # since when; None once somebody was told

    async def look(self) -> None:
        found = await self._cluster.jobs()
        with self._sessions() as db:
            for deployment in store.active(db, self._name):
                # The deployer writes about the job that it is working on.
                if not self._deployer.is_busy(deployment.job_id):
                    await self._compare(deployment, found)
                    self._tell(db, deployment)
                    db.commit()

    async def _compare(self, deployment: Deployment, found: list[RunningJob]) -> None:
        job = next((job for job in found if job.name.endswith(f"[{deployment.id}]")), None)
        if job is None:
            self._missing[deployment.id] = self._missing.get(deployment.id, 0) + 1
            if self._missing[deployment.id] >= _GONE_AFTER:
                store.end(deployment, FAILED, "Flink does not know this job any more")
            return
        self._missing.pop(deployment.id, None)
        deployment.flink_job_id = job.id
        if job.state in _ENDS:
            status, note = _ENDS[job.state]
            store.end(deployment, status, note or await self._cluster.last_error(job.id))
        elif job.all_tasks_run:
            if deployment.status != RUNNING:
                deployment.status, deployment.note = RUNNING, ""
            if state := await self._cluster.saved_state(job.id):
                deployment.state_path, deployment.state_at = state.path, state.at
                deployment.state_bytes = state.size
        else:
            deployment.status, deployment.note = RESTARTING, await self._cluster.last_error(job.id)

    def _tell(self, db: Session, deployment: Deployment) -> None:
        """An alert when a job has failed, or when it tries to start again for too long."""
        if deployment.status == RESTARTING:
            since = self._restarting.setdefault(deployment.id, utcnow())
            if since is None or utcnow() - since < self._patience:
                return
            self._restarting[deployment.id] = None
            alert_about(db, deployment, f"cannot start again: {deployment.note}")
            return
        self._restarting.pop(deployment.id, None)
        if deployment.status == FAILED:
            alert_about(db, deployment, f"has failed: {deployment.note}")
