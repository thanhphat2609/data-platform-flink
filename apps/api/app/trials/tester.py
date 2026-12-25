"""Tests a version beside the one that runs.

First: does the new version go on from a copy of the saved state? Then: both versions read the same part of the input,
and what they have made of it is compared. All of it goes into topics that are deleted at the end, so the job that runs
and its table notice nothing.
"""

import asyncio
import logging
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..config import Settings
from ..db.base import utcnow
from ..db.operations import UnusedState
from ..db.trials import Trial
from ..flink.errors import FlinkError
from ..flink.jobmanager import JobManager
from ..jobs import store
from ..jobs.engines import Engines
from ..jobs.health import wait_for_slots, wait_until_finished, wait_until_healthy, wait_until_over
from ..jobs.statements import JOBS, PYTHON
from ..jobs.status import FAILED, FINISHED, RUNNING, STOPPED, STOPPING
from ..tables.ddl import Ddl, Stretch
from ..tables.topics import KafkaDown, Topics
from .compare import Results, alone, compare
from .work import NotTestable, Side, side, topics_of, topics_read

log = logging.getLogger(__name__)
NO_STATE = "There is no saved state yet"
NOT_TRIED = "Not tried, because only a job that writes to Kafka can do it. A deploy tries it, and goes back if it fails"


class Tester:
    def __init__(
        self, engines: Engines, ddl: Ddl, topics: Topics, sessions: sessionmaker[Session], settings: Settings
    ) -> None:
        self._engines = engines
        self._ddl = ddl
        self._topics = topics
        self._sessions = sessions
        self._settings = settings
        self._work: dict[str, asyncio.Task[None]] = {}  # by trial id

    def start(self, trial_id: str) -> None:
        task = self._work[trial_id] = asyncio.create_task(self._run(trial_id))
        task.add_done_callback(lambda _: self._work.pop(trial_id))

    def stop(self, trial_id: str, note: str) -> None:
        """`look` does the rest."""
        self._update(trial_id, status=STOPPING, note=note)
        if task := self._work.get(trial_id):
            task.cancel()

    async def look(self) -> None:
        """Cleans up after tests that a person, or a restart of this server, has cut off."""
        with self._sessions() as db:
            open_ones = list(db.scalars(select(Trial).where(Trial.ended_at.is_(None))))
        for trial in open_ones:
            if trial.id not in self._work:
                await self._clean_up(trial.id)
                self._end(trial.id, STOPPED, trial.note if trial.status == STOPPING else "The server restarted")

    async def close(self) -> None:
        for task in list(self._work.values()):
            task.cancel()
        if self._work:
            await asyncio.wait(self._work.values())

    async def _run(self, trial_id: str) -> None:
        status, note = FAILED, ""
        try:
            await self._test(trial_id)
            status = FINISHED
        except (FlinkError, KafkaDown, NotTestable) as error:
            note = error.message if isinstance(error, FlinkError) else str(error)
        except Exception:
            note = "The platform made a mistake. Its log says more"
            log.exception("The test %s failed", trial_id)
        try:
            await self._clean_up(trial_id)
        except (FlinkError, KafkaDown) as error:
            log.warning("Could not clean up after the test %s: %s", trial_id, error)
        self._end(trial_id, status, note)

    async def _test(self, trial_id: str) -> None:
        with self._sessions() as db:
            read = topics_read(db, db.get_one(Trial, trial_id))
        ends = await asyncio.to_thread(self._topics.ends, read)
        with self._sessions() as db:
            trial = db.get_one(Trial, trial_id)
            stretch = Stretch.until_now(trial.read_from, ends)
            old_topic, new_topic = topics_of(trial_id)
            new = side(db, self._ddl, trial, trial.version, new_topic, stretch)
            old = side(db, self._ddl, trial, trial.against, old_topic, stretch) if trial.against else None
        for one in filter(None, (old, new)):
            await asyncio.to_thread(self._topics.create, one.topic, 1, self._settings.topic_replication, False)
        self._update(trial_id, note=f"Version {new.number} computes its results")
        after = await self._compute(new)
        if old is None:
            self._update(trial_id, result=alone(after).as_json())
        else:
            self._update(trial_id, note=f"Version {old.number} computes its results")
            before = await self._compute(old)
            self._update(trial_id, result=(await asyncio.to_thread(compare, before, after)).as_json())
        self._update(trial_id, note="Trying the saved state")
        fits, state_note = await self._try_state(trial_id, new)
        self._update(trial_id, state_fits=fits, state_note=state_note)

    async def _compute(self, one: Side) -> Results:
        engine = self._engines.of(one.cluster)
        limit = self._settings.trial_max_seconds
        try:
            async with asyncio.timeout(limit):
                await wait_for_slots(engine.cluster, one.parallelism)
                await wait_until_finished(engine.cluster, await engine.submit(one.bounded))
        except TimeoutError as error:
            raise NotTestable(
                f"Version {one.number} did not end in {limit // 60} minutes. Choose a shorter time"
            ) from error
        except FlinkError as error:
            error.message = f"Version {one.number}: {error.message}"
            raise
        most = self._settings.trial_max_rows
        messages = await asyncio.to_thread(self._topics.everything, one.topic, most)
        if messages is None:
            raise NotTestable(f"Version {one.number} wrote more than {most:,} rows. Choose a shorter time")
        return Results(one.columns, one.key, messages)

    async def _try_state(self, trial_id: str, new: Side) -> tuple[bool | None, str]:
        if new.endless is None:
            return None, NOT_TRIED
        try:
            async with asyncio.timeout(self._settings.deploy_max_seconds):
                path = await self._copy_state(trial_id)
        except (FlinkError, TimeoutError) as error:
            return None, f"The state could not be copied: {error or 'it took too long'}"
        if path is None:
            return None, NO_STATE
        engine = self._engines.of(new.cluster)
        settings = {**new.endless.settings, "execution.state-recovery.path": path}
        try:
            async with asyncio.timeout(self._settings.deploy_max_seconds):
                await wait_for_slots(engine.cluster, new.parallelism)
                flink_id = await engine.submit(replace(new.endless, settings=settings))
                await wait_until_healthy(engine.cluster, flink_id)
        except TimeoutError:
            return False, f"Not healthy after {self._settings.deploy_max_seconds} seconds"
        except FlinkError as error:
            return False, error.message
        return True, ""

    async def _copy_state(self, trial_id: str) -> str | None:
        """Of the job that runs, or the newest saved one."""
        with self._sessions() as db:
            job_id = db.get_one(Trial, trial_id).job_id
            newest = next(iter(store.deployments(db, job_id, 1)), None)
            if newest is None or newest.status != RUNNING:
                return next((one.state_path for one in store.with_state(db, job_id)), None)
            cluster, flink_id = self._engines.of(newest.cluster).cluster, newest.flink_job_id
        assert flink_id
        path = await cluster.saved_at(flink_id, await cluster.start_copy(flink_id))
        self._update(trial_id, state_copy=path)
        return path

    async def _clean_up(self, trial_id: str) -> None:
        """Jobs, saved states and topics of a test. It works also after a restart of this server."""
        states = []
        for name in (JOBS, PYTHON):
            cluster = self._engines.of(name).cluster
            states += await self._cancel(cluster, trial_id)
        with self._sessions() as db:
            trial = db.get_one(Trial, trial_id)
            states += [trial.state_copy] if trial.state_copy else []
            trial.state_copy = None
            db.add_all(UnusedState(path=path) for path in states)
            db.commit()
        await asyncio.to_thread(self._topics.delete, topics_of(trial_id))

    @staticmethod
    async def _cancel(cluster: JobManager, trial_id: str) -> list[str]:
        """Gives the saved states that these jobs leave behind."""
        states = []
        for job in await cluster.jobs():
            if job.name.endswith(f"[{trial_id}]") and not job.over:
                await cluster.cancel(job.id)
                await wait_until_over(cluster, job.id)
                if state := await cluster.saved_state(job.id):
                    states.append(state.path)
        return states

    def _update(self, trial_id: str, **values: object) -> None:
        with self._sessions() as db:
            trial = db.get_one(Trial, trial_id)
            for name, value in values.items():
                setattr(trial, name, value)
            db.commit()

    def _end(self, trial_id: str, status: str, note: str) -> None:
        self._update(trial_id, status=status, note=note, ended_at=utcnow())
