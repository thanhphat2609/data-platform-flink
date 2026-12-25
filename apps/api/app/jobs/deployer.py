"""Starts, replaces and stops jobs safely.

To replace a version: save the state of the old one and stop it, start the new one from that state, and wait until it
is healthy: every task runs, and it has saved its state once. If that fails, the old version is started again from the
same state. So a bad version costs some seconds, not the job.
"""

import asyncio
from collections.abc import Coroutine

from sqlalchemy.orm import Session, sessionmaker

from ..config import Settings
from ..db.base import utcnow
from ..db.models import Deployment, Job, JobVersion
from ..flink.errors import FlinkError
from ..flink.jobmanager import JobManager
from ..functions.store import code_of
from ..tables.ddl import Ddl
from . import store
from .alerting import alert_about
from .engines import Engine, Engines
from .health import wait_for_slots, wait_until_healthy, wait_until_over
from .statements import Script, Start, create_tables, flink_name, query_of, script
from .status import FAILED, RESTARTING, RUNNING, STOPPED, STOPPING


class Busy(Exception):
    """Something else is being done with this job."""


class Deployer:
    def __init__(
        self,
        engines: Engines,
        ddl: Ddl,
        sessions: sessionmaker[Session],
        settings: Settings,
    ) -> None:
        self._engines = engines
        self._ddl = ddl
        self._sessions = sessions
        self._settings = settings
        self._work: dict[str, asyncio.Task[None]] = {}  # by job id

    def is_busy(self, job_id: str) -> bool:
        return job_id in self._work

    def deploy(self, job_id: str, new: Deployment, start: Start, old: Deployment | None) -> None:
        """`old` is the deployment that runs now, if there is one."""
        self._do(job_id, self._replace(new.id, start, old.id if old else None))

    def stop(self, deployment: Deployment, note: str) -> None:
        """`note` says who stopped it, or why."""
        self._do(deployment.job_id, self._stop(deployment.id, note))

    async def close(self) -> None:
        """What is under way goes on inside Flink. The watcher finds it after the restart."""
        for task in list(self._work.values()):
            task.cancel()
        if self._work:
            await asyncio.wait(self._work.values())

    def _do(self, job_id: str, work: Coroutine[None, None, None]) -> None:
        if self.is_busy(job_id):
            work.close()
            raise Busy("Wait until the last change of this job is done")
        task = self._work[job_id] = asyncio.create_task(work)
        task.add_done_callback(lambda _: self._work.pop(job_id))

    async def _replace(self, new_id: str, start: Start, old_id: str | None) -> None:
        if old_id and not await self._stop(old_id, "Another version took its place"):
            self._end(new_id, FAILED, "The running version could not be stopped, so it still runs")
            return
        problem = await self._start(new_id, start)
        if problem and old_id:
            await self._go_back(old_id, problem, new_id)
        elif problem:
            self._alert(new_id, f"could not be started: {problem}")

    async def _go_back(self, old_id: str, problem: str, new_id: str) -> None:
        with self._sessions() as db:
            old = db.get_one(Deployment, old_id)
            again = Deployment(
                job_id=old.job_id,
                version=old.version,
                cluster=old.cluster,
                started_from="where it was stopped",
                started_by="the platform",
                note=f"Went back to version {old.version}",
            )
            db.add(again)
            db.commit()
            again_id = again.id
        self._end(new_id, FAILED, f"{problem}. Went back to the version before")
        failed = await self._start(again_id, Start(state_of=old_id))
        now = f"and the version before does not start either: {failed}" if failed else "The version before runs again"
        self._alert(again_id, f"could not be changed: {problem}. {now}")

    async def _start(self, deployment_id: str, start: Start) -> str:
        """Gives the problem, or an empty text when it runs."""
        flink_id = None
        engine = self._engine_of(deployment_id)
        try:
            async with asyncio.timeout(self._settings.deploy_max_seconds):
                parallelism, wanted = self._script(deployment_id, start)
                await wait_for_slots(engine.cluster, parallelism)
                flink_id = await engine.submit(wanted)
                self._update(deployment_id, flink_job_id=flink_id)
                state = await wait_until_healthy(engine.cluster, flink_id)
        except TimeoutError:
            problem = f"Not healthy after {self._settings.deploy_max_seconds} seconds"
        except FlinkError as error:
            problem = error.message
        else:
            self._update(
                deployment_id, status=RUNNING, state_path=state.path, state_at=state.at, state_bytes=state.size
            )
            return ""
        if flink_id:
            await self._cancel(engine.cluster, flink_id)
        self._end(deployment_id, FAILED, problem)
        return problem

    async def _stop(self, deployment_id: str, note: str) -> bool:
        """Save the state and stop. If the state cannot be saved, the job goes on.

        A job that fails again and again cannot save its state now. It is stopped as it is, with its last checkpoint.
        """
        with self._sessions() as db:
            deployment = db.get_one(Deployment, deployment_id)
            flink_id, before = deployment.flink_job_id, deployment.status
        assert flink_id
        cluster = self._engine_of(deployment_id).cluster
        self._update(deployment_id, status=STOPPING)
        if before == RESTARTING:
            await self._cancel(cluster, flink_id)
            self._end(deployment_id, STOPPED, note)
            return True
        try:
            async with asyncio.timeout(self._settings.deploy_max_seconds):
                request = await cluster.start_stop(flink_id)
                path = await cluster.saved_at(flink_id, request)
        except (FlinkError, TimeoutError) as error:
            self._update(deployment_id, status=before, note=f"Could not save its state: {error or 'it took too long'}")
            return False
        self._update(deployment_id, state_path=path, state_at=utcnow())
        self._end(deployment_id, STOPPED, note)
        return True

    @staticmethod
    async def _cancel(cluster: JobManager, flink_id: str) -> None:
        try:
            await cluster.cancel(flink_id)
            await wait_until_over(cluster, flink_id)
        except FlinkError:
            pass  # it is already over

    def _engine_of(self, deployment_id: str) -> Engine:
        with self._sessions() as db:
            return self._engines.of(db.get_one(Deployment, deployment_id).cluster)

    def _script(self, deployment_id: str, start: Start) -> tuple[int, Script]:
        """The slots it needs, and what to send to Flink."""
        with self._sessions() as db:
            deployment = db.get_one(Deployment, deployment_id)
            job = db.get_one(Job, deployment.job_id)
            version = db.get_one(JobVersion, (deployment.job_id, deployment.version))
            tables = store.tables_of(db, query_of(version), version.output)
            state_path = db.get_one(Deployment, start.state_of).state_path if start.state_of else None
            created = create_tables(
                self._ddl, tables, version.output, "stream", start.read_from, f"data-platform-flink-{job.id}"
            )
            wanted = script(flink_name(job, deployment), version, created, code_of(db, version.functions), state_path)
            return version.parallelism, wanted

    def _update(self, deployment_id: str, **values: object) -> None:
        with self._sessions() as db:
            deployment = db.get_one(Deployment, deployment_id)
            for name, value in values.items():
                setattr(deployment, name, value)
            db.commit()

    def _alert(self, deployment_id: str, what: str) -> None:
        with self._sessions() as db:
            alert_about(db, db.get_one(Deployment, deployment_id), what)
            db.commit()

    def _end(self, deployment_id: str, status: str, note: str) -> None:
        with self._sessions() as db:
            store.end(db.get_one(Deployment, deployment_id), status, note)
            db.commit()
