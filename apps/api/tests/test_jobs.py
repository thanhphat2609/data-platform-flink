"""Making jobs and versions."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

from .conftest import ORDERS, TOTALS, make_job
from .fake_gateway import FakeGateway

URL = "/api/v1/jobs"


def test_a_job_and_its_versions(client: TestClient) -> None:
    job = make_job(client)
    assert (job["newest_version"]["number"], job["deployment"]) == (1, None)
    changed = client.post(f"{URL}/{job['id']}/versions", json={"sql": "SELECT 2", "output": "totals", "note": "Two"})
    assert [version["number"] for version in changed.json()["versions"]] == [2, 1]
    assert changed.json()["versions"][1]["sql"] == job["newest_version"]["sql"], "an old version never changes"
    [line] = client.get(URL).json()
    assert line["newest_version"]["note"] == "Two"
    assert client.delete(f"{URL}/{job['id']}").status_code == 204
    assert client.get(URL).json() == []


def test_a_version_that_flink_refuses_is_not_saved(client: TestClient, gateway: FakeGateway) -> None:
    job = make_job(client)
    gateway.refuse["EXPLAIN INSERT"] = "org.apache.flink.table.api.ValidationException: Column types do not match"
    answer = client.post(f"{URL}/{job['id']}/versions", json={"sql": "SELECT 'x'", "output": "totals"})
    assert (answer.status_code, answer.json()["detail"]) == (422, "Column types do not match")
    assert len(client.get(f"{URL}/{job['id']}").json()["versions"]) == 1


@pytest.mark.parametrize("change", [{"sql": "DROP TABLE a"}, {"output": "nothing"}, {"parallelism": 0}, {"name": "/"}])
def test_wrong_input(client: TestClient, change: dict) -> None:
    make_job(client)
    body = {"name": "Other", "sql": "SELECT 1", "output": "totals", **change}
    assert client.post(URL, json=body).status_code == 422


def test_names_are_taken_once(client: TestClient) -> None:
    make_job(client)
    assert client.post(URL, json={"name": "Totals", "sql": "SELECT 1", "output": "totals"}).status_code == 409


def test_a_table_that_a_job_uses_stays(client: TestClient) -> None:
    make_job(client)
    for table in client.get("/api/v1/tables").json():
        answer = client.delete(f"/api/v1/tables/{table['id']}")
        assert (answer.status_code, answer.json()["detail"].split(".")[0]) == (409, "Still used by: Totals")


def test_plan_gives_the_columns_and_says_whether_rows_change(client: TestClient, gateway: FakeGateway) -> None:
    gateway.answers = {
        "EXPLAIN": [
            ["== Optimized Physical Plan ==\nGroupAggregate(..., changelogMode=[I,UB,UA])\n+- (changelogMode=[I])"]
        ],
        "DESCRIBE": [["city", "STRING", True], ["at", "TIMESTAMP_LTZ(3) NOT NULL *ROWTIME*", False]],
    }
    plan = client.post(f"{URL}/plan", json={"sql": "SELECT 1"}).json()
    assert plan["updates"] is True
    assert plan["columns"] == [{"name": "city", "type": "STRING"}, {"name": "at", "type": "TIMESTAMP_LTZ(3)"}]


def test_check_names_the_place_and_explains_a_missing_key(client: TestClient, gateway: FakeGateway) -> None:
    client.post("/api/v1/tables", json=TOTALS)
    body = {"sql": "SELECT citi", "output": "totals"}
    assert client.post(f"{URL}/check", json=body).json()["problem"] is None
    gateway.refuse["EXPLAIN"] = (
        "org.apache.calcite.runtime.CalciteContextException: From line 2, column 8 to line 2, column 11: Not found"
    )
    assert client.post(f"{URL}/check", json=body).json()["problem"] == {"message": "Not found", "line": 1, "column": 8}
    gateway.refuse["EXPLAIN"] = (
        "org.apache.flink.table.api.TableException: Table sink 'x' doesn't support consuming update changes"
    )
    assert "add a key to totals" in client.post(f"{URL}/check", json=body).json()["problem"]["message"]


def test_a_table_for_results_gets_its_topic(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    created = []
    topics = app.state.services.topics
    monkeypatch.setattr(topics, "names", lambda: ["orders"])
    monkeypatch.setattr(topics, "create", lambda *arguments: created.append(arguments))
    assert client.post("/api/v1/tables", json={**TOTALS, "create_topic": True}).status_code == 201
    assert created == [("totals", 4, 1, True)]
    assert client.post("/api/v1/tables", json={**ORDERS, "create_topic": True}).status_code == 409
