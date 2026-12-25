"""How jobs are doing: the numbers of one job over time, and what needs attention now."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from ..batch import store as batch_store
from ..batch.status import FAILED as RUN_FAILED
from ..db.base import utcnow
from ..db.models import BatchJob, Deployment, Job
from ..db.operations import JobSample
from ..jobs import store
from ..jobs.status import FAILED, RESTARTING
from .deps import Db, Me
from .jobs import find_job

router = APIRouter(tags=["health"])

_POINTS = 120  # in a chart


class Sample(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    at: datetime
    read_per_second: float
    written_per_second: float
    waiting: float
    busy_percent: float


class Trouble(BaseModel):
    name: str
    team: str
    page: str
    status: str
    note: str


@router.get("/jobs/{job_id}/samples")
def samples(job_id: str, _: Me, db: Db, hours: int = Query(1, ge=1, le=24 * 7)) -> list[Sample]:
    """The means of equal parts of the last hours, of all versions that ran."""
    find_job(db, job_id)
    part = timedelta(hours=hours) / _POINTS
    at = func.date_bin(part, JobSample.at, datetime(2000, 1, 1)).label("at")
    numbers = (JobSample.read_per_second, JobSample.written_per_second, JobSample.waiting, JobSample.busy_percent)
    found = (
        select(at, *(func.avg(number).label(number.key) for number in numbers))
        .join(Deployment, Deployment.id == JobSample.deployment_id)
        .where(Deployment.job_id == job_id, JobSample.at > utcnow() - timedelta(hours=hours))
        .group_by(at)
        .order_by(at)
    )
    return [Sample.model_validate(row) for row in db.execute(found)]


@router.get("/trouble")
def trouble(_: Me, db: Db) -> list[Trouble]:
    """Streaming jobs that do not run although they should, and batch jobs whose last run failed."""
    _versions, deployments = store.newest_of_each_job(db)
    runs = batch_store.newest_runs(db)
    found = []
    for job in db.scalars(select(Job).order_by(Job.name)):
        last = deployments.get(job.id)
        if last and last.status in (FAILED, RESTARTING):
            found.append(_trouble(job, f"/jobs/{job.id}", last.status, last.note))
    for batch in db.scalars(select(BatchJob).order_by(BatchJob.name)):
        run = runs.get(batch.id)
        if run and run.status == RUN_FAILED:
            tasks = batch_store.task_runs(db, run.id).values()
            note = next((task.note for task in tasks if task.status == RUN_FAILED), "")
            found.append(_trouble(batch, f"/batch/{batch.id}/runs/{run.id}", run.status, note))
    return found


def _trouble(job: Job | BatchJob, page: str, status: str, note: str) -> Trouble:
    return Trouble(name=job.name, team=job.team, page=page, status=status, note=note)
