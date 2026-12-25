"""How fast a job reads and writes, how far it is behind, and how busy it is."""

import re
from typing import TypedDict

from .jobmanager import JobManager

# Flink names a metric after its operator, such as "Source__orders[1].pendingRecords".
_READ = re.compile(r"Source__.+\.numRecordsOutPerSecond")
_WAITING = re.compile(r"Source__.+\.pendingRecords")
_WRITTEN = re.compile(r"(Sink__.+|.+__Writer)\.numRecordsInPerSecond")
_BUSY = re.compile(r"busyTimeMsPerSecond")


class Numbers(TypedDict):
    read_per_second: float
    written_per_second: float
    waiting: int
    busy_percent: float


async def measure(cluster: JobManager, job_id: str) -> Numbers | None:
    """None when the job has just started and Flink has no numbers yet."""
    read = written = waiting = busy = 0.0
    seen = False
    for vertex in await cluster.vertices(job_id):
        names = await cluster.metric_names(job_id, vertex)
        wanted = [name for name in names if any(one.fullmatch(name) for one in (_READ, _WAITING, _WRITTEN, _BUSY))]
        for metric in await cluster.metrics(job_id, vertex, wanted) if wanted else ():
            seen = True
            name = metric["id"]
            if _READ.fullmatch(name):
                read += metric["sum"]
            elif _WAITING.fullmatch(name):
                waiting += metric["sum"]
            elif _WRITTEN.fullmatch(name):
                written += metric["sum"]
            else:
                busy = max(busy, metric["max"] / 10)  # milliseconds of a second → percent
    if not seen:
        return None
    return Numbers(read_per_second=read, written_per_second=written, waiting=int(waiting), busy_percent=min(busy, 100))
