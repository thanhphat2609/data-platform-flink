"""Read and write jobs, versions and deployments."""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from ..batch.store import in_use
from ..db.base import utcnow
from ..db.models import BatchJob, BatchVersion, Deployment, Job, JobVersion, StreamTable
from ..flink.statements import names
from .statements import Query, query_of, query_of_task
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


def active(db: Session, cluster: str | None = None) -> list[Deployment]:
    found = select(Deployment).where(Deployment.status.in_(ACTIVE))
    return list(db.scalars(found.where(Deployment.cluster == cluster) if cluster else found))


def add_version(db: Session, job: Job, **fields: Any) -> JobVersion:
    newest = db.scalar(select(func.max(JobVersion.number)).where(JobVersion.job_id == job.id)) or 0
    version = JobVersion(job_id=job.id, number=newest + 1, **fields)
    db.add(version)
    return version


def end(deployment: Deployment, status: str, note: str = "") -> None:
    deployment.status, deployment.note, deployment.ended_at = status, note, utcnow()


def table_exists(db: Session, name: str) -> bool:
    return db.scalar(select(StreamTable.id).where(StreamTable.name == name)) is not None


def columns_of(db: Session, table: str) -> list[str]:
    columns = db.scalars(select(StreamTable.columns).where(StreamTable.name == table)).one()
    return [column["name"] for column in columns]


def tables_of(db: Session, query: Query, output: str) -> list[StreamTable]:
    """The saved tables that a job reads, and the one it writes."""
    wanted = names(query.sql, query.python) | {output}
    return list(db.scalars(select(StreamTable).where(StreamTable.name.in_(wanted))))


def jobs_with(db: Session, table: str) -> list[str]:
    """Names of the jobs that read or write this table."""
    return sorted({use.job for use in _in_use(db) if table in names(use.query.sql, use.query.python) | {use.output}})


def jobs_calling(db: Session, function: str) -> list[str]:
    """Names of the jobs that call this Python function, in any version: people can go back to an old one."""
    streaming = {version.job_id for version in db.scalars(select(JobVersion)) if function in version.functions}
    batch = {
        version.job_id
        for version in db.scalars(select(BatchVersion))
        if any(function in task["functions"] for task in version.tasks)
    }
    found = select(Job.name).where(Job.id.in_(streaming)).union(select(BatchJob.name).where(BatchJob.id.in_(batch)))
    return sorted(db.scalars(found))


def other_writers(db: Session, table: str, but: str | None) -> list["Use"]:
    """What fills this table, without the job with the id `but`."""
    return [use for use in _in_use(db) if use.output == table and use.job_id != but]


@dataclass(frozen=True)
class Use:
    """What a job, or a task of a batch job, computes and where that goes."""

    job_id: str
    job: str  # its name
    query: Query
    output: str
    replace: bool = False  # it replaces the whole table


def _in_use(db: Session) -> list[Use]:
    """Of each job the newest version, and the one that runs."""
    newest, _ = newest_of_each_job(db)
    versions = [*newest.values(), *(db.get_one(JobVersion, (one.job_id, one.version)) for one in active(db))]
    streaming = [
        Use(version.job_id, db.get_one(Job, version.job_id).name, query_of(version), version.output)
        for version in versions
    ]
    batch = [
        Use(
            version.job_id,
            db.get_one(BatchJob, version.job_id).name,
            query_of_task(task),
            task["output"],
            task.get("replace", False),
        )
        for version in in_use(db)
        for task in version.tasks
    ]
    return streaming + batch
