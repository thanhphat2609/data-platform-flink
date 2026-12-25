"""A small client for Flink's SQL Gateway."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx

from .errors import FlinkError, from_gateway


@dataclass(frozen=True)
class Page:
    """A part of a result. `changes` are pairs of a kind (INSERT, UPDATE_AFTER, ...) and a row."""

    columns: list[dict[str, str]] = field(default_factory=list)
    changes: list[tuple[str, list[Any]]] = field(default_factory=list)
    job_id: str | None = None


class GatewaySession:
    def __init__(self, http: httpx.AsyncClient, path: str) -> None:
        self._http = http
        self._path = path

    async def run(self, sql: str) -> list[Page]:
        """Run a statement that ends by itself."""
        return [page async for page in self.stream(sql)]

    async def stream(self, sql: str) -> AsyncIterator[Page]:
        """Run a statement and give its result page by page. Stopping early also stops it on the cluster."""
        handle = (await call(self._http, "POST", f"{self._path}/statements", {"statement": sql}))["operationHandle"]
        operation = f"{self._path}/operations/{handle}"
        path: str | None = f"{operation}/result/0?rowFormat=JSON"
        try:
            while path:
                answer = await call(self._http, "GET", path)
                if answer["resultType"] == "NOT_READY":
                    await asyncio.sleep(0.1)
                    continue
                page = _page(answer)
                yield page
                path = answer.get("nextResultUri")
                if path and not page.changes:
                    await asyncio.sleep(0.2)
        finally:
            await call(self._http, "DELETE", f"{operation}/close")


class Gateway:
    def __init__(self, url: str) -> None:
        self._http = httpx.AsyncClient(base_url=url, timeout=30)

    @asynccontextmanager
    async def session(self, settings: dict[str, str] | None = None) -> AsyncIterator[GatewaySession]:
        # Hints in a query could point a table at another server, so they are off for everybody.
        properties = {"table.dynamic-table-options.enabled": "false", **(settings or {})}
        handle = (await call(self._http, "POST", "/v2/sessions", {"properties": properties}))["sessionHandle"]
        path = f"/v2/sessions/{handle}"
        try:
            yield GatewaySession(self._http, path)
        finally:
            await call(self._http, "DELETE", path)

    async def close(self) -> None:
        await self._http.aclose()


async def call(http: httpx.AsyncClient, method: str, path: str, body: dict | None = None) -> dict[str, Any]:
    try:
        response = await http.request(method, path, json=body)
    except httpx.HTTPError as error:
        raise FlinkError("The SQL Gateway does not answer. Is the live cluster running?") from error
    if response.is_error:
        raise from_gateway(response.text)
    return response.json()


def _page(answer: dict[str, Any]) -> Page:
    results = answer.get("results", {})
    return Page(
        columns=[{"name": c["name"], "type": c["logicalType"]["type"]} for c in results.get("columns", [])],
        changes=[(row["kind"], row["fields"]) for row in results.get("data", [])],
        job_id=answer.get("jobID"),
    )
