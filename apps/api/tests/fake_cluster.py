"""A stand-in for the JobManager of the jobs cluster. Jobs that the fake gateway starts show up here."""

import time
from dataclasses import dataclass, field
from uuid import uuid4

import httpx

from .fake_gateway import FakeGateway

TRACE = "org.apache.flink.runtime.JobException: Recovery is suppressed\nCaused by: java.lang.RuntimeException: {}"


@dataclass
class FakeJob:
    name: str
    started_from: str | None
    state: str = "RUNNING"
    error: str = ""
    checkpoint: str | None = None


@dataclass
class FakeCluster:
    gateway: FakeGateway
    slots: int = 4
    broken: dict[str, str] = field(default_factory=dict)  # text in an INSERT → the error its job gets
    refuse_savepoint: str = ""
    slow: bool = False  # batch jobs go on until the test ends them; else they are over at once
    jobs: dict[str, FakeJob] = field(default_factory=dict)
    log: str = ""

    def __post_init__(self) -> None:
        self.gateway.on_insert = self._start

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url="http://jobmanager", transport=httpx.MockTransport(self._answer))

    def running(self) -> list[FakeJob]:
        return [job for job in self.jobs.values() if job.state == "RUNNING"]

    def _start(self, statement: str, settings: dict[str, str]) -> str:
        job_id = uuid4().hex
        job = FakeJob(settings["pipeline.name"], settings.get("execution.state-recovery.path"))
        batch = settings.get("execution.runtime-mode") == "batch"
        if batch and not self.slow:
            job.state = "FINISHED"
        for text, error in self.broken.items():
            if text in statement:
                job.state, job.error = "FAILED" if batch else "RESTARTING", error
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
        job_id, _, rest = path.removeprefix("/jobs/").partition("/")
        if job_id not in self.jobs:
            return httpx.Response(404, json={"errors": ["Job not found"]})
        return self._of_job(job_id, self.jobs[job_id], method, rest)

    def _of_job(self, job_id: str, job: FakeJob, method: str, rest: str) -> httpx.Response:
        if method == "PATCH":
            job.state = "CANCELED"
        elif rest == "stop":
            if not self.refuse_savepoint:
                job.state = "FINISHED"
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
        tasks = {"total": 2, "running": 2 if job.state == "RUNNING" else 0, "finished": 0}
        return {"jid": job_id, "name": job.name, "state": job.state, "tasks": tasks}
