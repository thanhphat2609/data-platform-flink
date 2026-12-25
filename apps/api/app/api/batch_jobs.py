"""Batch jobs: their schedule and their tasks."""

from datetime import datetime
from itertools import islice
from typing import Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..batch import store
from ..batch.schedule import WrongSchedule, check_zone, last_period, next_times
from ..batch.tasks import WrongTasks, fill, in_order
from ..db.base import utcnow
from ..db.models import BatchJob, User
from ..flink.errors import FlinkError
from ..flink.statements import NotAllowed, one_select
from ..functions.store import called_by
from ..jobs.plan import Plan, check, plan
from ..jobs.statements import Query
from ..operations.audit import record
from .code import Check, Sql, checked
from .deps import Db, Editor, Me, Platform, must_be_theirs
from .jobs import may_write_to

router = APIRouter(prefix="/batch-jobs", tags=["batch jobs"])


class Task(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    sql: str = Field(max_length=100_000)
    output: str
    depends_on: list[str] = Field([], max_length=50)
    parallelism: int = Field(1, ge=1, le=128)
    replace: bool = False  # the results take the place of all rows of the table, not only of those with the same key

    @field_validator("sql")
    @classmethod
    def _sql(cls, value: str) -> str:
        return one_select(value)


class BatchJobInput(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,99}$")
    description: str = Field("", max_length=500)
    cron: str | None = Field(None, max_length=100)
    time_zone: str = "UTC"
    after_id: str | None = None
    retries: int = Field(2, ge=0, le=10)
    retry_minutes: int = Field(1, ge=0, le=1440)
    max_minutes: int = Field(60, ge=1, le=1440)
    tasks: list[Task] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _together(self) -> Self:
        check_zone(self.time_zone)
        if self.cron is not None:
            next(next_times(self.cron, self.time_zone, utcnow()))
            if self.after_id:
                raise ValueError("Choose a schedule or a job before it, not both")
        after = {task.name: task.depends_on for task in self.tasks}
        if len(after) != len(self.tasks):
            raise ValueError("Two tasks have the same name")
        in_order(after)
        outputs = [task.output for task in self.tasks]
        for task in self.tasks:
            if task.replace and outputs.count(task.output) > 1:
                raise ValueError(
                    f"{task.name} replaces the whole table {task.output}, so no other task can write to it"
                )
        return self


class SavedTask(Task):
    functions: dict[str, int]  # the version of each Python function that it calls


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    number: int
    tasks: list[SavedTask]
    review: str
    reviewed_by: str | None
    review_note: str
    created_by: str
    created_at: datetime


class RunLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    status: str
    started_by: str
    period_start: datetime
    period_end: datetime
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None


class BatchJobLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    cron: str | None
    time_zone: str
    after_id: str | None
    paused: bool
    next_at: datetime | None
    team: str
    created_by: str


class BatchJobInList(BatchJobLine):
    last_run: RunLine | None


class BatchJobOut(BatchJobLine):
    retries: int
    retry_minutes: int
    max_minutes: int
    versions: list[VersionOut]
    runs: list[RunLine]


class Pause(BaseModel):
    paused: bool


class SqlOfTask(Sql):
    time_zone: str = "UTC"


class CheckTask(SqlOfTask):
    output: str


@router.get("")
def list_jobs(_: Me, db: Db) -> list[BatchJobInList]:
    newest = store.newest_runs(db)
    return [
        BatchJobInList(
            **BatchJobLine.model_validate(job).model_dump(),
            last_run=RunLine.model_validate(newest[job.id]) if job.id in newest else None,
        )
        for job in db.scalars(select(BatchJob).order_by(BatchJob.name))
    ]


@router.get("/next-times")
def show_next_times(cron: str, time_zone: str, _: Me) -> list[datetime]:
    """The next three times of a schedule, to see whether it is the right one."""
    try:
        return list(islice(next_times(cron, check_zone(time_zone), utcnow()), 3))
    except WrongSchedule as error:
        raise HTTPException(422, str(error)) from error


@router.post("/plan")
async def plan_task(body: SqlOfTask, _: Editor, db: Db, platform: Platform) -> Plan:
    """The columns of a query, to make a table for its results."""
    try:
        return await plan(platform.engines, platform.ddl, db, _query(db, body.sql, body.time_zone), batch=True)
    except NotAllowed as error:
        raise HTTPException(422, str(error)) from error


@router.post("/check")
async def check_task(body: CheckTask, _: Editor, db: Db, platform: Platform) -> Check:
    async def work() -> None:
        await check(platform.engines, platform.ddl, db, _query(db, body.sql, body.time_zone), body.output, batch=True)

    return await checked(work())


@router.post("", status_code=201)
async def create(body: BatchJobInput, me: Editor, db: Db, platform: Platform) -> BatchJobOut:
    job = BatchJob(created_by=me.email, team=me.team)
    await _fill_in(db, job, body, me, platform)
    return batch_job_out(db, job)


@router.get("/{job_id}")
def read(job_id: str, _: Me, db: Db) -> BatchJobOut:
    return batch_job_out(db, find_batch_job(db, job_id))


@router.put("/{job_id}")
async def change(job_id: str, body: BatchJobInput, me: Editor, db: Db, platform: Platform) -> BatchJobOut:
    """The next run uses the new tasks. A run that is under way goes on with the old ones."""
    job = find_batch_job(db, job_id)
    must_be_theirs(me, job)
    await _fill_in(db, job, body, me, platform)
    return batch_job_out(db, job)


@router.post("/{job_id}/pause")
def pause(job_id: str, body: Pause, me: Editor, db: Db) -> BatchJobOut:
    """A paused job does not start by itself. It can still be started by hand."""
    job = find_batch_job(db, job_id)
    must_be_theirs(me, job)
    job.paused = body.paused
    store.plan_next(job)
    record(db, me, "paused" if body.paused else "resumed", f"batch job {job.name}")
    db.commit()
    return batch_job_out(db, job)


@router.delete("/{job_id}", status_code=204)
def delete(job_id: str, me: Editor, db: Db) -> None:
    job = find_batch_job(db, job_id)
    must_be_theirs(me, job)
    if store.unfinished(db, job_id):
        raise HTTPException(409, "Cancel its runs first")
    if followers := store.followers(db, job_id):
        raise HTTPException(409, f"These jobs run after it: {', '.join(one.name for one in followers)}")
    db.delete(job)
    record(db, me, "deleted", f"batch job {job.name}")
    db.commit()


async def _fill_in(db: Session, job: BatchJob, body: BatchJobInput, me: User, platform: Platform) -> None:
    """Flink checks every task before anything is saved."""
    if db.scalar(select(BatchJob).where(BatchJob.name == body.name, BatchJob.id != (job.id or ""))):
        raise HTTPException(409, f"There is already a batch job {body.name}")
    _no_circle(db, job, body.after_id)
    tasks = []
    for task in body.tasks:
        may_write_to(db, me, task.output, job.id, task.replace)
        try:
            query = _query(db, task.sql, body.time_zone)
            await check(platform.engines, platform.ddl, db, query, task.output, batch=True)
        except WrongTasks as error:
            raise HTTPException(422, f"Task {task.name}: {error}") from error
        except FlinkError as error:
            if not error.from_statement:
                raise
            raise HTTPException(422, f"Task {task.name}: {error.message}") from error
        tasks.append({**task.model_dump(), "functions": query.functions})
    for field, value in body.model_dump(exclude={"tasks"}).items():
        setattr(job, field, value)
    store.plan_next(job)
    db.add(job)
    db.flush()
    new_version = store.save_tasks(db, job, tasks, me, platform.settings)
    record(db, me, "saved", f"batch job {job.name}", "a new version" if new_version else "")
    db.commit()


def _no_circle(db: Session, job: BatchJob, after_id: str | None) -> None:
    while after_id:
        if after_id == job.id:
            raise HTTPException(422, "These jobs would wait for each other")
        after_id = find_batch_job(db, after_id).after_id


def _query(db: Session, sql: str, time_zone: str) -> Query:
    """The task as it would run now."""
    try:
        filled = one_select(fill(sql, *last_period(None, time_zone, utcnow()), time_zone))
    except (WrongSchedule, ValueError, OSError) as error:
        raise WrongTasks(str(error)) from error
    return Query(filled, functions=called_by(db, filled))


def find_batch_job(db: Session, job_id: str) -> BatchJob:
    job = db.get(BatchJob, job_id)
    if job is None:
        raise HTTPException(404, "This batch job does not exist")
    return job


def batch_job_out(db: Session, job: BatchJob) -> BatchJobOut:
    return BatchJobOut(
        **{name: getattr(job, name) for name in BatchJobOut.model_fields if name not in ("versions", "runs")},
        versions=[VersionOut.model_validate(version) for version in store.versions(db, job.id)],
        runs=[RunLine.model_validate(run) for run in store.runs(db, job.id)],
    )
