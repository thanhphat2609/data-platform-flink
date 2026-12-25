"""A copy of a table of MySQL in the lake: a streaming job follows every change, a batch job replaces it."""

from collections.abc import Iterator

import pytest

from cluster.http import wait_for
from cluster.machines import run
from cluster.platform import Platform

SHOP = {
    "name": "Shop of the test",
    "kind": "mysql",
    "host": "mysql",
    "port": 3306,
    "database": "shop",
    "username": "platform",
    "password": "local-only",
    "tls": "trust",
    "follow": True,
}


COPY = "SELECT * FROM items"


def mysql(sql: str) -> None:
    run("docker", "exec", "flink-services-mysql-1", "mysql", "-uplatform", "-plocal-only", "shop", "-e", sql)


@pytest.fixture
def platform() -> Platform:
    return Platform()


@pytest.fixture
def copy(platform: Platform) -> Iterator[str]:
    """The id of the job that copies the table "items"."""
    mysql(
        "DROP TABLE IF EXISTS items;"
        "CREATE TABLE items (id BIGINT PRIMARY KEY, name VARCHAR(20), price INT);"
        "INSERT INTO items VALUES (1, 'tea', 5), (2, 'soup', 9)"
    )
    shop = platform.call("POST", "/connections", SHOP)["id"]
    found = platform.call("GET", f"/connections/{shop}/tables/items")
    same = {"columns": found["columns"], "key_columns": found["key_columns"]}
    platform.call("POST", "/tables", {"name": "items", "connection_id": shop, "database_table": "items", **same})
    for name in ("lake_items", "lake_items_daily"):
        platform.call("POST", "/tables", {"name": name, "lake": True, **same})
    job = platform.call("POST", "/jobs", {"name": "Copy items", "sql": COPY, "output": "lake_items"})["id"]
    platform.deploy(job, 1, "earliest")
    yield job
    if platform.call("GET", f"/jobs/{job}")["deployment"]["status"] == "running":
        platform.call("POST", f"/jobs/{job}/stop")
        platform.job_is(job, "stopped")
    platform.call("DELETE", f"/jobs/{job}")
    for table in platform.call("GET", "/tables"):
        if table["name"].endswith(("items", "items_daily")):
            platform.call("DELETE", f"/tables/{table['id']}")
    platform.call("DELETE", f"/connections/{shop}")
    mysql("DROP TABLE items")


def test_a_streaming_copy_follows_every_change(platform: Platform, copy: str) -> None:
    def has(*expected: list) -> None:
        rows = "SELECT id, name, price FROM lake_items"
        wait_for(f"the rows {expected}", lambda: sorted(platform.rows(rows)) == list(expected))

    has([1, "tea", 5], [2, "soup", 9])
    mysql(
        "UPDATE items SET price = 6 WHERE id = 1;DELETE FROM items WHERE id = 2;INSERT INTO items VALUES (3, 'rice', 2)"
    )
    has([1, "tea", 6], [3, "rice", 2])


def test_a_batch_copy_replaces_the_whole_table(platform: Platform, copy: str) -> None:
    task = {"name": "copy", "sql": COPY, "output": "lake_items_daily", "replace": True}
    job = platform.call("POST", "/batch-jobs", {"name": "Copy items daily", "tasks": [task]})["id"]

    def copied() -> list[list]:
        [run] = platform.call("POST", f"/batch-jobs/{job}/runs", {})

        def over() -> dict | None:
            now = platform.call("GET", f"/runs/{run['id']}")
            return now if now["ended_at"] else None

        assert wait_for("the end of the run", over)["status"] == "succeeded"
        return sorted(platform.rows("SELECT id, name, price FROM lake_items_daily"))

    try:
        assert copied() == [[1, "tea", 5], [2, "soup", 9]]
        mysql("DELETE FROM items WHERE id = 2;UPDATE items SET price = 6")
        assert copied() == [[1, "tea", 6]], "a row that is gone in the source is gone in the copy"
    finally:
        platform.call("DELETE", f"/batch-jobs/{job}")


def test_files_are_merged_while_the_copy_goes_on(platform: Platform, copy: str) -> None:
    [table] = [one["id"] for one in platform.call("GET", "/lake") if one["name"] == "lake_items"]
    count = "SELECT COUNT(*), MAX(price) FROM lake_items"
    for price in (10, 20):
        mysql(f"UPDATE items SET price = {price}")
        wait_for(f"the price {price}", lambda price=price: platform.rows(count) == [[2, price]])
    for action in ("merge", "expire", "clean"):
        platform.call("POST", f"/lake/{table}/runs", {"action": action})

        def last(action: str = action) -> dict | None:
            [run, *_] = platform.call("GET", f"/lake/{table}/runs")
            assert run["action"] == action
            return run if run["ended_at"] else None

        run = wait_for(f"the end of {action}", last)
        assert run["status"] == "succeeded", run["note"]
        if action == "merge":
            assert run["before"]["files"] > run["after"]["files"] >= 1
        if action == "expire":
            assert run["after"]["versions"] >= run["before"]["versions"] > 1, "all versions are too young to go"
    mysql("UPDATE items SET price = 30")
    wait_for("a change after all that", lambda: platform.rows(count) == [[2, 30]])
