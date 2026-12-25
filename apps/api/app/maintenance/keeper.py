"""Does the work on the files of the lake, one piece at a time: a short job on the Python cluster.

So it never takes a slot from the copies, and none at all while there is nothing to do.
"""

from dataclasses import asdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..config import Settings
from ..db.base import utcnow
from ..db.lake import MaintenanceRun
from ..db.models import StreamTable
from ..flink.errors import FlinkError
from ..flink.jobmanager import JobManager
from ..flink.runner import Runner
from ..jobs.logs import lines_of
from ..lake.catalog import NAMESPACE, Catalog, LakeError
from ..lake.options import Lake
from ..operations.alerts import raise_alert
from . import store
from .numbers import Numbers, numbers_of
from .outcome import outcome
from .plan import FAILED, MERGE, QUEUED, RUNNING, SUCCEEDED, many_deletes

PAGE = "/lake"
_LONGEST = timedelta(hours=1)


class Keeper:
    def __init__(
        self,
        runner: Runner,
        cluster: JobManager,
        catalog: Catalog,
        lake: Lake,
        sessions: sessionmaker[Session],
        settings: Settings,
    ) -> None:
        self._runner = runner
        self._cluster = cluster
        self._catalog = catalog
        self._lake = lake
        self._sessions = sessions
        self._keep = timedelta(hours=settings.lake_keep_hours)
        self._unused = timedelta(hours=settings.lake_unused_hours)

    async def look(self) -> None:
        with self._sessions() as db:
            by_age = select(MaintenanceRun).order_by(MaintenanceRun.created_at).limit(1)
            if run := db.scalar(by_age.where(MaintenanceRun.status == RUNNING)):
                await self._watch(db, run)
            elif (run := db.scalar(by_age.where(MaintenanceRun.status == QUEUED))) and await self._has_room():
                await self._start(db, run)

    async def _has_room(self) -> bool:
        return (await self._cluster.overview())["slots-available"] > 0

    async def _start(self, db: Session, run: MaintenanceRun) -> None:
        table = db.get_one(StreamTable, run.table_id)
        run.status, run.started_at = RUNNING, utcnow()
        db.commit()  # before the job starts: whatever happens now, it is not started twice
        try:
            before = numbers_of(await self._catalog.metadata(table.name))
            run.before = asdict(before)
            answer = await self._runner.ask("maintain", **self._question(run, table.name, before))
            run.flink_job_id = answer["job_id"]
            db.commit()
        except (FlinkError, LakeError) as error:
            self._end(db, run, table, str(error))

    def _question(self, run: MaintenanceRun, table: str, before: Numbers) -> dict:
        return {
            "job_name": f"Look after {table}: {run.action} [{run.id}]",
            "catalog": self._lake.catalog(),
            "table": f"{NAMESPACE}.{table}",
            "work": run.action,
            # What a person asks for is done in full.
            "without_deleted_rows": run.action == MERGE and (run.asked_by is not None or many_deletes(before)),
            "keep_seconds": int(self._keep.total_seconds()),
            "unused_seconds": int(self._unused.total_seconds()),
        }

    async def _watch(self, db: Session, run: MaintenanceRun) -> None:
        table = db.get_one(StreamTable, run.table_id)
        jobs = {job.id: job for job in await self._cluster.jobs()}
        job_id = run.flink_job_id
        job = jobs.get(job_id) if job_id else None
        if job is None or job_id is None:
            return self._end(db, run, table, "The job was lost. The table is as it was, or better")
        if job.state == "FINISHED":
            result = outcome(await lines_of(self._cluster, job_id))
            run.deleted_files = result.deleted_files
            try:
                run.after = asdict(numbers_of(await self._catalog.metadata(table.name)))
                store.save_size(db, table.id, run.after)
            except LakeError as error:
                return self._end(db, run, table, str(error))
            self._end(db, run, table, result.problem)
        elif job.state in ("FAILED", "CANCELED"):
            self._end(db, run, table, await self._cluster.last_error(job_id) or "The job was cancelled")
        elif run.started_at and utcnow() - run.started_at > _LONGEST:
            await self._cluster.cancel(job_id)
            self._end(db, run, table, "Stopped, because it took more than an hour")

    @staticmethod
    def _end(db: Session, run: MaintenanceRun, table: StreamTable, problem: str) -> None:
        run.status, run.note, run.ended_at = FAILED if problem else SUCCEEDED, problem, utcnow()
        if problem:
            raise_alert(db, table.team, f"Could not look after the files of {table.name}: {problem}", PAGE)
        db.commit()
