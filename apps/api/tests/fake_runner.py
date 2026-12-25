"""A stand-in for the runner. The real one is tested in apps/runner."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class FakeRunner:
    asked: list[dict[str, Any]] = field(default_factory=list)
    answers: dict[str, dict[str, Any]] = field(default_factory=dict)  # by action
    on_insert: Callable[[str, dict[str, str]], str] | None = None  # starts a job and gives its id

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url="http://runner", transport=httpx.MockTransport(self._answer))

    def last(self, action: str) -> dict[str, Any]:
        return next(one for one in reversed(self.asked) if one["action"] == action)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        asked = json.loads(request.content)
        self.asked.append(asked)
        if asked["action"] in self.answers:
            return httpx.Response(200, json=self.answers[asked["action"]])
        if asked["action"] == "submit" and self.on_insert:
            return httpx.Response(
                200, json={"job_id": self.on_insert(asked["sql"] or asked["python"], asked["settings"])}
            )
        if asked["action"] == "maintain" and self.on_insert:
            return httpx.Response(200, json={"job_id": self.on_insert(asked["table"], {"pipeline.name": "work"})})
        return httpx.Response(200, json={})
