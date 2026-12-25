"""A batch task that replaces all rows of a table, and nothing else that fills this table."""

from fastapi.testclient import TestClient

from .conftest import ORDERS, TOTALS
from .fake_gateway import FakeGateway
from .test_batch import URL, make, start, until

COPY = {"name": "copy", "sql": "SELECT city, 1 FROM orders", "output": "lake_totals", "replace": True}
LAKE = {"name": "lake_totals", "lake": True, "columns": TOTALS["columns"], "key_columns": TOTALS["key_columns"]}


def save(client: TestClient, name: str, *tasks: dict) -> tuple[int, str]:
    answer = client.post(URL, json={"name": name, "tasks": tasks})
    return answer.status_code, answer.text


def with_table(client: TestClient) -> None:
    for table in (ORDERS, TOTALS, LAKE):
        assert client.post("/api/v1/tables", json=table).status_code == 201


def test_all_rows_are_replaced(client: TestClient, gateway: FakeGateway) -> None:
    with_table(client)
    until(client, start(client, make(client, tasks=[COPY])), "succeeded")
    [insert] = [sql for sql in gateway.statements if sql.startswith("INSERT")]
    assert insert.startswith("INSERT OVERWRITE `lake_totals` /*+ OPTIONS('upsert-enabled'='false') */\nSELECT")


def test_only_a_table_of_the_lake(client: TestClient) -> None:
    with_table(client)
    code, text = save(client, "Wrong", {**COPY, "output": "totals"})
    assert (code, "Only a table of the lake" in text) == (422, True)


def test_nothing_else_fills_a_table_that_is_replaced(client: TestClient) -> None:
    with_table(client)
    job = make(client, tasks=[COPY])
    same = {"name": "Nightly", "tasks": [{**COPY, "parallelism": 2}]}
    assert client.put(f"{URL}/{job['id']}", json=same).status_code == 200, "a job is not in its own way"
    code, text = save(client, "Other", {**COPY, "replace": False})
    assert (code, "The job Nightly replaces the whole table" in text) == (409, True)
    stream = {"name": "Live", "sql": "SELECT city, 1 FROM orders", "output": "lake_totals"}
    assert client.post("/api/v1/jobs", json=stream).status_code == 409


def test_a_table_that_a_streaming_job_fills_is_not_replaced(client: TestClient) -> None:
    with_table(client)
    stream = {"name": "Live", "sql": "SELECT city, 1 FROM orders", "output": "lake_totals"}
    assert client.post("/api/v1/jobs", json=stream).status_code == 201
    code, text = save(client, "Nightly", COPY)
    assert (code, "the job Live writes to it, too" in text) == (409, True)


def test_two_tasks_of_a_job(client: TestClient) -> None:
    with_table(client)
    code, text = save(client, "Nightly", COPY, {**COPY, "name": "more", "replace": False})
    assert (code, "no other task can write to it" in text) == (422, True)
