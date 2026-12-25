"""Connections to databases, and their tables."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.connections.secrets import Secrets
from app.main import app

from .conftest import COLUMNS, CONNECTION, connect
from .fake_gateway import FakeGateway

URL = "/api/v1/connections"


def test_the_password_never_goes_out_and_is_locked_in_the_database(client: TestClient) -> None:
    made = connect(client)
    assert "password" not in made
    assert "s3cret" not in client.get(URL).text
    with app.state.services.engine.begin() as db:
        stored = db.execute(text("SELECT password FROM connections")).scalar_one()
    assert "s3cret" not in stored
    assert app.state.services.secrets.unlock(stored) == "s3cret"


def test_a_connection_that_does_not_work_is_not_saved(client: TestClient, gateway: FakeGateway) -> None:
    gateway.refuse["SELECT"] = "java.sql.SQLException: Access denied for user 'reader'"
    answer = client.post(URL, json={**CONNECTION, "password": "wrong"})
    assert (answer.status_code, answer.json()["detail"]) == (422, "Access denied for user 'reader'")
    assert client.get(URL).json() == []


@pytest.mark.parametrize(
    "change",
    [{"host": "db/x?allowLoadLocalInfile=true"}, {"host": "db;a=b"}, {"database": "shop?a=b"}, {"database": "a;b=c"}],
)
def test_nobody_can_add_options_to_the_address(client: TestClient, change: dict) -> None:
    assert client.post(URL, json={**CONNECTION, "password": "x", **change}).status_code == 422


def test_change(client: TestClient) -> None:
    made = connect(client)
    renamed = client.put(f"{URL}/{made['id']}", json={**CONNECTION, "name": "New name"})
    assert renamed.json()["name"] == "New name"
    moved = client.put(f"{URL}/{made['id']}", json={**CONNECTION, "host": "somewhere.else"})
    assert moved.status_code == 422, "the saved password must not be sent to another server"
    moved = client.put(f"{URL}/{made['id']}", json={**CONNECTION, "host": "somewhere.else", "password": "new"})
    assert moved.json()["host"] == "somewhere.else"


def test_another_key_makes_passwords_unreadable(client: TestClient) -> None:
    made = connect(client)
    app.state.services.secrets = Secrets("another key")
    answer = client.get(f"{URL}/{made['id']}/tables")
    assert (answer.status_code, "DPF_SECRET_KEY" in answer.json()["detail"]) == (422, True)


def test_the_columns_of_a_mysql_table(client: TestClient, gateway: FakeGateway) -> None:
    made = connect(client)
    gateway.answers["SELECT * FROM `COLUMNS`"] = [
        ["shop", "customers", "shape", 3, "geometry", ""],
        ["shop", "customers", "name", 2, "varchar(100)", ""],
        ["shop", "customers", "id", 1, "bigint", "PRI"],
    ]
    assert client.get(f"{URL}/{made['id']}/tables/customers").json() == {
        "columns": [{"name": "id", "type": "BIGINT"}, {"name": "name", "type": "STRING"}],
        "key_columns": ["id"],
        "skipped": ["shape"],
    }


def test_the_columns_of_a_sqlserver_table(client: TestClient, gateway: FakeGateway) -> None:
    made = connect(client, kind="sqlserver")
    gateway.answers["SELECT * FROM `COLUMNS`"] = [
        ["dbo", "customers", "id", 1, "int", 10, 0, None],
        ["dbo", "customers", "price", 2, "decimal", 10, 2, None],
    ]
    gateway.answers["SELECT `COLUMN_NAME`"] = [["id"]]
    found = client.get(f"{URL}/{made['id']}/tables/dbo.customers").json()
    assert found["columns"] == [{"name": "id", "type": "INT"}, {"name": "price", "type": "DECIMAL(10, 2)"}]
    assert found["key_columns"] == ["id"]
    assert any("`TABLE_SCHEMA` = 'dbo' AND `TABLE_NAME` = 'customers'" in sql for sql in gateway.statements)


def test_a_connection_with_tables_stays(client: TestClient) -> None:
    made = connect(client)
    table = {"name": "customers", "connection_id": made["id"], "database_table": "customers", "columns": COLUMNS}
    assert client.post("/api/v1/tables", json=table).status_code == 201
    answer = client.delete(f"{URL}/{made['id']}")
    assert (answer.status_code, answer.json()["detail"].split(".")[0]) == (409, "Still used by: customers")
    for wrong in ({"topic": "x"}, {"database_table": None}, {"connection_id": None}, {"connection_id": "nothing"}):
        assert client.post("/api/v1/tables", json={**table, "name": "other", **wrong}).status_code == 422
    [saved] = client.get("/api/v1/tables").json()
    client.delete(f"/api/v1/tables/{saved['id']}")
    assert client.delete(f"{URL}/{made['id']}").status_code == 204
