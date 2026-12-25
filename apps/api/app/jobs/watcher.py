"""Looks at the jobs cluster all the time, and writes down how each job is doing."""

import asyncio
import logging

from sqlalchemy.orm import Session, sessionmaker

from ..db.models import Deployment
from ..flink.errors import FlinkError
from ..flink.jobmanager import JobManager, RunningJob
from . import store
from .deployer import Deployer
from .status import FAILED, FINISHED, RESTARTING, RUNNING, STOPPED

log = logging.getLogger(__name__)

_GONE_AFTER = 12  # looks without the job. After a restart, a JobManager needs some time to load its jobs
_ENDS = {
    "FAILED": (FAILED, ""),
    "CANCELED": (STOPPED, "Stopped outside of the platform"),
    "FINISHED": (FINISHED, "Its source has ended"),
}


class Watcher:
    def __init__(self, cluster: JobManager, sessions: sessionmaker[Session], deployer: Deployer, every: float) -> None:
        self._cluster = cluster
        self._sessions = sessions
        self._deployer = deployer
        self._every = every
        self._missing: dict[str, int] = {}  # by deployment id
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._watch())

    async def close(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.wait([self._task])

    async def _watch(self) -> None:
        while True:
            try:
                await self.look()
            except FlinkError:
                pass  # the cluster does not answer: nothing new is known about the jobs
            except Exception:
                log.exception("Could not look at the jobs")
            await asyncio.sleep(self._every)

    async def look(self) -> None:
        found = await self._cluster.jobs()
        with self._sessions() as db:
            for deployment in store.active(db):
                # The deployer writes about the job that it is working on.
                if not self._deployer.is_busy(deployment.job_id):
                    await self._compare(deployment, found)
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
