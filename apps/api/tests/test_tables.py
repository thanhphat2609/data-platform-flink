import pytest
from fastapi.testclient import TestClient

from app.main import app

from .conftest import ORDERS
from .fake_gateway import FakeGateway

URL = "/api/v1/tables"


def test_flink_checks_a_table_before_it_is_saved(client: TestClient, gateway: FakeGateway) -> None:
    gateway.refuse["BIGINTT"] = "java.lang.RuntimeException: Unknown type BIGINTT"
    wrong = {**ORDERS, "columns": [{"name": "city", "type": "BIGINTT"}], "time_column": None}
    answer = client.post(URL, json=wrong)
    assert (answer.status_code, answer.json()["detail"]) == (422, "Unknown type BIGINTT")
    assert client.get(URL).json() == []
    assert client.post(URL, json=ORDERS).status_code == 201
    assert client.post(URL, json=ORDERS).status_code == 409
    assert gateway.sessions == 0, "every session must be closed"


def test_change_and_delete(client: TestClient) -> None:
    table = client.post(URL, json=ORDERS).json()
    changed = client.put(f"{URL}/{table['id']}", json={**ORDERS, "description": "Food orders"})
    assert changed.json()["description"] == "Food orders"
    assert client.put(f"{URL}/{table['id']}", json={**ORDERS, "name": "other"}).status_code == 422
    assert client.delete(f"{URL}/{table['id']}").status_code == 204
    assert client.get(URL).json() == []


@pytest.mark.parametrize(
    "change",
    [
        {"name": "Orders"},
        {"name": "a`b"},
        {"topic": "a' = 'b"},
        {"columns": []},
        {"columns": [{"name": "a", "type": "INT"}, {"name": "a", "type": "INT"}]},
        {"columns": [{"name": "a", "type": "INT) WITH ('x' = 'y'"}]},
        {"time_column": "city"},
        {"time_column": "nothing"},
    ],
)
def test_wrong_input(client: TestClient, change: dict) -> None:
    assert client.post(URL, json={**ORDERS, **change}).status_code == 422


def test_preview_guesses_the_columns(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    client.post(URL, json=ORDERS)
    topics = app.state.services.topics
    monkeypatch.setattr(topics, "names", lambda: ["orders", "payments"])
    monkeypatch.setattr(topics, "newest", lambda _: [b'{"id": 1, "bad name": 2}'])
    assert client.get("/api/v1/topics").json() == [
        {"name": "orders", "tables": ["orders"]},
        {"name": "payments", "tables": []},
    ]
    preview = client.get("/api/v1/topics/payments/preview").json()
    assert preview["columns"] == [{"name": "id", "type": "BIGINT"}]
    assert client.get("/api/v1/topics/nothing/preview").status_code == 404


def test_say_so_when_kafka_is_down(client: TestClient) -> None:
    answer = client.get("/api/v1/topics")
    assert (answer.status_code, answer.json()["detail"]) == (503, "Kafka does not answer")
