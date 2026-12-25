"""Tables of the lake: their types, and what the catalog is told."""

from itertools import count

import pytest
from fastapi.testclient import TestClient

from app.lake.types import after_change, lake_type

from .conftest import ORDERS
from .fake_catalog import FakeCatalog
from .fake_gateway import FakeGateway

URL = "/api/v1/tables"
VISITS = {
    "name": "visits",
    "lake": True,
    "columns": [{"name": "id", "type": "BIGINT"}, {"name": "at", "type": "TIMESTAMP(3)"}],
    "key_columns": ["id"],
}


@pytest.mark.parametrize(
    ("written", "stored"),
    [
        ("SMALLINT", "INT"),
        ("VARCHAR(20) NOT NULL", "STRING"),
        ("DECIMAL", "DECIMAL(10, 0)"),
        ("decimal(18,2)", "DECIMAL(18, 2)"),
        ("TIMESTAMP(3)", "TIMESTAMP(6)"),
        ("TIMESTAMP(3) WITH LOCAL TIME ZONE", "TIMESTAMP_LTZ(6)"),
        ("ARRAY<ROW<`a b` INT, c MAP<STRING, TIME>>>", "ARRAY<ROW<`a b` INT, `c` MAP<STRING, TIME(0)>>>"),
    ],
)
def test_types(written: str, stored: str) -> None:
    assert str(lake_type(written)) == stored
    assert str(lake_type(stored)) == stored


@pytest.mark.parametrize("written", ["", "MULTISET<INT>", "ARRAY<INT", "INT INT", "ROW<a>", "DECIMAL(a)", "INT; DROP"])
def test_types_that_the_lake_does_not_have(written: str) -> None:
    with pytest.raises(ValueError, match="cannot store"):
        lake_type(written)


def test_every_field_inside_a_type_has_a_number() -> None:
    assert lake_type("MAP<STRING, ROW<a INT, b ARRAY<DATE>>>").iceberg(count(7)) == {
        "type": "map",
        "key-id": 7,
        "key": "string",
        "value-id": 8,
        "value": {
            "type": "struct",
            "fields": [
                {"id": 9, "name": "a", "type": "int", "required": False},
                {
                    "id": 10,
                    "name": "b",
                    "type": {"type": "list", "element-id": 11, "element": "date", "element-required": False},
                    "required": False,
                },
            ],
        },
        "value-required": False,
    }


@pytest.mark.parametrize(
    ("stored", "source", "after"),
    [
        ("INT", "SMALLINT", "INT"),
        ("INT", "BIGINT", "BIGINT"),
        ("BIGINT", "INT", "BIGINT"),
        ("DECIMAL(10, 2)", "DECIMAL(12, 2)", "DECIMAL(12, 2)"),
        ("DECIMAL(12, 2)", "DECIMAL(10, 2)", "DECIMAL(12, 2)"),
        ("DECIMAL(10, 2)", "DECIMAL(10, 3)", None),
        ("INT", "STRING", None),
        ("STRING", "INT", None),
    ],
)
def test_a_source_with_another_type(stored: str, source: str, after: str | None) -> None:
    assert after_change(stored, source) == after


def test_make_and_drop_a_table(client: TestClient, catalog: FakeCatalog) -> None:
    made = client.post(URL, json=VISITS)
    assert made.status_code == 201, made.text
    assert made.json()["columns"][1] == {"name": "at", "type": "TIMESTAMP(6)"}
    assert catalog.fields("visits") == {"id": "long", "at": "timestamp"}
    assert catalog.tables["visits"]["schemas"][0]["identifier-field-ids"] == [1]
    assert catalog.tables["visits"]["properties"]["write.upsert.enabled"] == "true"
    assert client.delete(f"{URL}/{made.json()['id']}").status_code == 204
    assert catalog.tables == {}


def test_only_the_description_can_be_changed(client: TestClient) -> None:
    made = client.post(URL, json=VISITS).json()
    assert client.put(f"{URL}/{made['id']}", json={**made, "description": "Of the shop"}).status_code == 200
    assert client.put(f"{URL}/{made['id']}", json={**made, "columns": made["columns"][:1]}).status_code == 422
    kafka = client.post(URL, json=ORDERS).json()
    assert client.put(f"{URL}/{kafka['id']}", json={**kafka, "topic": None, "lake": True}).status_code == 422


@pytest.mark.parametrize("change", [{"topic": "visits"}, {"lake": False}, {"time_column": "at"}])
def test_wrong_input(client: TestClient, change: dict) -> None:
    assert client.post(URL, json={**VISITS, **change}).status_code == 422


def test_a_key_must_be_exact(client: TestClient, catalog: FakeCatalog) -> None:
    answer = client.post(URL, json={**VISITS, "columns": [{"name": "id", "type": "DOUBLE"}]})
    assert (answer.status_code, "not exact" in answer.json()["detail"]) == (422, True)
    assert catalog.tables == {}


def test_a_table_that_flink_cannot_read_is_dropped_again(
    client: TestClient, catalog: FakeCatalog, gateway: FakeGateway
) -> None:
    gateway.refuse["EXPLAIN"] = "java.lang.RuntimeException: No such bucket"
    assert client.post(URL, json=VISITS).status_code == 422
    assert catalog.tables == {}


def test_a_table_that_somebody_else_made_stays(client: TestClient, catalog: FakeCatalog) -> None:
    catalog.tables["visits"] = {}
    answer = client.post(URL, json=VISITS)
    assert (answer.status_code, "already has" in answer.json()["detail"]) == (422, True)
    assert "visits" in catalog.tables


def test_a_wrong_secret_says_so(client: TestClient, catalog: FakeCatalog) -> None:
    client.post(URL, json=VISITS)
    catalog.token = "a new one"
    answer = client.post(URL, json={**VISITS, "name": "more"})
    assert (answer.status_code, answer.json()["detail"]) == (422, "The catalog of the lake says: Not signed in")
