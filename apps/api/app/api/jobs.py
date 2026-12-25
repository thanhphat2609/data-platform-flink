"""Jobs and their versions."""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Deployment, Job, JobVersion, StreamTable, User
from ..flink.statements import NotAllowed
from ..jobs import store
from ..jobs.cleanup import forget_job
from ..jobs.plan import Plan, check, plan
from ..jobs.reviews import first_review
from ..jobs.statements import Query
from ..jobs.status import ACTIVE
from ..operations.audit import record
from ..trials import store as trial_store
from .code import Check, Code, ValidCode, checked
from .deps import Db, Editor, Me, Platform, must_be_theirs

router = APIRouter(prefix="/jobs", tags=["jobs"])


class VersionInput(ValidCode):
    output: str
    parallelism: int = Field(1, ge=1, le=128)
    forget_after_days: int = Field(0, ge=0, le=3650)
    note: str = Field("", max_length=500)


class JobInput(VersionInput):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,99}$")
    description: str = Field("", max_length=500)


class VersionOut(VersionInput):
    model_config = ConfigDict(from_attributes=True)
    number: int
    functions: dict[str, int]  # the version of each Python function that it calls
    review: str
    reviewed_by: str | None
    review_note: str
    created_by: str
    created_at: datetime


class DeploymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    cluster: str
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


class CodeAndOutput(Code):
    output: str


@router.get("")
def list_jobs(_: Me, db: Db) -> list[JobLine]:
    versions, deployments = store.newest_of_each_job(db)
    return [
        job_line(job, versions[job.id], deployments.get(job.id)) for job in db.scalars(select(Job).order_by(Job.name))
    ]


@router.post("", status_code=201)
async def create(body: JobInput, me: Editor, db: Db, platform: Platform) -> JobOut:
    if db.scalar(select(Job).where(Job.name == body.name)):
        raise HTTPException(409, f"There is already a job {body.name}")
    query = await must_work(body, me, db, platform)
    job = Job(name=body.name, description=body.description, team=me.team, created_by=me.email)
    db.add(job)
    db.flush()
    save_version(db, job, body, query, me, platform)
    return job_out(db, job, platform)


@router.post("/plan")
async def plan_query(body: Code, _: Editor, db: Db, platform: Platform) -> Plan:
    """The columns of a query, to make a table for its results."""
    try:
        return await plan(platform.engines, platform.ddl, db, body.query(db))
    except NotAllowed as error:
        raise HTTPException(422, str(error)) from error


@router.post("/check")
async def check_job(body: CodeAndOutput, _: Editor, db: Db, platform: Platform) -> Check:
    """Does the query run, and do its columns fit the table it writes to?"""

    async def work() -> None:
        await check(platform.engines, platform.ddl, db, body.query(db), body.output)

    return await checked(work())


@router.get("/{job_id}")
def read(job_id: str, _: Me, db: Db, platform: Platform) -> JobOut:
    return job_out(db, find_job(db, job_id), platform)


@router.post("/{job_id}/versions", status_code=201)
async def add_version(job_id: str, body: VersionInput, me: Editor, db: Db, platform: Platform) -> JobOut:
    job = find_job(db, job_id)
    must_be_theirs(me, job)
    query = await must_work(body, me, db, platform, job.id)
    save_version(db, job, body, query, me, platform)
    return job_out(db, job, platform)


@router.delete("/{job_id}", status_code=204)
def delete(job_id: str, me: Editor, db: Db) -> None:
    job = find_job(db, job_id)
    must_be_theirs(me, job)
    newest = store.deployments(db, job_id, 1)
    if newest and newest[0].status in ACTIVE:
        raise HTTPException(409, "Stop the job first")
    if trial_store.open_one(db, job_id):
        raise HTTPException(409, "A version of it is being tested. Stop the test first")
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
        **job_line(job, versions[0], deployments[0] if deployments else None).model_dump(),
        versions=versions,
        deployments=deployments,
        busy=platform.deployer.is_busy(job.id),
    )


def job_line(job: Job, version: JobVersion, deployment: Deployment | None) -> JobLine:
    return JobLine(
        id=job.id,
        name=job.name,
        description=job.description,
        team=job.team,
        created_by=job.created_by,
        newest_version=VersionOut.model_validate(version),
        deployment=DeploymentOut.model_validate(deployment) if deployment else None,
    )


async def must_work(body: VersionInput, me: User, db: Session, platform: Platform, job_id: str | None = None) -> Query:
    """A version that Flink refuses is not saved. FlinkError becomes the answer 422."""
    may_write_to(db, me, body.output, job_id)
    query = body.query(db)
    await check(platform.engines, platform.ddl, db, query, body.output)
    return query


def may_write_to(db: Session, me: User, output: str, job_id: str | None, replace: bool = False) -> None:
    """`job_id` is None for a new job. `replace`: it replaces all rows, so nothing else may fill this table."""
    table = db.scalar(select(StreamTable).where(StreamTable.name == output))
    if table is None:
        return  # Flink's check says so
    must_be_theirs(me, table)
    if replace and not table.lake:
        raise HTTPException(422, f"{output} is not in the lake. Only a table of the lake can be replaced as a whole")
    for other in store.other_writers(db, output, job_id):
        if replace or other.replace:
            who = "This job" if replace else f"The job {other.job}"
            also = f"but the job {other.job} writes to it, too" if replace else "so it would delete these rows"
            raise HTTPException(409, f"{who} replaces the whole table {output}, {also}. Choose another table")


def save_version(db: Session, job: Job, body: VersionInput, query: Query, me: User, platform: Platform) -> None:
    fields = {
        **body.model_dump(include=set(VersionInput.model_fields)),
        "functions": query.functions,
        "output_columns": store.columns_of(db, body.output),
    }
    version = store.add_version(db, job, created_by=me.email, **fields, **first_review(me, platform.settings))
    record(db, me, "saved", f"job {job.name}", ": ".join(filter(None, [f"version {version.number}", version.note])))
    db.commit()
