"""A small client for a JobManager's REST API."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
from pydantic import BaseModel, Field

from .errors import FlinkError, from_trace


class UnknownJob(FlinkError):
    """The cluster answers, but it does not know this job."""


class SavedState(BaseModel):
    path: str
    at: datetime
    size: int | None = None  # bytes


class RunningJob(BaseModel):
    """A line of /jobs/overview."""

    id: str = Field(alias="jid")
    name: str
    state: str
    tasks: dict[str, int]

    @property
    def over(self) -> bool:
        return self.state in ("FAILED", "CANCELED", "FINISHED")

    @property
    def all_tasks_run(self) -> bool:
        """A job also says RUNNING while its tasks wait for slots."""
        return self.state == "RUNNING" and self.tasks["running"] + self.tasks["finished"] == self.tasks["total"]


class JobManager:
    def __init__(self, url: str) -> None:
        self._http = httpx.AsyncClient(base_url=url, timeout=10)

    async def overview(self) -> dict[str, Any]:
        return await self._call("GET", "/overview")

    async def jobs(self) -> list[RunningJob]:
        return [RunningJob(**job) for job in (await self._call("GET", "/jobs/overview"))["jobs"]]

    async def last_error(self, job_id: str) -> str:
        """The newest error of a job as one sentence, or an empty text."""
        history = (await self._call("GET", f"/jobs/{job_id}/exceptions?maxExceptions=1"))["exceptionHistory"]
        return from_trace(history["entries"][0]["stacktrace"]).message if history["entries"] else ""

    async def saved_state(self, job_id: str) -> SavedState | None:
        """The newest checkpoint of a running job."""
        latest = (await self._call("GET", f"/jobs/{job_id}/checkpoints"))["latest"]["completed"]
        if not latest:
            return None
        at = datetime.fromtimestamp(latest["latest_ack_timestamp"] / 1000, UTC)
        return SavedState(path=latest["external_path"], at=at, size=latest["state_size"])

    async def start_checkpoint(self, job_id: str) -> None:
        await self._call("POST", f"/jobs/{job_id}/checkpoints", {"checkpointType": "CONFIGURED"})

    async def start_stop(self, job_id: str) -> str:
        """Save the state, then stop. Gives an id to ask `saved_at` with."""
        return (await self._call("POST", f"/jobs/{job_id}/stop", {"drain": False}))["request-id"]

    async def start_copy(self, job_id: str) -> str:
        """Save the state while the job goes on. Gives an id to ask `saved_at` with."""
        return (await self._call("POST", f"/jobs/{job_id}/savepoints", {"cancel-job": False}))["request-id"]

    async def saved_at(self, job_id: str, request_id: str) -> str:
        """Waits until the state is saved, and gives its path."""
        while (path := await self._saved_at(job_id, request_id)) is None:
            await asyncio.sleep(0.5)
        return path

    async def _saved_at(self, job_id: str, request_id: str) -> str | None:
        """None while it is being saved."""
        answer = await self._call("GET", f"/jobs/{job_id}/savepoints/{request_id}")
        if answer["status"]["id"] != "COMPLETED":
            return None
        operation = answer["operation"]
        if "failure-cause" in operation:
            raise FlinkError(from_trace(operation["failure-cause"]["stack-trace"]).message)
        return operation["location"]

    async def cancel(self, job_id: str) -> None:
        await self._call("PATCH", f"/jobs/{job_id}?mode=cancel")

    async def vertices(self, job_id: str) -> list[str]:
        """The ids of the parts of a job."""
        return [vertex["id"] for vertex in (await self._call("GET", f"/jobs/{job_id}"))["vertices"]]

    async def metric_names(self, job_id: str, vertex: str) -> list[str]:
        answer = await self._send("GET", f"/jobs/{job_id}/vertices/{vertex}/subtasks/metrics")
        return [metric["id"] for metric in answer.json()]

    async def metrics(self, job_id: str, vertex: str, names: list[str]) -> list[dict[str, Any]]:
        """Each with its sum and its largest value over all subtasks."""
        url = httpx.URL(f"/jobs/{job_id}/vertices/{vertex}/subtasks/metrics", params={"get": ",".join(names)})
        return (await self._send("GET", str(url))).json()

    async def delete_state(self, path: str) -> None:
        """Delete a savepoint or a checkpoint from the shared storage."""
        request = (await self._call("POST", "/savepoint-disposal", {"savepoint-path": path}))["request-id"]
        while True:
            answer = await self._call("GET", f"/savepoint-disposal/{request}")
            if answer["status"]["id"] == "COMPLETED":
                break
            await asyncio.sleep(0.5)
        if "failure-cause" in answer["operation"]:
            raise from_trace(answer["operation"]["failure-cause"]["stack-trace"])

    async def workers(self) -> list[dict[str, Any]]:
        return (await self._call("GET", "/taskmanagers"))["taskmanagers"]

    async def worker_log(self, worker_id: str) -> str:
        return (await self._send("GET", f"/taskmanagers/{worker_id}/log")).text

    async def close(self) -> None:
        await self._http.aclose()

    async def _call(self, method: str, path: str, body: dict | None = None) -> dict[str, Any]:
        return (await self._send(method, path, body)).json()

    async def _send(self, method: str, path: str, body: dict | None = None) -> httpx.Response:
        try:
            response = await self._http.request(method, path, json=body)
        except httpx.HTTPError as error:
            raise FlinkError("The JobManager does not answer") from error
        if response.status_code == 404:
            raise UnknownJob("Flink does not know this job")
        if response.is_error:
            raise FlinkError(f"The JobManager refused: {from_trace(_errors(response)).message}")
        return response


def _errors(response: httpx.Response) -> str:
    try:
        return "\n".join(response.json()["errors"])
    except (ValueError, KeyError, TypeError):
        return response.text
