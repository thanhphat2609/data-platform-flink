"""Jobs and their versions."""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Deployment, Job, JobVersion
from ..flink.errors import FlinkError
from ..flink.statements import NotAllowed, one_select
from ..jobs import store
from ..jobs.plan import Plan, check, plan
from ..jobs.status import ACTIVE
from .deps import Db, Me, Platform
from .queries import Check, Problem

router = APIRouter(prefix="/jobs", tags=["jobs"])


class VersionInput(BaseModel):
    sql: str = Field(max_length=100_000)
    output: str
    parallelism: int = Field(1, ge=1, le=128)
    forget_after_days: int = Field(0, ge=0, le=3650)
    note: str = Field("", max_length=500)

    @field_validator("sql")
    @classmethod
    def _sql(cls, value: str) -> str:
        return one_select(value)


class JobInput(VersionInput):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,99}$")
    description: str = Field("", max_length=500)


class VersionOut(VersionInput):
    model_config = ConfigDict(from_attributes=True)
    number: int
    created_by: str
    created_at: datetime


class DeploymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    status: str
    note: str
    started_from: str
    flink_job_id: str | None
    state_at: datetime | None
    state_bytes: int | None
    started_by: str
    started_at: datetime
    ended_at: datetime | None


class JobLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    created_by: str
    newest_version: VersionOut
    deployment: DeploymentOut | None  # the newest one


class JobOut(JobLine):
    versions: list[VersionOut]
    deployments: list[DeploymentOut]
    busy: bool  # something is being done with it


class Sql(BaseModel):
    sql: str = Field(max_length=100_000)


class SqlAndOutput(Sql):
    output: str


@router.get("")
def list_jobs(_: Me, db: Db) -> list[JobLine]:
    versions, deployments = store.newest_of_each_job(db)
    return [_line(job, versions[job.id], deployments.get(job.id)) for job in db.scalars(select(Job).order_by(Job.name))]


@router.post("", status_code=201)
async def create(body: JobInput, me: Me, db: Db, platform: Platform) -> JobOut:
    if db.scalar(select(Job).where(Job.name == body.name)):
        raise HTTPException(409, f"There is already a job {body.name}")
    await _must_work(body, db, platform)
    job = Job(name=body.name, description=body.description, created_by=me.email)
    db.add(job)
    db.flush()
    _add_version(db, job, body, me.email)
    return job_out(db, job, platform)


@router.post("/plan")
async def plan_query(body: Sql, _: Me, db: Db, platform: Platform) -> Plan:
    """The columns of a query, to make a table for its results."""
    try:
        return await plan(platform.jobs, db, one_select(body.sql), platform.settings.kafka_bootstrap)
    except NotAllowed as error:
        raise HTTPException(422, str(error)) from error


@router.post("/check")
async def check_job(body: SqlAndOutput, _: Me, db: Db, platform: Platform) -> Check:
    """Does the query run, and do its columns fit the table it writes to?"""
    try:
        await check(platform.jobs, db, one_select(body.sql), body.output, platform.settings.kafka_bootstrap)
    except NotAllowed as error:
        return Check(problem=Problem(message=str(error)))
    except FlinkError as error:
        return Check(problem=Problem(message=error.message, line=error.line, column=error.column))
    return Check(problem=None)


@router.get("/{job_id}")
def read(job_id: str, _: Me, db: Db, platform: Platform) -> JobOut:
    return job_out(db, find_job(db, job_id), platform)


@router.post("/{job_id}/versions", status_code=201)
async def add_version(job_id: str, body: VersionInput, me: Me, db: Db, platform: Platform) -> JobOut:
    job = find_job(db, job_id)
    await _must_work(body, db, platform)
    _add_version(db, job, body, me.email)
    return job_out(db, job, platform)


@router.delete("/{job_id}", status_code=204)
def delete(job_id: str, _: Me, db: Db) -> None:
    job = find_job(db, job_id)
    newest = store.deployments(db, job_id, 1)
    if newest and newest[0].status in ACTIVE:
        raise HTTPException(409, "Stop the job first")
    db.delete(job)
    db.commit()


def find_job(db: Session, job_id: str) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "This job does not exist")
    return job


def job_out(db: Session, job: Job, platform: Platform) -> JobOut:
    versions, deployments = store.versions(db, job.id), store.deployments(db, job.id)
    return JobOut(
        **_line(job, versions[0], deployments[0] if deployments else None).model_dump(),
        versions=versions,
        deployments=deployments,
        busy=platform.deployer.is_busy(job.id),
    )


def _line(job: Job, version: JobVersion, deployment: Deployment | None) -> JobLine:
    return JobLine(
        id=job.id,
        name=job.name,
        description=job.description,
        created_by=job.created_by,
        newest_version=VersionOut.model_validate(version),
        deployment=DeploymentOut.model_validate(deployment) if deployment else None,
    )


async def _must_work(body: VersionInput, db: Session, platform: Platform) -> None:
    """A version that Flink refuses is not saved. FlinkError becomes the answer 422."""
    await check(platform.jobs, db, body.sql, body.output, platform.settings.kafka_bootstrap)


def _add_version(db: Session, job: Job, body: VersionInput, by: str) -> None:
    store.add_version(db, job, created_by=by, **body.model_dump(include=set(VersionInput.model_fields)))
    db.commit()
