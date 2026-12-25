"""Runs of batch jobs: start, look, cancel, run again."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from ..batch import store
from ..batch.schedule import last_period, periods
from ..batch.status import CANCELLED, FAILED, OVER
from ..db.base import utcnow
from ..db.models import BatchJob, BatchVersion, Run, TaskRun
from ..jobs.logs import lines_of
from ..jobs.reviews import why_not
from ..jobs.statements import query_of_task
from ..operations.audit import record
from .batch_jobs import RunLine, Task, find_batch_job
from .deps import Db, Editor, Me, Platform, must_be_theirs
from .job_actions import Log

router = APIRouter(tags=["batch jobs"])

_MOST_AT_ONCE = 100


class Start(BaseModel):
    """Without days: the newest period that is over. With both: every period of these days."""

    first_day: date | None = None
    last_day: date | None = None


class TaskRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    status: str
    note: str
    attempt: int
    flink_job_id: str | None
    started_at: datetime | None
    ended_at: datetime | None


class RunOut(RunLine):
    job_id: str
    job_name: str
    team: str
    time_zone: str
    tasks: list[Task]  # as they are in this version
    task_runs: list[TaskRunOut]


@router.post("/batch-jobs/{job_id}/runs", status_code=201)
def start(job_id: str, body: Start, me: Editor, db: Db) -> list[RunLine]:
    job = find_batch_job(db, job_id)
    must_be_theirs(me, job)
    if store.runnable(db, job_id) is None:
        raise HTTPException(409, why_not(store.versions(db, job_id)[0]))
    if body.first_day is None or body.last_day is None:
        wanted = [last_period(job.cron, job.time_zone, utcnow())]
    else:
        wanted = _of_days(job, body.first_day, body.last_day)
    runs = [run for period in wanted if (run := store.add_run(db, job, period, me.email))]
    record(db, me, "started", f"batch job {job.name}", f"{len(runs)} run{'s' if len(runs) > 1 else ''}")
    db.commit()
    return [RunLine.model_validate(run) for run in runs]


@router.get("/runs/{run_id}")
def read(run_id: str, _: Me, db: Db) -> RunOut:
    run = _find(db, run_id)
    job = db.get_one(BatchJob, run.job_id)
    return RunOut(
        **RunLine.model_validate(run).model_dump(),
        job_id=job.id,
        job_name=job.name,
        team=job.team,
        time_zone=job.time_zone,
        tasks=db.get_one(BatchVersion, (run.job_id, run.version)).tasks,
        task_runs=[TaskRunOut.model_validate(task) for task in store.task_runs(db, run_id).values()],
    )


@router.post("/runs/{run_id}/cancel")
async def cancel(run_id: str, me: Editor, db: Db, platform: Platform) -> RunOut:
    run = _find(db, run_id)
    job = db.get_one(BatchJob, run.job_id)
    must_be_theirs(me, job)
    if run.status in OVER:
        raise HTTPException(409, "This run is over")
    await platform.batch.cancel(run_id, me.email)
    record(db, me, "cancelled", f"batch job {job.name}")
    db.commit()
    db.expire_all()
    return read(run_id, me, db)


@router.post("/runs/{run_id}/again")
def run_again(run_id: str, me: Editor, db: Db) -> RunOut:
    """Only the tasks that did not succeed, with the same version and for the same period."""
    run = _find(db, run_id)
    job = db.get_one(BatchJob, run.job_id)
    must_be_theirs(me, job)
    if run.status not in (FAILED, CANCELLED):
        raise HTTPException(409, "Only a run that failed or was cancelled can go on")
    store.again(db, run, job.retries)
    record(db, me, "started again", f"batch job {job.name}")
    db.commit()
    return read(run_id, me, db)


@router.get("/runs/{run_id}/log")
async def log(run_id: str, task: str, _: Me, db: Db, platform: Platform) -> Log:
    """The newest lines of the last attempt of a task."""
    found: TaskRun | None = store.task_runs(db, run_id).get(task)
    if found is None:
        raise HTTPException(404, "This task does not exist")
    if not found.flink_job_id:
        return Log(lines=[])
    query = query_of_task(store.tasks_of(db, _find(db, run_id))[task])
    return Log(lines=await lines_of(platform.engines.for_query(query).cluster, found.flink_job_id))


def _of_days(job: BatchJob, first: date, last: date) -> list[tuple[datetime, datetime]]:
    zone = ZoneInfo(job.time_zone)
    since = datetime.combine(first, time.min, zone)
    until = min(datetime.combine(date.fromordinal(last.toordinal() + 1), time.min, zone), utcnow())
    wanted = []
    for period in periods(job.cron, job.time_zone, since, until):
        if len(wanted) == _MOST_AT_ONCE:
            raise HTTPException(422, f"This is more than {_MOST_AT_ONCE} runs. Choose fewer days")
        wanted.append(period)
    if not wanted:
        raise HTTPException(422, "No period of the schedule is over in these days")
    return wanted


def _find(db: Db, run_id: str) -> Run:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(404, "This run does not exist")
    return run
