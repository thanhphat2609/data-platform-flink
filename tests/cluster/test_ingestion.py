"""A copy of a table of MySQL in the lake: it follows changes, and is paused when the source changes too much."""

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
    source = {"connection_id": shop, "database_table": "items"}
    body = {"name": "lake_items", **source, "columns": found["columns"], "key_columns": found["key_columns"]}
    job = platform.call("POST", "/ingestions", body)["job"]["id"]
    platform.deploy(job, 1, "earliest")
    yield job
    if platform.call("GET", f"/jobs/{job}")["deployment"]["status"] == "running":
        platform.call("POST", f"/jobs/{job}/stop")
        platform.job_is(job, "stopped")
    platform.call("DELETE", f"/jobs/{job}")
    for table in platform.call("GET", "/tables"):
        if table["name"].startswith("lake_items"):
            platform.call("DELETE", f"/tables/{table['id']}")
    platform.call("DELETE", f"/connections/{shop}")
    mysql("DROP TABLE items")


def test_a_copy_follows_its_source_and_survives_a_change_of_it(platform: Platform, copy: str) -> None:
    def has(*expected: list, columns: str = "id, name, price") -> None:
        sql = f"SELECT {columns} FROM lake_items"
        wait_for(f"the rows {expected}", lambda: sorted(platform.rows(sql)) == list(expected))

    has([1, "tea", 5], [2, "soup", 9])
    mysql(
        "UPDATE items SET price = 6 WHERE id = 1;DELETE FROM items WHERE id = 2;INSERT INTO items VALUES (3, 'rice', 2)"
    )
    has([1, "tea", 6], [3, "rice", 2])

    mysql("ALTER TABLE items DROP COLUMN price, ADD COLUMN size INT")
    paused = platform.job_is(copy, "stopped")
    assert "price is gone" in paused["deployment"]["note"]
    mysql("INSERT INTO items VALUES (4, 'cake', 30)")

    accepted = platform.call("POST", f"/ingestions/{copy}/accept")
    platform.deploy(copy, accepted["job"]["newest_version"]["number"])
    has([1, "tea", 6, None], [3, "rice", 2, None], [4, "cake", None, 30], columns="id, name, price, size")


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
