"""The options that Flink needs to read and write a table of the lake."""

from dataclasses import dataclass

from .catalog import CATALOG, NAMESPACE, ROLES, TOKEN, USER


@dataclass(frozen=True)
class Lake:
    url: str  # of the catalog, as the workers reach it
    secret: str
    files: dict[str, str]  # how to reach the storage: Iceberg's options for S3 or Azure

    def options(self, table: str) -> dict[str, str]:
        return {
            "connector": "iceberg",
            "catalog-type": "rest",
            "catalog-name": CATALOG,
            "catalog-database": NAMESPACE,
            "catalog-table": table,
            **self.catalog(),
        }

    def catalog(self) -> dict[str, str]:
        """How to sign in to the catalog and reach the files, for all tables."""
        return {
            "uri": f"{self.url}/api/catalog",
            "warehouse": CATALOG,
            "credential": f"{USER}:{self.secret}",
            "scope": ROLES,
            "oauth2-server-uri": f"{self.url}{TOKEN}",
            **self.files,
        }


def follow(read_from: str, since_ms: int | None) -> dict[str, str]:
    """Go on with every new version of the table. Only for tables without a key: Flink cannot follow a replaced row."""
    start = {"starting-strategy": "TABLE_SCAN_THEN_INCREMENTAL"}
    if read_from == "latest":
        start = {"starting-strategy": "INCREMENTAL_FROM_LATEST_SNAPSHOT"}
    if since_ms is not None:
        start = {
            "starting-strategy": "INCREMENTAL_FROM_SNAPSHOT_TIMESTAMP",
            "start-snapshot-timestamp": str(since_ms),
        }
    return {"streaming": "true", "monitor-interval": "10s", **start}
