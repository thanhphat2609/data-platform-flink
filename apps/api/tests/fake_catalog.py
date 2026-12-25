"""A stand-in for Apache Polaris: it keeps the schemas of tables, and refuses what the real one refuses."""

import json
import time
from dataclasses import dataclass, field

import httpx

TABLES = "/api/catalog/v1/lake/namespaces/data/tables"


@dataclass
class FakeCatalog:
    tables: dict[str, dict] = field(default_factory=dict)  # the metadata of each table
    made: bool = False  # the catalog itself
    token: str = "a-token"

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url="http://catalog", transport=httpx.MockTransport(self._answer))

    def fields(self, table: str) -> dict[str, str | dict]:
        """The columns of a table now, and their types."""
        return {one["name"]: one["type"] for one in self.tables[table]["schemas"][-1]["fields"]}

    def write(self, table: str, files: int, size: int, deletes: int = 0) -> None:
        """A commit of a job. Each file has one row, and the deleted rows are in one file."""
        added = {"added-data-files": files, "added-files-size": size, "added-delete-files": int(deletes > 0)}
        now = self._newest(table)
        totals = {"data-files": files, "files-size": size, "records": files}
        totals |= {"delete-files": int(deletes > 0), "position-deletes": deletes}
        together = {f"total-{name}": int(now.get(f"total-{name}", 0)) + more for name, more in totals.items()}
        self._commit(table, {"operation": "append", **added, **together})

    def merge(self, table: str) -> None:
        size = self._newest(table)["total-files-size"]
        self._commit(table, {"operation": "replace", "total-data-files": 1, "total-files-size": size})

    def _newest(self, table: str) -> dict:
        return self.tables[table].get("snapshots", [{"summary": {}}])[-1]["summary"]

    def _commit(self, table: str, summary: dict) -> None:
        found = self.tables[table]
        versions = found.get("snapshots", [])
        number = len(versions) + 1
        new = {"snapshot-id": number, "sequence-number": number, "timestamp-ms": int(time.time() * 1000)}
        new["summary"] = {name: str(value) for name, value in summary.items()}
        found["snapshots"], found["current-snapshot-id"] = [*versions, new], number

    def _answer(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/oauth/tokens"):
            return httpx.Response(200, json={"access_token": self.token, "expires_in": 3600})
        if request.headers["Authorization"] != f"Bearer {self.token}":
            return _refuse(401, "Not signed in")
        body = json.loads(request.content) if request.content else {}
        if path.startswith("/api/management"):
            there, self.made = self.made, True
            return _refuse(409, "exists") if there and path.endswith("/catalogs") else httpx.Response(201)
        if path == TABLES:
            return self._create(body)
        if path.startswith(TABLES):
            return self._table(request.method, path.removeprefix(f"{TABLES}/"), body)
        return httpx.Response(200, json={})

    def _create(self, body: dict) -> httpx.Response:
        if body["name"] in self.tables:
            return _refuse(409, "exists")
        schema = {**body["schema"], "schema-id": 0}
        found = {"properties": body["properties"], "schemas": [schema], "current-schema-id": 0, "last-column-id": 99}
        self.tables[body["name"]] = found
        return httpx.Response(200, json={"metadata": found})

    def _table(self, method: str, name: str, body: dict) -> httpx.Response:
        if name not in self.tables:
            return _refuse(404, f"Table does not exist: {name}")
        found = self.tables[name]
        if method == "DELETE":
            del self.tables[name]
            return httpx.Response(204)
        if method == "POST":
            if body["requirements"][0]["current-schema-id"] != found["current-schema-id"]:
                return _refuse(409, "Somebody else was faster")
            schema = body["updates"][0]["schema"]
            found["schemas"].append(schema)
            found["current-schema-id"] = schema["schema-id"]
        return httpx.Response(200, json={"metadata": found})


def _refuse(status: int, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"message": message, "code": status}})
