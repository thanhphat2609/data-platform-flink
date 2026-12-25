"""A small client for a JobManager's REST API."""

from typing import Any

import httpx

from .errors import FlinkError


class JobManager:
    def __init__(self, url: str) -> None:
        self._http = httpx.AsyncClient(base_url=url, timeout=10)

    async def overview(self) -> dict[str, Any]:
        return await self._get("/overview")

    async def close(self) -> None:
        await self._http.aclose()

    async def _get(self, path: str) -> dict[str, Any]:
        try:
            response = await self._http.get(path)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise FlinkError("The JobManager does not answer") from error
        return response.json()
