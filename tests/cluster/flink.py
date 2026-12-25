"""What the tests ask from a Flink cluster: its SQL Gateway and its JobManager."""

import time
from dataclasses import dataclass, field

from cluster.http import call


@dataclass(frozen=True)
class Cluster:
    jobmanager: str
    gateway: str

    def overview(self) -> dict:
        return call("GET", f"{self.jobmanager}/overview")

    def job(self, job_id: str) -> dict:
        return call("GET", f"{self.jobmanager}/jobs/{job_id}")

    def checkpoints(self, job_id: str) -> dict:
        return call("GET", f"{self.jobmanager}/jobs/{job_id}/checkpoints")

    def cancel(self, job_id: str) -> None:
        call("PATCH", f"{self.jobmanager}/jobs/{job_id}?mode=cancel")

    def hosts(self, job_id: str) -> set[str]:
        """The workers that run a part of the job. Flink gives "worker-1.flink-platform:6232"."""
        found: set[str] = set()
        for vertex in self.job(job_id)["vertices"]:
            detail = call("GET", f"{self.jobmanager}/jobs/{job_id}/vertices/{vertex['id']}")
            found |= {task["endpoint"].split(".")[0] for task in detail["subtasks"] if task["status"] == "RUNNING"}
        return found

    def is_running(self, job_id: str) -> bool:
        """Every task runs, not only the job: a job also says RUNNING while it waits for slots."""
        job = self.job(job_id)
        return job["state"] == "RUNNING" and all(v["status"] == "RUNNING" for v in job["vertices"])

    def session(self, **settings: str) -> "Session":
        properties = {key.replace("__", "."): value for key, value in settings.items()}
        handle = call("POST", f"{self.gateway}/v1/sessions", {"properties": properties})["sessionHandle"]
        return Session(f"{self.gateway}/v2/sessions/{handle}")


@dataclass
class Result:
    rows: list[list] = field(default_factory=list)
    job_id: str | None = None


@dataclass(frozen=True)
class Session:
    url: str

    def run(self, sql: str) -> Result:
        """Run a statement that ends by itself, and read all of its rows."""
        return self._read(self._start(sql), rows=None)

    def first_rows(self, sql: str, rows: int) -> Result:
        """Read some rows, then stop the query. A query on Kafka never ends by itself, not even with LIMIT."""
        operation = self._start(sql)
        try:
            return self._read(operation, rows)
        finally:
            call("DELETE", f"{operation}/close")  # "cancel" is refused once the rows are flowing

    def close(self) -> None:
        call("DELETE", self.url)

    def _start(self, sql: str) -> str:
        handle = call("POST", f"{self.url}/statements", {"statement": sql})["operationHandle"]
        return f"{self.url}/operations/{handle}"

    def _read(self, operation: str, rows: int | None, seconds: float = 60) -> Result:
        result = Result()
        page: str | None = f"{operation}/result/0?rowFormat=JSON"
        end = time.monotonic() + seconds
        while page and (rows is None or len(result.rows) < rows):
            assert time.monotonic() < end, f"No end of the result after {seconds:.0f} s: {len(result.rows)} rows"
            answer = call("GET", page)
            data = answer.get("results", {}).get("data", [])
            result.job_id = answer.get("jobID") or result.job_id
            result.rows += [row["fields"] for row in data]
            if answer["resultType"] != "NOT_READY":
                following = answer.get("nextResultUri")
                page = self.url.split("/v2/")[0] + following if following else None
            if not data:
                time.sleep(0.2)
        return result
