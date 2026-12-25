"""Runs batch jobs: looks again and again at what is due, what is over, and what can start now.

Everything it knows is in Postgres, so it goes on after a restart. A job has one run at a time; the next ones wait.
"""

import asyncio
import logging
from datetime import timedelta

from sqlalchemy.orm import Session, sessionmaker

from ..config import Settings
from ..db.base import utcnow
from ..db.models import BatchJob, Run, TaskRun
from ..flink.errors import FlinkError
from ..flink.jobmanager import RunningJob
from ..functions.store import code_of
from ..jobs.engines import Engine, Engines
from ..jobs.statements import query_of_task
from ..jobs.store import tables_of
from ..operations.alerts import raise_alert
from ..tables.ddl import Ddl
from . import store
from .schedule import last_period
from .status import CANCELLED, FAILED, OVER, QUEUED, RUNNING, SKIPPED, SUCCEEDED, WAITING
from .tasks import flink_id, script

log = logging.getLogger(__name__)

_GONE_AFTER = timedelta(seconds=60)  # after a restart, a JobManager needs some time to load its jobs


class BatchRunner:
    def __init__(self, engines: Engines, ddl: Ddl, sessions: sessionmaker[Session], settings: Settings) -> None:
        self._engines = engines
        self._ddl = ddl
        self._sessions = sessions
        self._settings = settings
        self._one_at_a_time = asyncio.Lock()

    async def cancel(self, run_id: str, by: str) -> None:
        """Stop a run and its tasks on the cluster. FlinkError if the cluster does not answer."""
        async with self._one_at_a_time:
            with self._sessions() as db:
                run = db.get_one(Run, run_id)
                wanted = store.tasks_of(db, run)
                for task in store.task_runs(db, run_id).values():
                    if task.status == RUNNING and task.flink_job_id:
                        await self._engine(wanted[task.name]).cluster.cancel(task.flink_job_id)
                    if task.status not in OVER:
                        _end(task, CANCELLED, f"Cancelled by {by}")
                if run.status not in OVER:
                    _end(run, CANCELLED)
                db.commit()

    async def look(self) -> None:
        async with self._one_at_a_time:
            await self._look()

    async def _look(self) -> None:
        with self._sessions() as db:
            self._add_due(db)
            running = self._start_queued(db)
            db.commit()
            if not running:
                return
            found = _Jobs()
            down: FlinkError | None = None
            for run_id in [run.id for run in running]:
                try:
                    await self._advance(db, db.get_one(Run, run_id), found)
                    db.commit()
                except FlinkError as error:  # this cluster does not answer, but the other one may
                    down = error
                    db.rollback()
                except Exception:  # one run must not hold up the others
                    log.exception("Could not go on with the run %s", run_id)
                    db.rollback()
            if down:
                raise down

    def _add_due(self, db: Session) -> None:
        """Times that were missed while the server was down give one run, for the newest period."""
        now = utcnow()
        for job in store.due(db, now):
            store.add_run(db, job, last_period(job.cron, job.time_zone, now), "the schedule")
            store.plan_next(job)
            db.flush()

    @staticmethod
    def _start_queued(db: Session) -> list[Run]:
        """The run of each job that is not over and is the oldest one."""
        first: dict[str, Run] = {}
        for run in store.unfinished(db):
            if run.status == RUNNING or run.job_id not in first:
                first[run.job_id] = run
        for run in first.values():
            if run.status == QUEUED:
                run.status, run.started_at = RUNNING, run.started_at or utcnow()
        return list(first.values())

    async def _advance(self, db: Session, run: Run, found: "_Jobs") -> None:
        job = db.get_one(BatchJob, run.job_id)
        wanted = store.tasks_of(db, run)
        tasks = store.task_runs(db, run.id)
        for task in tasks.values():
            if task.status == RUNNING:
                engine = self._engine(wanted[task.name])
                await self._compare(job, task, engine, await found.on(engine))
        for name, task in tasks.items():
            if task.status != WAITING:
                continue
            before = {tasks[other].status for other in wanted[name]["depends_on"]}
            if before & {FAILED, SKIPPED, CANCELLED}:
                _end(task, SKIPPED, "A task before it did not succeed")
            elif before <= {SUCCEEDED} and (task.not_before is None or task.not_before <= utcnow()):
                await self._start_task(db, job, run, task, wanted[name])
        # A task can only be skipped after the one before it, so this may need one more look.
        if all(task.status in OVER for task in tasks.values()):
            succeeded = all(task.status == SUCCEEDED for task in tasks.values())
            _end(run, SUCCEEDED if succeeded else FAILED)
            if succeeded:
                self._start_followers(db, job, run)
            else:
                failed = next(task for task in tasks.values() if task.status != SUCCEEDED)
                text = f"The batch job {job.name} failed in the task {failed.name}: {failed.note}"
                raise_alert(db, job.team, text, f"/batch/{job.id}/runs/{run.id}")

    async def _compare(self, job: BatchJob, task: TaskRun, engine: Engine, found: list[RunningJob]) -> None:
        """What the cluster says about a task that was started."""
        assert task.started_at
        mark, taken = flink_id(task), utcnow() - task.started_at
        there = next((one for one in found if one.name.endswith(mark)), None)
        if there is None:
            if taken > _GONE_AFTER:
                self._try_again(job, task, "Flink does not know this task any more")
            return
        task.flink_job_id = there.id
        if there.state == "FINISHED":
            _end(task, SUCCEEDED)
        elif there.state == "FAILED":
            self._try_again(job, task, await engine.cluster.last_error(there.id))
        elif there.state == "CANCELED":
            self._try_again(job, task, "Stopped outside of the platform")
        elif taken > timedelta(minutes=job.max_minutes):
            await engine.cluster.cancel(there.id)
            self._try_again(job, task, f"Stopped after {job.max_minutes} minutes, the limit of this job")

    async def _start_task(self, db: Session, job: BatchJob, run: Run, task: TaskRun, wanted: dict) -> None:
        query = query_of_task(wanted)
        engine = self._engines.for_query(query)
        if note := await self._no_room(db, engine, wanted["parallelism"]):
            task.note = note
            return
        # Saved before Flink is asked. If the server is lost now, the task is found again by its name.
        task.attempt += 1
        task.status, task.note, task.flink_job_id = RUNNING, "", None
        task.started_at, task.ended_at = utcnow(), None
        db.commit()
        try:
            tables, functions = tables_of(db, query, wanted["output"]), code_of(db, query.functions)
            task.flink_job_id = await engine.submit(script(job, run, task, wanted, tables, functions, self._ddl))
        except FlinkError as error:
            self._try_again(job, task, error.message)

    async def _no_room(self, db: Session, engine: Engine, slots: int) -> str:
        """Why nothing can start now, or an empty text."""
        most = self._settings.batch_tasks_at_once
        if store.running_tasks(db) >= most:
            return f"Waits: {most} tasks of batch jobs run already"
        free = (await engine.cluster.overview())["slots-available"]
        return "" if free >= slots else f"Waits: it needs {slots} free slots and there are {free}"

    def _engine(self, task: dict) -> Engine:
        return self._engines.for_query(query_of_task(task))

    @staticmethod
    def _try_again(job: BatchJob, task: TaskRun, problem: str) -> None:
        if task.tries_left <= 0:
            _end(task, FAILED, problem)
            return
        task.tries_left -= 1
        task.status, task.not_before = WAITING, utcnow() + timedelta(minutes=job.retry_minutes)
        task.note = f"Tries again. {problem}"

    @staticmethod
    def _start_followers(db: Session, job: BatchJob, run: Run) -> None:
        for follower in store.followers(db, job.id):
            if not follower.paused:
                store.add_run(db, follower, (run.period_start, run.period_end), f"the job {job.name}")


class _Jobs:
    """The jobs on each cluster. Every cluster is asked at most once in one look."""

    def __init__(self) -> None:
        self._found: dict[Engine, list[RunningJob]] = {}

    async def on(self, engine: Engine) -> list[RunningJob]:
        if engine not in self._found:
            self._found[engine] = await engine.cluster.jobs()
        return self._found[engine]


def _end(what: Run | TaskRun, status: str, note: str = "") -> None:
    what.status, what.ended_at = status, utcnow()
    if isinstance(what, TaskRun):
        what.note = note
