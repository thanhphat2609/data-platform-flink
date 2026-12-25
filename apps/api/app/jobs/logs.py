"""The log lines of one job, from all workers. The image writes the id of the job into each line."""

import asyncio

from ..flink.jobmanager import JobManager

LINES = 500


async def lines_of(cluster: JobManager, flink_job_id: str) -> list[str]:
    """The newest lines, the oldest of them first."""
    workers = await cluster.workers()
    logs = await asyncio.gather(*(cluster.worker_log(worker["id"]) for worker in workers))
    entries: list[str] = []
    for text in logs:
        entries += _entries(text, flink_job_id)
    return sorted(entries)[-LINES:]  # each starts with its time


def _entries(text: str, flink_job_id: str) -> list[str]:
    """An entry is a line with the job's id, and the lines of a stack trace that follow it."""
    mark, found, taking = f"[{flink_job_id}]", [], False
    for line in text.splitlines():
        if line[:2] == "20" and " " in line:  # a new entry starts with its date
            taking = mark in line
            if taking:
                found.append(line.replace(f"{mark} ", "", 1))
        elif taking:
            found[-1] += f"\n{line}"
    return found
