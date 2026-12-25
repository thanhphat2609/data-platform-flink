"""Wait for a job on the cluster: until there is room, until it is healthy, until it has ended."""

import asyncio
import re

from ..flink.errors import FlinkError
from ..flink.jobmanager import JobManager, SavedState, UnknownJob

_LOOK_EVERY = 1.0
_LOOKS_FOR_SLOTS = 10  # the slots of a job that has just stopped are free some seconds later
_OTHER_STATE = re.compile("state serializer|StateMigrationException|Failed to rollback to checkpoint/savepoint")


async def wait_for_slots(cluster: JobManager, wanted: int) -> None:
    for _ in range(_LOOKS_FOR_SLOTS):
        free = (await cluster.overview())["slots-available"]
        if free >= wanted:
            return
        await asyncio.sleep(_LOOK_EVERY)
    raise FlinkError(f"It needs {wanted} free slots and there are {free}. Add a worker, or use a smaller parallelism")


async def wait_until_healthy(cluster: JobManager, job_id: str) -> SavedState:
    """Every task runs, and the state was saved once: this also proves that it can write its results.

    While a job starts, any failure counts: Flink would try again for ever.
    """
    asked = False
    while True:
        job = next((job for job in await cluster.jobs() if job.id == job_id), None)
        if error := await _error(cluster, job_id):
            raise FlinkError(error)
        if job and job.over:
            raise FlinkError("It ended by itself. A streaming job needs a source without an end")
        if job and job.all_tasks_run:
            if not asked:
                await cluster.start_checkpoint(job_id)
                asked = True
            elif state := await cluster.saved_state(job_id):
                return state
        await asyncio.sleep(_LOOK_EVERY)


async def wait_until_finished(cluster: JobManager, job_id: str) -> None:
    """For a job whose input has an end. Any failure counts."""
    while True:
        job = next((job for job in await cluster.jobs() if job.id == job_id), None)
        if error := await _error(cluster, job_id):
            raise FlinkError(error)
        if job and job.over:
            if job.state != "FINISHED":
                raise FlinkError("It was stopped outside of the platform")
            return
        await asyncio.sleep(_LOOK_EVERY)


async def wait_until_over(cluster: JobManager, job_id: str) -> None:
    while any(job.id == job_id and not job.over for job in await cluster.jobs()):
        await asyncio.sleep(_LOOK_EVERY)


async def _error(cluster: JobManager, job_id: str) -> str:
    try:
        error = await cluster.last_error(job_id)
    except UnknownJob:
        return ""  # so new that Flink does not list it yet
    if _OTHER_STATE.search(error):
        return "The saved state does not fit the new SQL. Deploy it without state to start over"
    return error
