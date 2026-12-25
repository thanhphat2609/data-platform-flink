"""Copies into the lake: making one, a source that changes, and going on after that."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from app.ingestion import messages
from app.jobs import health
from app.main import app

from .conftest import add_person, connect, sign_in_as
from .fake_catalog import FakeCatalog
from .fake_cluster import FakeCluster
from .fake_gateway import FakeGateway

URL = "/api/v1/ingestions"
COLUMNS = [{"name": "id", "type": "BIGINT"}, {"name": "price", "type": "INT"}, {"name": "note", "type": "STRING"}]


@pytest.fixture(autouse=True)
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "_LOOK_EVERY", 0.01)


def database_has(gateway: FakeGateway, **columns: str) -> None:
    """The columns of the table "items", as MySQL describes them."""
    gateway.answers["SELECT * FROM `COLUMNS`"] = [
        ["shop", "items", name, place, kind, "PRI" if name == "id" else ""]
        for place, (name, kind) in enumerate(columns.items())
    ]


@pytest.fixture
def body(client: TestClient, gateway: FakeGateway) -> dict:
    """What the form sends to copy the table "items"."""
    database_has(gateway, id="bigint", price="int", note="varchar(20)")
    connection = connect(client, follow=True)
    source = {"connection_id": connection["id"], "database_table": "items"}
    return {"name": "lake_items", **source, "columns": COLUMNS, "key_columns": ["id"]}


@pytest.fixture
def copy(client: TestClient, body: dict) -> dict:
    made = client.post(URL, json=body)
    assert made.status_code == 201, made.text
    return made.json()


def deploy(client: TestClient, copy: dict, version: int = 1, start: str = "earliest") -> None:
    answer = client.post(f"/api/v1/jobs/{copy['job']['id']}/deploy", json={"version": version, "start": start})
    assert answer.status_code == 202, answer.text
    until(client, lambda now: now["job"]["deployment"]["status"] == "running")


def until(client: TestClient, ready) -> dict:
    for _ in range(200):
        [now] = client.get(URL).json()
        if ready(now):
            return now
        time.sleep(0.02)
    raise AssertionError(now)


def newest_sql(client: TestClient, copy: dict) -> str:
    return client.get(f"/api/v1/jobs/{copy['job']['id']}").json()["versions"][0]["sql"]


def test_a_new_copy_is_two_tables_and_a_job(client: TestClient, catalog: FakeCatalog, copy: dict) -> None:
    assert (copy["source"], copy["connection"], copy["table"], copy["changes"]) == ("items", "Shop", "lake_items", [])
    assert catalog.fields("lake_items") == {
        "id": "long",
        "price": "int",
        "note": "string",
        "_ingested_at": "timestamptz",
    }
    assert copy["job"]["name"] == "Copy lake_items"
    assert copy["job"]["newest_version"]["sql"] == (
        "SELECT\n  `id`,\n  `price`,\n  `note`,\n  CURRENT_TIMESTAMP AS `_ingested_at`\nFROM lake_items_source"
    )
    tables = {table["name"]: table for table in client.get("/api/v1/tables").json()}
    assert tables.keys() == {"lake_items", "lake_items_source"}


def test_the_job_follows_the_database(client: TestClient, gateway: FakeGateway, copy: dict) -> None:
    deploy(client, copy)
    insert = next(one for one in reversed(gateway.statements) if one.startswith("INSERT"))
    assert insert.startswith("INSERT INTO `lake_items` (`id`, `price`, `note`, `_ingested_at`)\nSELECT")
    source = next(one for one in reversed(gateway.statements) if "TABLE `lake_items_source`" in one)
    assert "'connector' = 'mysql-cdc'" in source


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"key_columns": []}, "no primary key"),
        ({"columns": [*COLUMNS, {"name": "size", "type": "INT"}]}, "size is gone"),
        ({"columns": [{"name": "id", "type": "STRING"}]}, "id was STRING and is BIGINT"),
        ({"columns": [*COLUMNS, {"name": "_ingested_at", "type": "INT"}]}, "adds a column"),
        ({"connection_id": "nothing"}, "does not exist"),
    ],
)
def test_wrong_input(client: TestClient, catalog: FakeCatalog, body: dict, change: dict, says: str) -> None:
    answer = client.post(URL, json={**body, **change})
    assert answer.status_code == 422
    assert says in answer.text
    assert catalog.tables == {}


def test_a_connection_must_follow_changes(client: TestClient, body: dict) -> None:
    other = connect(client, name="Other")
    answer = client.post(URL, json={**body, "connection_id": other["id"]})
    assert (answer.status_code, "does not follow changes" in answer.json()["detail"]) == (422, True)


def test_nothing_stays_when_it_cannot_be_made(
    client: TestClient, catalog: FakeCatalog, gateway: FakeGateway, body: dict
) -> None:
    gateway.refuse["EXPLAIN INSERT"] = "java.lang.RuntimeException: Something"
    assert client.post(URL, json=body).status_code == 422
    assert (catalog.tables, client.get("/api/v1/tables").json(), client.get(URL).json()) == ({}, [], [])


def test_a_column_that_is_gone_pauses_the_copy(
    client: TestClient, catalog: FakeCatalog, cluster: FakeCluster, gateway: FakeGateway, copy: dict
) -> None:
    deploy(client, copy)
    database_has(gateway, id="bigint", note="varchar(20)", size="double")
    now = until(client, lambda one: one["job"]["deployment"]["status"] == "stopped")
    assert now["job"]["deployment"]["note"] == "Paused, because the source has changed: price is gone"
    assert now["changes"] == [
        {"text": "price is gone", "breaks": True, "type": None},
        {"text": "size is new", "breaks": False, "type": "DOUBLE"},
    ]
    [alert] = client.get("/api/v1/alerts").json()
    assert alert["text"].endswith("price is gone, size is new. The copy is paused")

    accepted = client.post(f"{URL}/{copy['job']['id']}/accept")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["changes"] == []
    assert newest_sql(client, copy) == (
        "SELECT\n  `id`,\n  CAST(NULL AS INT) AS `price`,\n  `note`,\n  CURRENT_TIMESTAMP AS `_ingested_at`,\n"
        "  `size`\nFROM lake_items_source"
    )
    assert catalog.fields("lake_items")["size"] == "double"
    deploy(client, copy, version=2, start="state")
    assert cluster.running()[0].started_from.startswith("s3://state/")


def test_a_wider_type_is_kept_and_another_one_is_left_out(
    client: TestClient, catalog: FakeCatalog, gateway: FakeGateway, copy: dict
) -> None:
    database_has(gateway, id="bigint", price="bigint", note="int")
    changes = until(client, lambda one: one["changes"])["changes"]
    assert [change["type"] for change in changes] == ["BIGINT", None]
    assert client.post(f"{URL}/{copy['job']['id']}/accept").status_code == 200
    assert (catalog.fields("lake_items")["price"], catalog.fields("lake_items")["note"]) == ("long", "string")
    assert "CAST(NULL AS STRING) AS `note`" in newest_sql(client, copy)


def test_a_new_column_does_not_stop_anything(client: TestClient, gateway: FakeGateway, copy: dict) -> None:
    deploy(client, copy)
    database_has(gateway, id="bigint", price="int", note="varchar(20)", size="int")
    now = until(client, lambda one: one["changes"])
    assert now["job"]["deployment"]["status"] == "running"
    time.sleep(0.2)
    assert len(client.get("/api/v1/alerts").json()) == 1, "it is told once"


def test_a_key_that_changes_needs_a_new_copy(client: TestClient, gateway: FakeGateway, copy: dict) -> None:
    database_has(gateway, id="varchar(20)", price="int", note="varchar(20)")
    answer = client.post(f"{URL}/{copy['job']['id']}/accept")
    assert (answer.status_code, "make a new copy" in answer.json()["detail"]) == (422, True)


def test_sql_that_was_changed_by_hand_is_not_replaced(client: TestClient, gateway: FakeGateway, copy: dict) -> None:
    job = f"/api/v1/jobs/{copy['job']['id']}"
    client.post(f"{job}/versions", json={"sql": "SELECT 1", "output": "lake_items"})
    database_has(gateway, id="bigint", note="varchar(20)")
    assert client.post(f"{URL}/{copy['job']['id']}/accept").status_code == 409


def test_another_team_only_looks(client: TestClient, copy: dict) -> None:
    add_person(client, "eve@example.com", "editor", "Other")
    sign_in_as(client, "eve@example.com")
    assert len(client.get(URL).json()) == 1
    assert client.post(f"{URL}/{copy['job']['id']}/accept").status_code == 403


def test_deleting_the_job_ends_the_watching(client: TestClient, copy: dict) -> None:
    assert client.delete(f"/api/v1/jobs/{copy['job']['id']}").status_code == 204
    assert client.get(URL).json() == []
    for table in client.get("/api/v1/tables").json():
        assert client.delete(f"/api/v1/tables/{table['id']}").status_code == 204


def test_a_topic_with_other_values(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [{"id": 1, "price": 5, "note": "a"}] * 10
    topics = app.state.services.topics
    monkeypatch.setattr(topics, "newest", lambda _: [json.dumps(row).encode() for row in rows])
    made = client.post(URL, json={"name": "lake_items", "topic": "items", "columns": COLUMNS, "key_columns": ["id"]})
    assert made.status_code == 201, made.text
    deploy(client, made.json())
    rows[:] = [{"id": 1, "price": "5 EUR", "size": 3}] * 10
    now = until(client, lambda one: one["job"]["deployment"]["status"] == "stopped")
    assert [change["text"] for change in now["changes"]] == ["price was INT and is STRING", "size is new"]


@pytest.mark.parametrize(
    ("kind", "good", "bad"),
    [
        ("BIGINT", [1, "2", None], [1.5, "x", True, {}]),
        ("DECIMAL(10, 2)", [1, 1.5, "2.5"], ["1,5", False]),
        ("BOOLEAN", [True, "false"], [1]),
        ("DATE", ["2026-01-31"], ["31.01.2026", 5]),
        ("TIMESTAMP_LTZ(3)", ["2026-01-31T10:00:00Z", "2026-01-31T10:00:00.123Z"], ["2026-01-31", 1700000000]),
        ("ROW<a INT>", [{"a": 1}], [[1], "a"]),
        ("ARRAY<INT>", [[1]], [{"a": 1}]),
        ("STRING", ["a", 1, {"a": 1}], []),
    ],
)
def test_which_values_can_be_read(kind: str, good: list, bad: list) -> None:
    def changed(value: object) -> bool:
        known = {"x": kind}
        return messages.look([json.dumps({"x": value}).encode()], [{"name": "x", "type": kind}], known) != known

    assert not any(map(changed, good))
    assert all(map(changed, bad))
