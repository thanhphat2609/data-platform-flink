"""A version of an editor runs only after an admin has approved it."""

import pytest
from fastapi.testclient import TestClient

from .conftest import ADMIN, add_person, make_job, sign_in_as

API = "/api/v1"
EDITOR = "sales@example.com"
TASK = {"name": "one", "sql": "SELECT city FROM orders", "output": "totals"}


@pytest.fixture
def editor(client: TestClient) -> TestClient:
    add_person(client, EDITOR, "editor", "Sales")
    sign_in_as(client, EDITOR)
    return client


def decide(client: TestClient, path: str, approve: bool, note: str = "") -> int:
    sign_in_as(client, ADMIN["email"])
    status = client.post(f"{API}/reviews/{path}", json={"approve": approve, "note": note}).status_code
    sign_in_as(client, EDITOR)
    return status


def test_a_job_waits_for_its_review(editor: TestClient) -> None:
    job = make_job(editor)
    deploy = f"{API}/jobs/{job['id']}/deploy"
    refused = editor.post(deploy, json={"version": 1, "start": "earliest"})
    assert (refused.status_code, refused.json()["detail"]) == (409, "Version 1 waits for a review by an admin")

    assert decide(editor, f"job/{job['id']}/1", approve=False) == 422, "say why"
    assert decide(editor, f"job/{job['id']}/1", approve=False, note="Add a filter") == 204
    assert "Add a filter" in editor.post(deploy, json={"version": 1, "start": "earliest"}).json()["detail"]
    assert decide(editor, f"job/{job['id']}/1", approve=True) == 409, "a decision stays"

    editor.post(f"{API}/jobs/{job['id']}/versions", json={"sql": "SELECT 2", "output": "totals"})
    assert decide(editor, f"job/{job['id']}/2", approve=True) == 204
    assert editor.post(deploy, json={"version": 2, "start": "earliest"}).status_code == 202


def test_a_batch_job_runs_the_newest_approved_version(editor: TestClient) -> None:
    make_job(editor)
    job = editor.post(f"{API}/batch-jobs", json={"name": "Nightly", "tasks": [TASK]}).json()
    url = f"{API}/batch-jobs/{job['id']}"
    assert editor.post(f"{url}/runs", json={}).status_code == 409
    assert decide(editor, f"batch/{job['id']}/1", approve=True) == 204
    change = {"name": "Nightly", "tasks": [{**TASK, "sql": "SELECT 'new' FROM orders"}]}
    editor.put(url, json=change)
    [run] = editor.post(f"{url}/runs", json={}).json()
    assert run["version"] == 1, "version 2 waits"


def test_the_list_shows_what_is_different(editor: TestClient) -> None:
    job = make_job(editor)
    decide(editor, f"job/{job['id']}/1", approve=True)
    editor.post(f"{API}/jobs/{job['id']}/versions", json={"sql": "SELECT 2", "output": "totals", "note": "Two"})
    tasks = [TASK, {**TASK, "name": "two", "depends_on": ["one"]}]
    editor.post(f"{API}/batch-jobs", json={"name": "Nightly", "tasks": tasks})
    sign_in_as(editor, ADMIN["email"])
    streaming, batch = editor.get(f"{API}/reviews").json()
    assert (streaming["job_name"], streaming["number"], streaming["note"]) == ("Totals", 2, "Two")
    assert streaming["before"].endswith("SELECT city FROM orders")
    assert streaming["after"] == "-- writes to totals, parallelism 1\nSELECT 2"
    assert batch["before"] == ""
    assert "-- two: writes to totals, parallelism 1, after one" in batch["after"]


def test_what_an_admin_saves_is_approved(client: TestClient) -> None:
    job = make_job(client)
    assert (job["versions"][0]["review"], job["versions"][0]["reviewed_by"]) == ("approved", ADMIN["email"])
    assert client.get(f"{API}/reviews").json() == []
