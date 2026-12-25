"""A stand-in for Flink's SQL Gateway: it answers as the real one does, from a table of prepared answers."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

ORDERS = [{"name": "city", "logicalType": {"type": "VARCHAR"}}, {"name": "total", "logicalType": {"type": "BIGINT"}}]


@dataclass
class FakeGateway:
    pages: list[list[tuple[str, list]]] = field(default_factory=list)  # changes on each page of a SELECT
    endless: bool = False  # a query on a stream: after the last page there are more, empty ones
    refuse: dict[str, str] = field(default_factory=dict)  # text in a statement → the error it gets
    statements: list[str] = field(default_factory=list)
    answers: dict[str, list[list]] = field(default_factory=dict)  # start of a statement → its rows
    settings: list[dict[str, str]] = field(default_factory=list)  # of every session
    on_insert: Callable[[str, dict[str, str]], str] | None = None  # starts a job and gives its id
    sessions: int = 0  # open now
    closed: int = 0  # operations that were closed

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url="http://gateway", transport=httpx.MockTransport(self._answer))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v2/sessions":
            self.sessions += 1
            self.settings.append(json.loads(request.content)["properties"])
            return httpx.Response(200, json={"sessionHandle": "s"})
        if path.endswith("/statements"):
            self.statements.append(json.loads(request.content)["statement"])
            return httpx.Response(200, json={"operationHandle": str(len(self.statements) - 1)})
        if path.endswith("/close"):
            self.closed += 1
            return httpx.Response(200, json={"status": "CLOSED"})
        if request.method == "DELETE":
            self.sessions -= 1
            return httpx.Response(200, json={"status": "CLOSED"})
        return self._result(path)

    def _result(self, path: str) -> httpx.Response:
        operation, page = map(int, re.search(r"operations/(\d+)/result/(\d+)", path).groups())
        statement = self.statements[operation]
        for text, error in self.refuse.items():
            if text in statement:
                return httpx.Response(500, json={"errors": ["Internal server error.", error]})
        if statement.startswith("INSERT") and self.on_insert:
            return httpx.Response(
                200, json={"resultType": "EOS", "jobID": self.on_insert(statement, self.settings[-1])}
            )
        for start, rows in self.answers.items():
            if statement.startswith(start):
                data = [{"kind": "INSERT", "fields": row} for row in rows]
                return httpx.Response(200, json={"resultType": "EOS", "results": {"columns": ORDERS, "data": data}})
        select = statement.lstrip().upper().startswith(("SELECT", "WITH"))
        pages = self.pages if select else [[("INSERT", ["OK"])]]
        more = page < len(pages) or (select and self.endless)
        body = {
            "resultType": "PAYLOAD" if more else "EOS",
            "results": {
                "columns": ORDERS,
                "data": [{"kind": k, "fields": f} for k, f in (pages[page] if page < len(pages) else [])],
            },
        }
        if more:
            body["nextResultUri"] = f"/v2/sessions/s/operations/{operation}/result/{page + 1}?rowFormat=JSON"
        return httpx.Response(200, json=body)
