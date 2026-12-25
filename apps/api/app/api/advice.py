"""Which jobs need another size."""

from datetime import timedelta

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select

from ..db.base import utcnow
from ..db.models import Deployment, Job, JobVersion
from ..db.operations import JobSample
from ..jobs.status import RUNNING
from ..operations.advice import Kind, Load, advise
from .deps import Db, Me

router = APIRouter(prefix="/advice", tags=["health"])


class JobAdvice(BaseModel):
    job_id: str
    name: str
    team: str
    parallelism: int
    kind: Kind
    text: str
    better: int | None  # parallelism


@router.get("")
def list_advice(_: Me, db: Db) -> list[JobAdvice]:
    """For every streaming job that runs."""
    now, quarter = utcnow(), timedelta(minutes=15)
    last = JobSample.at > now - quarter
    earlier = JobSample.at.between(now - 2 * quarter, now - quarter)
    loads = (
        select(
            Job,
            JobVersion.parallelism,
            func.count(JobSample.at).label("samples"),
            func.extract("epoch", now - func.min(JobSample.at)).label("seconds"),
            func.avg(JobSample.read_per_second).filter(last).label("read_per_second"),
            func.avg(JobSample.waiting).filter(last).label("waiting"),
            func.avg(JobSample.waiting).filter(earlier).label("waiting_before"),
            func.avg(JobSample.busy_percent).filter(last).label("busy"),
            func.percentile_cont(0.95).within_group(JobSample.busy_percent).label("busiest"),
        )
        .join(Deployment, Deployment.job_id == Job.id)
        .join(JobVersion, (JobVersion.job_id == Job.id) & (JobVersion.number == Deployment.version))
        .outerjoin(JobSample, (JobSample.deployment_id == Deployment.id) & (JobSample.at > now - timedelta(days=1)))
        .where(Deployment.status == RUNNING)
        .group_by(Job.id, JobVersion.parallelism)
        .order_by(Job.name)
    )
    found = []
    for row in db.execute(loads):
        numbers = {name: float(getattr(row, name) or 0) for name in Load.__annotations__ if name != "hours"}
        load = Load(**{**numbers, "samples": row.samples}, hours=float(row.seconds or 0) / 3600)
        advice = advise(load, row.parallelism)
        found.append(
            JobAdvice(
                job_id=row.Job.id,
                name=row.Job.name,
                team=row.Job.team,
                parallelism=row.parallelism,
                kind=advice.kind,
                text=advice.text,
                better=advice.parallelism,
            )
        )
    return found
