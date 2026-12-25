"""Read and write batch jobs, their versions and runs."""

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from ..config import Settings
from ..db.base import utcnow
from ..db.models import BatchJob, BatchVersion, Run, TaskRun, User
from ..jobs.reviews import APPROVED, first_review
from .schedule import Period, next_times
from .status import OVER, QUEUED, RUNNING, SUCCEEDED, WAITING


def versions(db: Session, job_id: str) -> list[BatchVersion]:
    """The newest first."""
    mine = select(BatchVersion).where(BatchVersion.job_id == job_id)
    return list(db.scalars(mine.order_by(BatchVersion.number.desc())))


def in_use(db: Session) -> list[BatchVersion]:
    """The newest version of each job, and the newest one that may run."""
    newest = select(BatchVersion).ext(distinct_on(BatchVersion.job_id))
    newest = newest.order_by(BatchVersion.job_id, BatchVersion.number.desc())
    return [*db.scalars(newest), *db.scalars(newest.where(BatchVersion.review == APPROVED))]


def runnable(db: Session, job_id: str) -> BatchVersion | None:
    """The newest version that was approved."""
    return next((version for version in versions(db, job_id) if version.review == APPROVED), None)


def newest_runs(db: Session) -> dict[str, Run]:
    """By job id."""
    newest = select(Run).ext(distinct_on(Run.job_id)).order_by(Run.job_id, Run.created_at.desc())
    return {run.job_id: run for run in db.scalars(newest)}


def runs(db: Session, job_id: str, limit: int = 100) -> list[Run]:
    """The newest first."""
    mine = select(Run).where(Run.job_id == job_id).order_by(Run.created_at.desc(), Run.period_start.desc())
    return list(db.scalars(mine.limit(limit)))


def tasks_of(db: Session, run: Run) -> dict[str, dict[str, Any]]:
    """What each task does, by its name."""
    return {task["name"]: task for task in db.get_one(BatchVersion, (run.job_id, run.version)).tasks}


def task_runs(db: Session, run_id: str) -> dict[str, TaskRun]:
    """By the name of the task."""
    return {task.name: task for task in db.scalars(select(TaskRun).where(TaskRun.run_id == run_id))}


def save_tasks(db: Session, job: BatchJob, tasks: list[dict[str, Any]], by: User, settings: Settings) -> bool:
    """Makes a new version, if the tasks are not the same as before."""
    before = versions(db, job.id)[:1]
    if before and before[0].tasks == tasks:
        return False
    number = before[0].number + 1 if before else 1
    review = first_review(by, settings)
    db.add(BatchVersion(job_id=job.id, number=number, tasks=tasks, created_by=by.email, **review))
    return True


def plan_next(job: BatchJob) -> None:
    """The next time of the schedule. Not while the job is paused."""
    job.next_at = next(next_times(job.cron, job.time_zone, utcnow())) if job.cron and not job.paused else None


def add_run(db: Session, job: BatchJob, period: Period, by: str) -> Run | None:
    """With the newest version that may run; None if there is none. It starts when the runs before it are over."""
    version = runnable(db, job.id)
    if version is None:
        return None
    run = Run(job_id=job.id, version=version.number, started_by=by, period_start=period[0], period_end=period[1])
    db.add(run)
    db.flush()
    for task in version.tasks:
        db.add(TaskRun(run_id=run.id, name=task["name"], tries_left=job.retries))
    return run


def due(db: Session, now: datetime) -> list[BatchJob]:
    return list(db.scalars(select(BatchJob).where(BatchJob.next_at <= now, BatchJob.paused.is_(False))))


def followers(db: Session, job_id: str) -> list[BatchJob]:
    """The jobs that run after this one."""
    return list(db.scalars(select(BatchJob).where(BatchJob.after_id == job_id).order_by(BatchJob.name)))


def unfinished(db: Session, job_id: str | None = None) -> list[Run]:
    """The oldest first."""
    found = select(Run).where(Run.status.not_in(OVER)).order_by(Run.created_at, Run.period_start)
    return list(db.scalars(found.where(Run.job_id == job_id) if job_id else found))


def running_tasks(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(TaskRun).where(TaskRun.status == RUNNING)) or 0


def again(db: Session, run: Run, retries: int) -> None:
    """Run again what did not succeed. The tasks that did are kept."""
    for task in task_runs(db, run.id).values():
        if task.status in OVER - {SUCCEEDED}:
            task.status, task.note, task.tries_left = WAITING, "", retries
            task.not_before = task.ended_at = None
    run.status, run.ended_at = QUEUED, None
