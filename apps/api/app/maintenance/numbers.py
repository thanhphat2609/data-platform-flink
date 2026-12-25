"""How the files of a table of the lake are doing, read from what the catalog knows. No file is opened for it."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Numbers:
    files: int = 0  # with rows
    bytes: int = 0
    rows: int = 0  # as stored: replaced rows are in it until the files are merged
    delete_files: int = 0  # they say which stored rows do not count any more
    deletes: int = 0  # rows in these files
    versions: int = 0
    oldest_ms: int | None = None  # of the versions that are not the newest one
    # Since files were merged the last time:
    new_files: int = 0
    new_bytes: int = 0
    new_delete_files: int = 0


def numbers_of(metadata: dict[str, Any]) -> Numbers:
    """`metadata` is Iceberg's own description of a table."""
    versions = sorted(metadata.get("snapshots", []), key=lambda one: one["sequence-number"])
    now = metadata.get("current-snapshot-id")
    newest = next((one["summary"] for one in versions if one["snapshot-id"] == now), None)
    if newest is None:
        return Numbers()  # nothing was written yet
    merges = [place for place, one in enumerate(versions) if one["summary"]["operation"] == "replace"]
    since = [one["summary"] for one in versions[merges[-1] + 1 if merges else 0 :]]
    old = [one["timestamp-ms"] for one in versions if one["snapshot-id"] != now]
    return Numbers(
        files=_sum([newest], "total-data-files"),
        bytes=_sum([newest], "total-files-size"),
        rows=_sum([newest], "total-records"),
        delete_files=_sum([newest], "total-delete-files"),
        deletes=_sum([newest], "total-equality-deletes") + _sum([newest], "total-position-deletes"),
        versions=len(versions),
        oldest_ms=min(old, default=None),
        new_files=_sum(since, "added-data-files"),
        new_bytes=_sum(since, "added-files-size"),
        new_delete_files=_sum(since, "added-delete-files"),
    )


def _sum(summaries: list[dict[str, str]], name: str) -> int:
    return sum(int(summary.get(name, 0)) for summary in summaries)
