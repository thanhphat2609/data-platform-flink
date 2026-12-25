"""A small client for the Iceberg catalog, Apache Polaris: the one place that knows which tables the lake has.

Flink reads and writes the rows. The platform makes, changes and drops the tables, through the REST interface that is a
standard of Iceberg. Only making the catalog itself is special to Polaris.
"""

import time
from itertools import count
from typing import Any

import httpx

from .types import Column, lake_type

CATALOG = "lake"
NAMESPACE = "data"
USER = "platform"
ROLES = "PRINCIPAL_ROLE:ALL"
TOKEN = "/api/catalog/v1/oauth/tokens"
_MANAGE = "/api/management/v1/catalogs"
_NAMESPACES = f"/api/catalog/v1/{CATALOG}/namespaces"
_TABLES = f"{_NAMESPACES}/{NAMESPACE}/tables"


class LakeError(Exception):
    """`refused`: the catalog said no. Otherwise it does not answer."""

    def __init__(self, message: str, refused: bool = False) -> None:
        super().__init__(message)
        self.refused = refused


class Catalog:
    def __init__(self, url: str, secret: str, location: str, storage: dict[str, Any]) -> None:
        """`storage` is what the catalog must know to write to `location`: the "storageConfigInfo" of Polaris."""
        self._http = httpx.AsyncClient(base_url=url, timeout=30)
        self._secret = secret
        self._location = location
        self._storage = storage
        self._token = ""
        self._token_until = 0.0
        self._is_there = False

    async def create(self, name: str, columns: list[Column], key: list[str]) -> None:
        await self._make_catalog()
        ids = count(1)
        numbers = {column["name"]: next(ids) for column in columns}
        fields = [
            {
                "id": numbers[column["name"]],
                "name": column["name"],
                "type": lake_type(column["type"]).iceberg(ids),
                "required": column["name"] in key,
            }
            for column in columns
        ]
        schema = {"type": "struct", "fields": fields, "identifier-field-ids": [numbers[name] for name in key]}
        # With a key, a new row takes the place of the old one. Flink reads this from the table only.
        properties = {"format-version": "2", **({"write.upsert.enabled": "true"} if key else {})}
        # Each commit writes a list of all versions of the last days. It is long, and packs well.
        properties["write.metadata.compression-codec"] = "gzip"
        if not await self._call("POST", _TABLES, {"name": name, "schema": schema, "properties": properties}, but=409):
            raise LakeError(f"The lake already has a table {name}", refused=True)

    async def metadata(self, name: str) -> dict[str, Any]:
        """All that Iceberg knows about a table: its schemas, its versions, and the numbers of each version."""
        return (await self._call("GET", f"{_TABLES}/{name}"))["metadata"]

    async def change(self, name: str, columns: list[Column]) -> None:
        """Add the columns that the table does not have yet, and give the others the types in `columns`."""
        found = await self.metadata(name)
        now = found["current-schema-id"]
        schema = next(one for one in found["schemas"] if one["schema-id"] == now)
        there = {field["name"]: field for field in schema["fields"]}
        ids = count(found["last-column-id"] + 1)
        for column in columns:
            kind = lake_type(column["type"])
            if column["name"] not in there:
                field = {"id": next(ids), "name": column["name"], "type": kind.iceberg(ids), "required": False}
                schema["fields"].append(field)
            elif not kind.inside:  # what is inside a type never changes
                there[column["name"]]["type"] = kind.iceberg(ids)
        schema["schema-id"] = max(one["schema-id"] for one in found["schemas"]) + 1
        change = {
            "requirements": [{"type": "assert-current-schema-id", "current-schema-id": now}],
            "updates": [{"action": "add-schema", "schema": schema}, {"action": "set-current-schema", "schema-id": -1}],
        }
        await self._call("POST", f"{_TABLES}/{name}", change)

    async def drop(self, name: str) -> None:
        """With its files. Does nothing when there is no such table."""
        await self._call("DELETE", f"{_TABLES}/{name}?purgeRequested=true", but=404)

    async def close(self) -> None:
        await self._http.aclose()

    async def _make_catalog(self) -> None:
        """On the first use. Safe to do again."""
        if self._is_there:
            return
        properties = {"default-base-location": self._location, "polaris.config.drop-with-purge.enabled": "true"}
        storage = {**self._storage, "allowedLocations": [self._location]}
        catalog = {"name": CATALOG, "type": "INTERNAL", "properties": properties, "storageConfigInfo": storage}
        await self._call("POST", _MANAGE, {"catalog": catalog}, but=409)
        grant = {"type": "catalog", "privilege": "CATALOG_MANAGE_CONTENT"}  # to delete files, too
        await self._call("PUT", f"{_MANAGE}/{CATALOG}/catalog-roles/catalog_admin/grants", {"grant": grant})
        await self._call("POST", _NAMESPACES, {"namespace": [NAMESPACE]}, but=409)
        self._is_there = True

    async def _call(self, method: str, path: str, body: dict | None = None, but: int = 0) -> dict[str, Any]:
        """`but` is a status that is no error here. Its answer is empty."""
        headers = {"Authorization": f"Bearer {await self._sign_in()}"}
        response = await self._send(method, path, json=body, headers=headers)
        if response.status_code == but:
            return {}
        if response.is_error:
            raise LakeError(f"The catalog of the lake says: {_reason(response)}", refused=True)
        return response.json() if response.content else {"done": True}

    async def _sign_in(self) -> str:
        if time.monotonic() > self._token_until:
            who = {"grant_type": "client_credentials", "client_id": USER, "client_secret": self._secret}
            response = await self._send("POST", TOKEN, data={**who, "scope": ROLES})
            if response.is_error:
                raise LakeError("The catalog of the lake does not take the platform's secret")
            answer = response.json()
            self._token, self._token_until = answer["access_token"], time.monotonic() + answer["expires_in"] / 2
        return self._token

    async def _send(self, method: str, path: str, **what: Any) -> httpx.Response:
        try:
            return await self._http.request(method, path, **what)
        except httpx.HTTPError as error:
            raise LakeError("The catalog of the lake does not answer") from error


def _reason(response: httpx.Response) -> str:
    try:
        return response.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return f"status {response.status_code}"
