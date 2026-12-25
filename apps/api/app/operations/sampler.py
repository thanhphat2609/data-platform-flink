"""Writes down how each running job of a cluster is doing, for the charts."""

import asyncio
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from ..db.base import utcnow
from ..db.models import Deployment
from ..db.operations import JobSample
from ..flink.errors import FlinkError
from ..flink.jobmanager import JobManager
from ..flink.metrics import Numbers, measure
from ..jobs.status import RUNNING

KEEP = timedelta(days=7)
_REFRESH_SECONDS = 3


class Sampler:
    def __init__(self, name: str, cluster: JobManager, sessions: sessionmaker[Session]) -> None:
        self._name = name  # "jobs" or "python"
        self._cluster = cluster
        self._sessions = sessions

    async def look(self) -> None:
        with self._sessions() as db:
            here = select(Deployment).where(Deployment.cluster == self._name, Deployment.status == RUNNING)
            deployments = list(db.scalars(here.where(Deployment.flink_job_id.is_not(None))))
            if deployments:
                # Flink gets new numbers only when somebody asks, and answers with the old ones meanwhile. So ask twice.
                await self._measure(deployments[0])
                await asyncio.sleep(_REFRESH_SECONDS)
            for deployment in deployments:
                if numbers := await self._measure(deployment):
                    db.add(JobSample(deployment_id=deployment.id, at=utcnow(), **numbers))
            db.execute(delete(JobSample).where(JobSample.at < utcnow() - KEEP))
            db.commit()

    async def _measure(self, deployment: Deployment) -> Numbers | None:
        try:
            return await measure(self._cluster, deployment.flink_job_id or "")
        except FlinkError:
            return None  # this one may just have stopped
