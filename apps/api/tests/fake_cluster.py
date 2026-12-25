"""A stand-in for a JobManager. Jobs that the fake gateway, or the fake runner, starts show up here."""

import json
import time
from dataclasses import dataclass, field
from uuid import uuid4

import httpx

from .fake_gateway import FakeGateway
from .fake_runner import FakeRunner

TRACE = "org.apache.flink.runtime.JobException: Recovery is suppressed\nCaused by: java.lang.RuntimeException: {}"

METRICS = {
    "Source__orders[1].numRecordsOutPerSecond": 50.0,
    "Source__orders[1].pendingRecords": 1200.0,
    "totals[3]__Writer.numRecordsInPerSecond": 5.0,
    "busyTimeMsPerSecond": 250.0,
    "numRecordsOutPerSecond": 99.0,
}


@dataclass
class FakeJob:
    name: str
    started_from: str | None
    state: str = "RUNNING"
    error: str = ""
    checkpoint: str | None = None
    tasks_wait: bool = False  # it says RUNNING, but its tasks do not run


@dataclass
class FakeCluster:
    starter: FakeGateway | FakeRunner
    slots: int = 4
    broken: dict[str, str] = field(default_factory=dict)  # text in an INSERT → the error its job gets
    refuse_savepoint: str = ""
    misfit: str = ""  # the error of a job that starts from saved state
    slow: bool = False  # batch jobs go on until the test ends them; else they are over at once
    jobs: dict[str, FakeJob] = field(default_factory=dict)
    log: str = ""
    deleted_states: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.starter.on_insert = self._start

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url="http://jobmanager", transport=httpx.MockTransport(self._answer))

    def running(self) -> list[FakeJob]:
        return [job for job in self.jobs.values() if job.state == "RUNNING"]

    def _start(self, statement: str, settings: dict[str, str]) -> str:
        job_id = uuid4().hex
        job = FakeJob(settings["pipeline.name"], settings.get("execution.state-recovery.path"))
        batch = settings.get("execution.runtime-mode") == "batch"
        # A test of a version reads a part of its input, and then the same without an end from a saved state.
        ends = batch or (job.name.startswith("test of") and not job.started_from)
        if ends and not self.slow:
            job.state = "FINISHED"
        for text, error in self.broken.items():
            if text in statement:
                job.state, job.error = "FAILED" if batch else "RESTARTING", error
        if self.misfit and job.started_from:
            job.state, job.error = "RESTARTING", self.misfit
        self.jobs[job_id] = job
        return job_id

    def _answer(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path, request.method
        if path == "/overview":
            return httpx.Response(200, json={"slots-available": self.slots - len(self.running())})
        if path == "/jobs/overview":
            return httpx.Response(200, json={"jobs": [self._line(job_id) for job_id in self.jobs]})
        if path == "/taskmanagers":
            return httpx.Response(200, json={"taskmanagers": [{"id": "worker"}]})
        if path == "/taskmanagers/worker/log":
            return httpx.Response(200, text=self.log)
        if path == "/savepoint-disposal":
            self.deleted_states.append(json.loads(request.content)["savepoint-path"])
            return httpx.Response(202, json={"request-id": "1"})
        if path == "/savepoint-disposal/1":
            return httpx.Response(200, json={"status": {"id": "COMPLETED"}, "operation": {}})
        job_id, _, rest = path.removeprefix("/jobs/").partition("/")
        if job_id not in self.jobs:
            return httpx.Response(404, json={"errors": ["Job not found"]})
        if rest == "vertices/1/subtasks/metrics":
            wanted = request.url.params.get("get", "").split(",")
            numbers = [{"id": name, "sum": n, "max": n} for name, n in METRICS.items() if name in wanted]
            return httpx.Response(200, json=numbers if "get" in request.url.params else [{"id": n} for n in METRICS])
        return self._of_job(job_id, self.jobs[job_id], method, rest)

    def _of_job(self, job_id: str, job: FakeJob, method: str, rest: str) -> httpx.Response:
        if method == "PATCH":
            job.state = "CANCELED"
        elif not rest:
            return httpx.Response(200, json={"vertices": [{"id": "1"}]})
        elif rest == "stop":
            if not self.refuse_savepoint:
                job.state = "FINISHED"
            return httpx.Response(202, json={"request-id": "1"})
        elif rest == "savepoints":
            return httpx.Response(202, json={"request-id": "1"})
        elif rest.startswith("savepoints/"):
            failed = {"failure-cause": {"stack-trace": TRACE.format(self.refuse_savepoint)}}
            operation = failed if self.refuse_savepoint else {"location": f"s3://state/{job_id}"}
            return httpx.Response(200, json={"status": {"id": "COMPLETED"}, "operation": operation})
        elif rest == "exceptions":
            entries = [{"stacktrace": TRACE.format(job.error)}] if job.error else []
            return httpx.Response(200, json={"exceptionHistory": {"entries": entries}})
        elif rest == "checkpoints" and method == "POST":
            job.checkpoint = f"s3://checkpoints/{job_id}"
        elif rest == "checkpoints":
            done = {"external_path": job.checkpoint, "latest_ack_timestamp": time.time() * 1000, "state_size": 10}
            return httpx.Response(200, json={"latest": {"completed": done if job.checkpoint else None}})
        return httpx.Response(202, json={})

    def _line(self, job_id: str) -> dict:
        job = self.jobs[job_id]
        tasks = {"total": 2, "running": 2 if job.state == "RUNNING" and not job.tasks_wait else 0, "finished": 0}
        return {"jid": job_id, "name": job.name, "state": job.state, "tasks": tasks}
