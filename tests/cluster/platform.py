"""The platform as a person uses it: its API, signed in as the admin."""

import time
from http.cookiejar import CookieJar
from typing import Any
from urllib.request import HTTPCookieProcessor, build_opener

from cluster.http import call, wait_for

ADMIN = {"email": "admin@example.com", "password": "local-only-password"}


class Platform:
    def __init__(self) -> None:
        self._opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.call("POST", "/auth/sign-in", ADMIN)

    def call(self, method: str, path: str, body: dict | None = None) -> Any:
        return call(method, f"http://127.0.0.1:8080/api/v1{path}", body, self._opener)

    def rows(self, sql: str) -> list[list]:
        """All rows of a query that ends by itself."""
        run = self.call("POST", "/queries", {"sql": sql, "read_from": "latest"})["id"]

        def ended() -> dict | None:
            now = self.call("GET", f"/queries/{run}?version=-1")
            return now if now["ended_at"] else None

        done = wait_for("the rows", ended)
        if done["error"]:
            raise RuntimeError(done["error"])
        return done["rows"]

    def job_is(self, job: str, status: str) -> dict:
        def ready() -> dict | None:
            now = self.call("GET", f"/jobs/{job}")
            if status != "failed" and now["deployment"]["status"] == "failed":
                raise AssertionError(now["deployment"]["note"])
            return now if not now["busy"] and now["deployment"]["status"] == status else None

        return wait_for(f"the job to be {status}", ready, 150)

    def deploy(self, job: str, version: int, start: str = "state") -> None:
        self.call("POST", f"/jobs/{job}/deploy", {"version": version, "start": start})
        time.sleep(1)
        self.job_is(job, "running")
