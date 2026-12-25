"""Jobs and their versions."""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Deployment, Job, JobVersion, StreamTable, User
from ..flink.errors import FlinkError
from ..flink.statements import NotAllowed, one_select
from ..jobs import store
from ..jobs.cleanup import forget_job
from ..jobs.plan import Plan, check, plan
from ..jobs.reviews import first_review
from ..jobs.status import ACTIVE
from ..operations.audit import record
from .deps import Db, Editor, Me, Platform, must_be_theirs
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
    review: str
    reviewed_by: str | None
    review_note: str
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
    team: str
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
async def create(body: JobInput, me: Editor, db: Db, platform: Platform) -> JobOut:
    if db.scalar(select(Job).where(Job.name == body.name)):
        raise HTTPException(409, f"There is already a job {body.name}")
    await _must_work(body, me, db, platform)
    job = Job(name=body.name, description=body.description, team=me.team, created_by=me.email)
    db.add(job)
    db.flush()
    _add_version(db, job, body, me, platform)
    return job_out(db, job, platform)


@router.post("/plan")
async def plan_query(body: Sql, _: Editor, db: Db, platform: Platform) -> Plan:
    """The columns of a query, to make a table for its results."""
    try:
        return await plan(platform.jobs, platform.ddl, db, one_select(body.sql))
    except NotAllowed as error:
        raise HTTPException(422, str(error)) from error


@router.post("/check")
async def check_job(body: SqlAndOutput, _: Editor, db: Db, platform: Platform) -> Check:
    """Does the query run, and do its columns fit the table it writes to?"""
    try:
        await check(platform.jobs, platform.ddl, db, one_select(body.sql), body.output)
    except NotAllowed as error:
        return Check(problem=Problem(message=str(error)))
    except FlinkError as error:
        return Check(problem=Problem(message=error.message, line=error.line, column=error.column))
    return Check(problem=None)


@router.get("/{job_id}")
def read(job_id: str, _: Me, db: Db, platform: Platform) -> JobOut:
    return job_out(db, find_job(db, job_id), platform)


@router.post("/{job_id}/versions", status_code=201)
async def add_version(job_id: str, body: VersionInput, me: Editor, db: Db, platform: Platform) -> JobOut:
    job = find_job(db, job_id)
    must_be_theirs(me, job)
    await _must_work(body, me, db, platform)
    _add_version(db, job, body, me, platform)
    return job_out(db, job, platform)


@router.delete("/{job_id}", status_code=204)
def delete(job_id: str, me: Editor, db: Db) -> None:
    job = find_job(db, job_id)
    must_be_theirs(me, job)
    newest = store.deployments(db, job_id, 1)
    if newest and newest[0].status in ACTIVE:
        raise HTTPException(409, "Stop the job first")
    forget_job(db, job)
    record(db, me, "deleted", f"job {job.name}")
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
        team=job.team,
        created_by=job.created_by,
        newest_version=VersionOut.model_validate(version),
        deployment=DeploymentOut.model_validate(deployment) if deployment else None,
    )


async def _must_work(body: VersionInput, me: User, db: Session, platform: Platform) -> None:
    """A version that Flink refuses is not saved. FlinkError becomes the answer 422."""
    may_write_to(db, me, body.output)
    await check(platform.jobs, platform.ddl, db, body.sql, body.output)


def may_write_to(db: Session, me: User, output: str) -> None:
    table = db.scalar(select(StreamTable).where(StreamTable.name == output))
    if table:  # Flink's check says so when there is none
        must_be_theirs(me, table)


def _add_version(db: Session, job: Job, body: VersionInput, me: User, platform: Platform) -> None:
    fields = body.model_dump(include=set(VersionInput.model_fields))
    version = store.add_version(db, job, created_by=me.email, **fields, **first_review(me, platform.settings))
    record(db, me, "saved", f"job {job.name}", ": ".join(filter(None, [f"version {version.number}", version.note])))
    db.commit()
