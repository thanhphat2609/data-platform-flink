import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.queries import runner

from .conftest import ORDERS
from .fake_gateway import FakeGateway

URL = "/api/v1/queries"
SQL = "SELECT city, COUNT(*) AS total FROM orders GROUP BY city"


def until_over(client: TestClient, query: dict) -> dict:
    for _ in range(100):
        now = client.get(f"{URL}/{query['id']}").json()
        if now["ended_at"]:
            return now
        time.sleep(0.05)
    raise AssertionError(f"Still {now['status']}")


def until_rows(client: TestClient, query: dict) -> dict:
    for _ in range(100):
        now = client.get(f"{URL}/{query['id']}").json()
        if now["rows"]:
            return now
        time.sleep(0.05)
    raise AssertionError("No rows")


def test_a_query_gives_its_rows(client: TestClient, gateway: FakeGateway) -> None:
    client.post("/api/v1/tables", json=ORDERS)
    gateway.pages = [[("INSERT", ["hanoi", 1])], [("UPDATE_BEFORE", ["hanoi", 1]), ("UPDATE_AFTER", ["hanoi", 2])]]
    query = until_over(client, client.post(URL, json={"sql": SQL}).json())
    assert (query["status"], query["rows"], query["changes"]) == ("finished", [["hanoi", 2]], 3)
    assert [column["name"] for column in query["columns"]] == ["city", "total"]
    assert "CREATE TEMPORARY TABLE `orders`" in gateway.statements[-2], "the table must be there before the query"
    assert client.get(f"{URL}/{query['id']}?version={query['version']}").status_code == 204
    assert client.get(URL).json()[0]["row_count"] == 1
    assert gateway.sessions == 0


def test_stop(client: TestClient, gateway: FakeGateway) -> None:
    gateway.pages, gateway.endless = [[("INSERT", ["hanoi", 1])]], True
    query = until_rows(client, client.post(URL, json={"sql": SQL}).json())
    assert query["status"] == "running"
    stopped = client.post(f"{URL}/{query['id']}/stop").json()
    assert (stopped["status"], stopped["note"], stopped["rows"]) == ("stopped", "Stopped by you", [["hanoi", 1]])
    assert gateway.closed == 1, "the query must be stopped on the cluster too"
    assert gateway.sessions == 0


def test_the_limits(client: TestClient, gateway: FakeGateway) -> None:
    settings = app.state.services.settings
    settings.query_max_rows, settings.queries_per_user = 2, 1
    gateway.pages = [[("INSERT", ["a", number]) for number in range(5)]]
    query = until_over(client, client.post(URL, json={"sql": SQL}).json())
    assert (query["status"], len(query["rows"]), query["note"]) == ("finished", 2, "Row limit reached (2 rows)")
    assert gateway.closed == len(gateway.statements), "the query must be stopped on the cluster too"

    settings.query_max_seconds, gateway.pages, gateway.endless = 1, [], True
    running = client.post(URL, json={"sql": SQL}).json()
    assert client.post(URL, json={"sql": SQL}).status_code == 409
    assert until_over(client, running)["note"].startswith("Time limit reached")


def test_a_query_stops_when_its_page_is_closed(
    client: TestClient, gateway: FakeGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner, "UNWATCHED_AFTER", 0.3)
    gateway.endless = True
    client.post(URL, json={"sql": SQL})
    time.sleep(1)  # nobody asks for the rows
    [record] = client.get(URL).json()
    assert (record["status"], record["note"]) == ("stopped", "Stopped: its page was closed")
    assert gateway.sessions == 0


def test_a_failed_query_says_why(client: TestClient, gateway: FakeGateway) -> None:
    gateway.refuse["SELECT"] = "org.apache.flink.table.api.ValidationException: Object 'nothing' not found"
    query = until_over(client, client.post(URL, json={"sql": SQL}).json())
    assert (query["status"], query["error"]["message"]) == ("failed", "Object 'nothing' not found")
    assert client.get(URL).json()[0]["note"] == "Object 'nothing' not found"


@pytest.mark.parametrize("sql", ["", "DROP TABLE orders", "SELECT 1; SELECT 2"])
def test_only_one_select(client: TestClient, gateway: FakeGateway, sql: str) -> None:
    assert client.post(URL, json={"sql": sql}).status_code == 422
    assert client.post(f"{URL}/check", json={"sql": sql}).json()["problem"]["message"]
    assert gateway.statements == []


def test_check_names_the_place(client: TestClient, gateway: FakeGateway) -> None:
    assert client.post(f"{URL}/check", json={"sql": SQL}).json() == {"problem": None}
    gateway.refuse["EXPLAIN"] = (
        "org.apache.calcite.runtime.CalciteContextException: From line 2, column 8 to line 2, column 11: "
        "Column 'citi' not found in any table"
    )
    problem = client.post(f"{URL}/check", json={"sql": "SELECT citi FROM orders"}).json()["problem"]
    assert problem == {"message": "Column 'citi' not found in any table", "line": 1, "column": 8}
