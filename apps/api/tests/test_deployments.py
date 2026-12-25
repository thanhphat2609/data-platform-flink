"""Deploy, replace, go back, stop: what happens with the job on the cluster and with its state."""

import time

import pytest
from fastapi.testclient import TestClient

from app.db.models import Deployment
from app.jobs import health, watcher
from app.main import app

from .conftest import make_job
from .fake_cluster import FakeCluster

URL = "/api/v1/jobs"


@pytest.fixture(autouse=True)
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "_LOOK_EVERY", 0.01)


def until(client: TestClient, job: dict, status: str) -> dict:
    """The job when the newest deployment has this status and nothing is being done with it."""
    for _ in range(200):
        now = client.get(f"{URL}/{job['id']}").json()
        if not now["busy"] and now["deployment"]["status"] == status:
            return now
        time.sleep(0.02)
    raise AssertionError(f"Not {status}: {now['deployments']}")


def deploy(client: TestClient, job: dict, version: int = 1, **start: str) -> None:
    answer = client.post(f"{URL}/{job['id']}/deploy", json={"version": version, **start})
    assert answer.status_code == 202, answer.text


@pytest.fixture
def running(client: TestClient) -> dict:
    job = make_job(client)
    client.post(f"{URL}/{job['id']}/versions", json={"sql": "SELECT 2", "output": "totals"})
    deploy(client, job, start="earliest")
    return until(client, job, "running")


def test_a_new_version_goes_on_from_the_state_of_the_old_one(
    client: TestClient, cluster: FakeCluster, running: dict
) -> None:
    deploy(client, running, version=2)
    job = until(client, running, "running")
    [now] = cluster.running()
    assert now.started_from == f"s3://state/{running['deployment']['flink_job_id']}"
    assert [(d["version"], d["status"]) for d in job["deployments"]] == [(2, "running"), (1, "stopped")]


def test_a_bad_version_is_taken_back(client: TestClient, cluster: FakeCluster, running: dict) -> None:
    cluster.broken["SELECT 2"] = "Division by zero"
    deploy(client, running, version=2)
    job = until(client, running, "running")
    assert [(d["version"], d["status"]) for d in job["deployments"]] == [(1, "running"), (2, "failed"), (1, "stopped")]
    assert job["deployments"][1]["note"].startswith("Division by zero")
    [now] = cluster.running()
    assert now.started_from == f"s3://state/{running['deployment']['flink_job_id']}", "no state may be lost"


def test_a_first_version_that_fails_does_not_stay_on_the_cluster(client: TestClient, cluster: FakeCluster) -> None:
    job = make_job(client)
    cluster.broken["INSERT"] = "Topic is not there"
    deploy(client, job, start="earliest")
    assert until(client, job, "failed")["deployment"]["note"] == "Topic is not there"
    assert [one.state for one in cluster.jobs.values()] == ["CANCELED"]


def test_an_old_version_runs_on_when_its_state_cannot_be_saved(
    client: TestClient, cluster: FakeCluster, running: dict
) -> None:
    cluster.refuse_savepoint = "Storage is full"
    deploy(client, running, version=2)
    job = until(client, running, "failed")
    assert "still runs" in job["deployment"]["note"]
    assert len(cluster.running()) == 1


def test_stop_and_go_on(client: TestClient, cluster: FakeCluster, running: dict) -> None:
    assert client.delete(f"{URL}/{running['id']}").status_code == 409, "a running job cannot be deleted"
    client.post(f"{URL}/{running['id']}/stop")
    assert until(client, running, "stopped")["deployment"]["note"] == "Stopped by admin@example.com"
    assert client.post(f"{URL}/{running['id']}/stop").status_code == 409
    deploy(client, running)
    until(client, running, "running")
    assert cluster.running()[0].started_from == f"s3://state/{running['deployment']['flink_job_id']}"


def test_state_can_be_left_behind(client: TestClient, cluster: FakeCluster, running: dict) -> None:
    deploy(client, running, start="latest")
    job = until(client, running, "running")
    assert cluster.running()[0].started_from is None
    assert job["deployment"]["started_from"] == "new messages only"


def test_without_saved_state_somebody_must_choose(client: TestClient) -> None:
    job = make_job(client)
    answer = client.post(f"{URL}/{job['id']}/deploy", json={"version": 1})
    assert (answer.status_code, "no saved state" in answer.json()["detail"]) == (422, True)
    assert client.post(f"{URL}/{job['id']}/deploy", json={"version": 9, "start": "latest"}).status_code == 404


def test_too_few_slots(client: TestClient, cluster: FakeCluster) -> None:
    cluster.slots = 0
    job = make_job(client)
    deploy(client, job, start="earliest")
    assert "It needs 1 free slots and there are 0" in until(client, job, "failed")["deployment"]["note"]
    assert cluster.jobs == {}


def test_a_job_that_crashes_shows_why_and_can_be_replaced(
    client: TestClient, cluster: FakeCluster, running: dict
) -> None:
    [now] = cluster.running()
    now.state, now.error = "RESTARTING", "Cannot read a message"
    assert until(client, running, "restarting")["deployment"]["note"] == "Cannot read a message"
    deploy(client, running, version=2)
    until(client, running, "running")
    assert now.state == "CANCELED"
    assert cluster.running()[0].started_from == now.checkpoint, "it goes on from the last checkpoint"


def test_what_happens_outside_of_the_platform_is_seen(
    client: TestClient, cluster: FakeCluster, running: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(watcher, "_GONE_AFTER", 3)
    [now] = cluster.running()
    now.state = "FAILED"
    now.error = "Out of memory"
    assert until(client, running, "failed")["deployment"]["note"] == "Out of memory"
    deploy(client, running)
    until(client, running, "running")
    cluster.jobs.clear()
    assert "does not know" in until(client, running, "failed")["deployment"]["note"]


def test_a_job_is_found_again_after_a_restart_of_the_server(
    client: TestClient, cluster: FakeCluster, running: dict
) -> None:
    with app.state.services.sessions() as db:
        deployment = db.get_one(Deployment, running["deployment"]["id"])
        deployment.status, deployment.flink_job_id = "starting", None
        db.commit()
    now = until(client, running, "running")
    assert now["deployment"]["flink_job_id"] == running["deployment"]["flink_job_id"]


def test_the_log_has_only_the_lines_of_this_job(client: TestClient, cluster: FakeCluster, running: dict) -> None:
    mine = running["deployment"]["flink_job_id"]
    cluster.log = (
        f"2026-01-01 10:00:02,000 WARN  [{mine}] Reader - Second\njava.lang.RuntimeException: x\n\tat a.B\n"
        f"2026-01-01 10:00:01,000 INFO  [{mine}] Reader - First\n"
        "2026-01-01 10:00:03,000 INFO  [another] Reader - Not mine\nits trace\n"
    )
    assert client.get(f"{URL}/{running['id']}/log").json()["lines"] == [
        "2026-01-01 10:00:01,000 INFO  Reader - First",
        "2026-01-01 10:00:02,000 WARN  Reader - Second\njava.lang.RuntimeException: x\n\tat a.B",
    ]
