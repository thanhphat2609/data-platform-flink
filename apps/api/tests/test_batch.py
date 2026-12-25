"""Batch jobs: tasks in order, retries, schedules, and the jobs that follow."""

import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.batch import runner
from app.db.base import utcnow
from app.db.models import BatchJob, TaskRun
from app.main import app

from .conftest import ORDERS, TOTALS
from .fake_cluster import FakeCluster
from .fake_gateway import FakeGateway

URL = "/api/v1/batch-jobs"
FIRST = {"name": "first", "sql": "SELECT 'first' FROM orders", "output": "totals"}
SECOND = {"name": "second", "sql": "SELECT 'second' FROM orders", "output": "totals", "depends_on": ["first"]}


def make(client: TestClient, name: str = "Nightly", **fields: object) -> dict:
    for table in (ORDERS, TOTALS):
        client.post("/api/v1/tables", json=table)
    body = {"name": name, "retries": 0, "retry_minutes": 0, "tasks": [FIRST, SECOND], **fields}
    answer = client.post(URL, json=body)
    assert answer.status_code == 201, answer.text
    return answer.json()


def start(client: TestClient, job: dict) -> str:
    return client.post(f"{URL}/{job['id']}/runs", json={}).json()[0]["id"]


def until(client: TestClient, run_id: str, status: str) -> dict:
    for _ in range(200):
        run = client.get(f"/api/v1/runs/{run_id}").json()
        if run["status"] == status:
            return {**run, "task_runs": {task["name"]: task for task in run["task_runs"]}}
        time.sleep(0.02)
    raise AssertionError(f"Not {status}: {run}")


def test_tasks_run_in_order_and_know_their_period(
    client: TestClient, cluster: FakeCluster, gateway: FakeGateway
) -> None:
    first = {**FIRST, "sql": "SELECT city FROM orders WHERE order_time >= {{ start }}"}
    job = make(client, tasks=[SECOND, first], cron="0 0 * * *", time_zone="Asia/Ho_Chi_Minh")
    run = until(client, start(client, job), "succeeded")
    names = [one.name.split(" [")[0] for one in cluster.jobs.values()]
    assert names == ["Nightly: first", "Nightly: second"]
    [insert] = [sql for sql in gateway.statements if sql.startswith("INSERT") and "city" in sql]
    assert "order_time >= TIMESTAMP '" in insert
    assert " 00:00:00'" in insert, "midnight in the time zone of the job"
    assert run["period_end"].endswith("T17:00:00Z")


def test_what_comes_after_a_failed_task_is_skipped_and_can_be_run_again(
    client: TestClient, cluster: FakeCluster
) -> None:
    job = make(client, retries=1)
    cluster.broken["'first'"] = "Disk is full"
    run_id = start(client, job)
    tasks = until(client, run_id, "failed")["task_runs"]
    assert (tasks["first"]["status"], tasks["first"]["attempt"], tasks["first"]["note"]) == (
        "failed",
        2,
        "Disk is full",
    )
    assert (tasks["second"]["status"], tasks["second"]["attempt"]) == ("skipped", 0)
    cluster.broken.clear()
    assert client.post(f"/api/v1/runs/{run_id}/again").status_code == 200
    assert until(client, run_id, "succeeded")["task_runs"]["second"]["attempt"] == 1


def test_only_what_failed_runs_again(client: TestClient, cluster: FakeCluster) -> None:
    cluster.broken["'second'"] = "No"
    run_id = start(client, make(client))
    until(client, run_id, "failed")
    cluster.broken.clear()
    client.post(f"/api/v1/runs/{run_id}/again")
    tasks = until(client, run_id, "succeeded")["task_runs"]
    assert (tasks["first"]["attempt"], tasks["second"]["attempt"]) == (1, 2)


def test_a_job_that_follows_gets_the_same_period(client: TestClient) -> None:
    first = make(client)
    second = make(client, "Report", after_id=first["id"], tasks=[FIRST])
    run = until(client, start(client, first), "succeeded")
    for _ in range(100):
        if found := client.get(f"{URL}/{second['id']}").json()["runs"]:
            break
        time.sleep(0.02)
    assert (found[0]["started_by"], found[0]["period_start"]) == ("the job Nightly", run["period_start"])
    circle = client.put(f"{URL}/{first['id']}", json={"name": "Nightly", "after_id": second["id"], "tasks": [FIRST]})
    assert circle.status_code == 422
    assert client.delete(f"{URL}/{first['id']}").status_code == 409


def test_a_missed_schedule_gives_one_run(client: TestClient) -> None:
    job = make(client, cron="*/5 * * * *")
    with app.state.services.sessions() as db:
        db.get_one(BatchJob, job["id"]).next_at = utcnow() - timedelta(hours=3)
        db.commit()
    time.sleep(0.5)
    now = client.get(f"{URL}/{job['id']}").json()
    assert [run["started_by"] for run in now["runs"]] == ["the schedule"]
    assert now["next_at"] > utcnow().isoformat()


def test_a_paused_job_has_no_next_time(client: TestClient) -> None:
    job = make(client, cron="0 0 * * *")
    assert client.post(f"{URL}/{job['id']}/pause", json={"paused": True}).json()["next_at"] is None
    assert client.post(f"{URL}/{job['id']}/pause", json={"paused": False}).json()["next_at"] == job["next_at"]


def test_past_days_run_one_after_another(client: TestClient, cluster: FakeCluster) -> None:
    cluster.slow = True
    job = make(client, tasks=[FIRST], cron="0 0 * * *")
    runs = client.post(f"{URL}/{job['id']}/runs", json={"first_day": "2026-01-01", "last_day": "2026-01-03"}).json()
    assert [run["period_start"][:10] for run in runs] == ["2026-01-01", "2026-01-02", "2026-01-03"]
    until(client, runs[0]["id"], "running")
    time.sleep(0.2)
    assert len(cluster.jobs) == 1, "a job has one run at a time"
    for run in runs:
        for _ in range(100):
            if cluster.running():
                break
            time.sleep(0.02)
        cluster.running()[0].state = "FINISHED"
        until(client, run["id"], "succeeded")
    many = {"first_day": "2020-01-01", "last_day": "2026-01-03"}
    assert client.post(f"{URL}/{job['id']}/runs", json=many).status_code == 422


def test_cancel(client: TestClient, cluster: FakeCluster) -> None:
    cluster.slow = True
    job = make(client)
    run_id = start(client, job)
    for _ in range(100):
        if cluster.running():
            break
        time.sleep(0.02)
    assert client.delete(f"{URL}/{job['id']}").status_code == 409
    run = client.post(f"/api/v1/runs/{run_id}/cancel").json()
    assert (run["status"], {task["status"] for task in run["task_runs"]}) == ("cancelled", {"cancelled"})
    assert cluster.running() == []
    assert client.delete(f"{URL}/{job['id']}").status_code == 204


def test_a_task_waits_for_free_slots(client: TestClient, cluster: FakeCluster) -> None:
    cluster.slots = 0
    run_id = start(client, make(client))
    until(client, run_id, "running")
    time.sleep(0.2)
    task = until(client, run_id, "running")["task_runs"]["first"]
    assert (task["status"], task["note"]) == ("waiting", "Waits: it needs 1 free slots and there are 0")
    cluster.slots = 4
    until(client, run_id, "succeeded")


def test_a_task_that_takes_too_long_or_is_lost(
    client: TestClient, cluster: FakeCluster, monkeypatch: pytest.MonkeyPatch
) -> None:
    cluster.slow = True
    monkeypatch.setattr(runner, "_GONE_AFTER", timedelta(seconds=0.2))
    job = make(client, tasks=[FIRST], retries=1)
    run_id = start(client, job)
    for _ in range(100):
        if cluster.running():
            break
        time.sleep(0.02)
    cluster.jobs.clear()  # Flink has forgotten it, so it is started again
    for _ in range(100):
        if cluster.running():
            break
        time.sleep(0.02)
    with app.state.services.sessions() as db:
        db.query(TaskRun).one().started_at = utcnow() - timedelta(hours=2)
        db.commit()
    task = until(client, run_id, "failed")["task_runs"]["first"]
    assert (task["attempt"], task["note"]) == (2, "Stopped after 60 minutes, the limit of this job")


def test_versions(client: TestClient) -> None:
    job = make(client)
    body = {"name": "Nightly", "retries": 5, "tasks": [FIRST, SECOND]}
    assert len(client.put(f"{URL}/{job['id']}", json=body).json()["versions"]) == 1, "the tasks are the same"
    changed = client.put(f"{URL}/{job['id']}", json={**body, "tasks": [FIRST]}).json()
    assert [(one["number"], len(one["tasks"])) for one in changed["versions"]] == [(2, 1), (1, 2)]


@pytest.mark.parametrize(
    "change",
    [
        {"cron": "often"},
        {"time_zone": "Mars"},
        {"tasks": []},
        {"tasks": [FIRST, FIRST]},
        {"tasks": [SECOND]},
        {"tasks": [{**FIRST, "sql": "DELETE FROM a"}]},
        {"tasks": [{**FIRST, "sql": "SELECT {{ now }}"}]},
        {"tasks": [{**FIRST, "output": "nothing"}]},
    ],
)
def test_wrong_input(client: TestClient, change: dict) -> None:
    client.post("/api/v1/tables", json=TOTALS)
    assert client.post(URL, json={"name": "Nightly", "tasks": [FIRST], **change}).status_code == 422


def test_a_topic_with_a_key_cannot_be_read(client: TestClient, gateway: FakeGateway) -> None:
    client.post("/api/v1/tables", json=TOTALS)
    gateway.refuse["EXPLAIN"] = (
        "org.apache.flink.table.api.TableException: Querying a table in batch mode is currently only possible for "
        "INSERT-only table sources. But the source for table 'default_catalog.default_database.totals' produces other"
    )
    problem = client.post(f"{URL}/check", json={"sql": "SELECT * FROM totals", "output": "totals"}).json()["problem"]
    assert problem["message"].startswith("A batch job cannot read totals")
