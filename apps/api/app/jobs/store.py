"""Read and write jobs, versions and deployments."""

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from ..batch.store import in_use
from ..db.base import utcnow
from ..db.models import BatchJob, Deployment, Job, JobVersion, StreamTable
from ..flink.statements import words
from .status import ACTIVE


def versions(db: Session, job_id: str) -> list[JobVersion]:
    """The newest first."""
    return list(db.scalars(select(JobVersion).where(JobVersion.job_id == job_id).order_by(JobVersion.number.desc())))


def deployments(db: Session, job_id: str, limit: int = 50) -> list[Deployment]:
    """The newest first."""
    mine = select(Deployment).where(Deployment.job_id == job_id).order_by(Deployment.started_at.desc())
    return list(db.scalars(mine.limit(limit)))


def with_state(db: Session, job_id: str) -> list[Deployment]:
    """The deployments whose state is still there, the newest first."""
    mine = select(Deployment).where(Deployment.job_id == job_id, Deployment.state_path.is_not(None))
    return list(db.scalars(mine.order_by(Deployment.started_at.desc())))


def newest_of_each_job(db: Session) -> tuple[dict[str, JobVersion], dict[str, Deployment]]:
    """The newest version and the newest deployment, by job id."""
    version = (
        select(JobVersion).ext(distinct_on(JobVersion.job_id)).order_by(JobVersion.job_id, JobVersion.number.desc())
    )
    deployed = (
        select(Deployment).ext(distinct_on(Deployment.job_id)).order_by(Deployment.job_id, Deployment.started_at.desc())
    )
    return {v.job_id: v for v in db.scalars(version)}, {d.job_id: d for d in db.scalars(deployed)}


def active(db: Session) -> list[Deployment]:
    return list(db.scalars(select(Deployment).where(Deployment.status.in_(ACTIVE))))


def add_version(db: Session, job: Job, **fields: str | int | None) -> JobVersion:
    newest = db.scalar(select(func.max(JobVersion.number)).where(JobVersion.job_id == job.id)) or 0
    version = JobVersion(job_id=job.id, number=newest + 1, **fields)
    db.add(version)
    return version


def end(deployment: Deployment, status: str, note: str = "") -> None:
    deployment.status, deployment.note, deployment.ended_at = status, note, utcnow()


def tables_of(db: Session, sql: str, output: str) -> list[StreamTable]:
    """The saved tables that a job reads, and the one it writes."""
    return list(db.scalars(select(StreamTable).where(StreamTable.name.in_(words(sql) | {output}))))


def jobs_with(db: Session, table: str) -> list[str]:
    """Names of the jobs that read or write this table: in the newest version, or in the one that runs."""
    newest, _ = newest_of_each_job(db)
    versions = [*newest.values(), *(db.get_one(JobVersion, (one.job_id, one.version)) for one in active(db))]
    using = [version.job_id for version in versions if table in words(version.sql) | {version.output}]
    batch = [
        version.job_id
        for version in in_use(db)
        if any(table in words(task["sql"]) | {task["output"]} for task in version.tasks)
    ]
    names = select(Job.name).where(Job.id.in_(using)).union(select(BatchJob.name).where(BatchJob.id.in_(batch)))
    return sorted(db.scalars(names))
