"""Audit log, alerts, numbers of jobs, old saved state."""

import json
import time
from collections.abc import Callable, Iterator
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from app.jobs import health
from app.main import app

from .conftest import make_job
from .fake_cluster import FakeCluster

API = "/api/v1"


@pytest.fixture(autouse=True)
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "_LOOK_EVERY", 0.01)
    monkeypatch.setattr("app.operations.alerts._PAUSES", (0, 0.01))
    monkeypatch.setattr("app.operations.sampler._REFRESH_SECONDS", 0)


def wait_for[T](look: Callable[[], T]) -> T:
    for _ in range(250):
        if found := look():
            return found
        time.sleep(0.02)
    raise AssertionError("It did not happen")


@pytest.fixture
def webhook() -> Iterator[tuple[str, list[str]]]:
    """A chat that takes messages. After "/down" in its address, it answers 500."""
    messages: list[str] = []

    class Chat(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            messages.append(json.loads(body)["text"])
            self.send_response(500 if self.path == "/down" else 200)
            self.end_headers()

        def log_message(self, *_: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Chat)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", messages
    server.shutdown()


def run_job(client: TestClient) -> dict:
    job = make_job(client)
    client.post(f"{API}/jobs/{job['id']}/deploy", json={"version": 1, "start": "earliest"})
    return wait_until(client, job, "running")


def wait_until(client: TestClient, job: dict, status: str) -> dict:
    def look() -> dict | None:
        now = client.get(f"{API}/jobs/{job['id']}").json()
        return now if not now["busy"] and now["deployment"]["status"] == status else None

    return wait_for(look)


def test_the_audit_log_says_who_did_what(client: TestClient) -> None:
    job = run_job(client)
    client.post(f"{API}/jobs/{job['id']}/stop")
    events = client.get(f"{API}/audit").json()
    assert [(e["action"], e["thing"]) for e in events[:3]] == [
        ("stopped", "job Totals"),
        ("deployed", "job Totals"),
        ("saved", "job Totals"),
    ]
    assert events[1]["detail"] == "version 1, from the oldest message"
    assert {event["who"] for event in events} == {"admin@example.com"}
    assert [e["action"] for e in client.get(f"{API}/audit?search=table orders").json()] == ["added"]
    assert client.get(f"{API}/audit?search=%25_").json() == [], "a % is only a %"
    assert client.get(f"{API}/audit?before={events[-1]['id']}").json() == []


def test_a_failed_job_sends_an_alert(client: TestClient, cluster: FakeCluster, webhook: tuple) -> None:
    url, messages = webhook
    for name, team in (("#data", "Data Team"), ("#food", "Food")):
        made = client.post(f"{API}/alert-channels", json={"name": name, "team": team, "url": f"{url}/{name[1:]}"})
        assert made.status_code == 201, made.text
        assert url not in made.text
    assert len(messages) == 2, "each channel gets a first message"
    job = run_job(client)
    running = cluster.running()[0]
    running.state, running.error = "FAILED", "Disk is full"
    wait_until(client, job, "failed")
    wait_for(lambda: len(messages) == 3)
    assert messages[2] == f"The job Totals has failed: Disk is full\nhttp://localhost:8080/jobs/{job['id']}"
    [alert] = client.get(f"{API}/alerts").json()
    assert (alert["team"], alert["problem"]) == ("Data Team", "")
    assert [(one["name"], one["note"]) for one in client.get(f"{API}/trouble").json()] == [("Totals", "Disk is full")]


def test_a_job_that_cannot_start_again_sends_one_alert(client: TestClient, cluster: FakeCluster) -> None:
    app.state.services.watchers["jobs"]._patience = timedelta(0)
    run_job(client)
    cluster.running()[0].tasks_wait = True
    wait_for(lambda: client.get(f"{API}/alerts").json())
    time.sleep(0.3)
    assert ["cannot start again" in one["text"] for one in client.get(f"{API}/alerts").json()] == [True]


def test_a_version_that_is_taken_back_sends_an_alert(client: TestClient, cluster: FakeCluster) -> None:
    job = run_job(client)
    cluster.broken["SELECT 2"] = "Division by zero"
    client.post(f"{API}/jobs/{job['id']}/versions", json={"sql": "SELECT 2", "output": "totals"})
    client.post(f"{API}/jobs/{job['id']}/deploy", json={"version": 2})
    [alert] = wait_for(lambda: client.get(f"{API}/alerts").json())
    assert alert["text"] == "The job Totals could not be changed: Division by zero. The version before runs again"


def test_a_failed_batch_job_sends_an_alert(client: TestClient, cluster: FakeCluster) -> None:
    make_job(client)
    cluster.broken["orders"] = "No such column"
    tasks = [{"name": "one", "sql": "SELECT city FROM orders", "output": "totals"}]
    job = client.post(f"{API}/batch-jobs", json={"name": "Nightly", "tasks": tasks, "retries": 0}).json()
    client.post(f"{API}/batch-jobs/{job['id']}/runs", json={})
    [alert] = wait_for(lambda: client.get(f"{API}/alerts").json())
    assert alert["text"] == "The batch job Nightly failed in the task one: No such column"
    assert client.get(f"{API}/trouble").json()[0]["page"] == alert["page"]


def test_a_channel_that_does_not_answer_is_not_saved(client: TestClient, webhook: tuple) -> None:
    for url in (f"{webhook[0]}/down", "http://127.0.0.1:1/", "ftp://example.com", "nothing"):
        refused = client.post(f"{API}/alert-channels", json={"name": "chat", "url": url})
        assert refused.status_code == 422
    assert client.get(f"{API}/alert-channels").json() == []


def test_the_numbers_of_a_running_job(client: TestClient) -> None:
    job = run_job(client)
    [sample, *_] = wait_for(lambda: client.get(f"{API}/jobs/{job['id']}/samples").json())
    del sample["at"]
    assert sample == {"read_per_second": 50, "written_per_second": 5, "waiting": 1200, "busy_percent": 25}


def test_old_saved_state_is_deleted(client: TestClient, cluster: FakeCluster) -> None:
    job = run_job(client)
    for _ in range(6):
        client.post(f"{API}/jobs/{job['id']}/deploy", json={"version": 1})
        job = wait_until(client, job, "running")
    wait_for(lambda: len(cluster.deleted_states) == 2)
    kept = [one for one in client.get(f"{API}/jobs/{job['id']}").json()["deployments"] if one["state_at"]]
    assert len(kept) == 5
    client.post(f"{API}/jobs/{job['id']}/stop")
    wait_until(client, job, "stopped")
    assert client.delete(f"{API}/jobs/{job['id']}").status_code == 204
    wait_for(lambda: len(set(cluster.deleted_states)) == 7)
