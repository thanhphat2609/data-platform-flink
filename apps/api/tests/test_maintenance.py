"""Looking after the lake: when work is needed, and what becomes of it."""

import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.db.lake import MaintenanceRun
from app.flink.errors import from_trace
from app.maintenance.numbers import Numbers, numbers_of
from app.maintenance.outcome import outcome
from app.maintenance.plan import CLEAN, EXPIRE, FAILED, MERGE, SMALL, SUCCEEDED, needed

from .conftest import add_person, sign_in_as
from .fake_catalog import FakeCatalog
from .fake_cluster import FakeCluster
from .fake_runner import FakeRunner

URL = "/api/v1/lake"
NOW = datetime(2026, 1, 10, tzinfo=UTC)
KEEP = timedelta(hours=48)
SMALL_FILES = Numbers(files=60, rows=1000, new_files=50, new_bytes=50 * 1000)
WENT_WELL = "2026-01-10 08:00:00,000 INFO  [{}] Aggregator - TaskResult{{startEpoch=1, success=true, exceptions=[]}}"


def ended(action: str, hours_ago: float, status: str = SUCCEEDED) -> dict[str, MaintenanceRun]:
    return {action: MaintenanceRun(action=action, status=status, ended_at=NOW - timedelta(hours=hours_ago))}


def old(hours: float) -> Numbers:
    return Numbers(files=1, versions=2, oldest_ms=int((NOW - timedelta(hours=hours)).timestamp() * 1000))


@pytest.mark.parametrize(
    ("numbers", "last", "action"),
    [
        (Numbers(), {}, None),
        (SMALL_FILES, {}, MERGE),
        (Numbers(files=60, new_files=49, new_bytes=49), {}, None),
        (Numbers(files=60, new_files=50, new_bytes=50 * SMALL), {}, None),
        (Numbers(rows=1000, deletes=99, new_delete_files=50), {}, None),
        (Numbers(rows=1000, deletes=100, new_delete_files=50), {}, MERGE),
        (SMALL_FILES, ended(MERGE, 1), MERGE),
        (SMALL_FILES, ended(MERGE, 5, FAILED), None),
        (SMALL_FILES, ended(MERGE, 6, FAILED), MERGE),
        (old(hours=47), {}, None),
        (old(hours=49), {}, EXPIRE),
        (old(hours=49), ended(EXPIRE, 23), CLEAN),
        (old(hours=49), ended(EXPIRE, 24), EXPIRE),
        (old(hours=1), ended(EXPIRE, 23) | ended(CLEAN, 23), None),
        (old(hours=1), ended(EXPIRE, 1, FAILED), None),
    ],
)
def test_work_is_needed_only_when_it_pays_off(numbers: Numbers, last: dict, action: str | None) -> None:
    assert needed(numbers, last, NOW, new_files=50, keep=KEEP) == action


def test_the_numbers_come_from_the_newest_version_and_those_since_the_last_merge() -> None:
    catalog = FakeCatalog(tables={"t": {}})
    assert numbers_of(catalog.tables["t"]) == Numbers()
    catalog.write("t", files=3, size=30)
    catalog.write("t", files=2, size=20, deletes=4)
    catalog.merge("t")
    catalog.write("t", files=1, size=7, deletes=1)
    numbers = numbers_of(catalog.tables["t"])
    assert (numbers.files, numbers.versions, numbers.deletes) == (2, 4, 1)
    assert (numbers.new_files, numbers.new_bytes, numbers.new_delete_files) == (1, 7, 1)


def test_the_log_says_how_it_went() -> None:
    line = "INFO Aggregator - TaskResult{{startEpoch=1, success={}, exceptions=[{}]}}"
    deleted = ["Deleted 3 files from table lake.data.t using bulk deletes", "Deleted 1 files from table lake.data.t"]
    good = outcome([*deleted, line.format("true", "")])
    assert (good.problem, good.deleted_files) == ("", 4)
    assert outcome([line.format("false", "java.io.IOException: no\n  at x")]).problem == "java.io.IOException: no"
    assert outcome([line.format("false", "")]).problem == "Iceberg could not do it"
    expired = "INFO ExpireSnapshotsProcessor - Successfully finished expiring snapshots for t at 1. Scheduled 9 files"
    assert outcome([expired, "Deleted only 2 of 9 files from table t", "Deleted 7 files from table t"]).problem == ""
    assert outcome([expired, "Deleted only 2 of 9 files from table t"]).problem.startswith("Not all files")
    assert outcome(["ERROR - Failed to expiring snapshots for t at 1\njava.io.IOException: no"]).problem.endswith("no")
    assert outcome([]).problem == "The log of the worker does not say how it ended"


def test_a_job_that_was_away_for_too_long_gets_a_clear_error() -> None:
    error = (
        "java.lang.IllegalArgumentException: Starting snapshot (exclusive) 1 is not a parent ancestor of end snapshot 2"
    )
    assert "Deploy it from the start of the table" in from_trace(f"Caused by: {error}\n\tat x").message


@pytest.fixture
def table(client: TestClient) -> str:
    """The id of the empty table "facts" in the lake."""
    made = client.post("/api/v1/tables", json={"name": "facts", "lake": True, "columns": [column("id", "BIGINT")]})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def column(name: str, kind: str) -> dict:
    return {"name": name, "type": kind}


def last_run(client: TestClient, status: str) -> dict:
    run = None
    for _ in range(200):
        [line] = client.get(URL).json()
        run = line["last_run"]
        if run and run["status"] == status:
            return run
        time.sleep(0.02)
    raise AssertionError(run)


def finish(cluster: FakeCluster, log: str = WENT_WELL) -> None:
    [job_id] = [job_id for job_id, job in cluster.jobs.items() if job.state == "RUNNING"]
    cluster.log = log.format(job_id)
    cluster.jobs[job_id].state = "FINISHED"


def test_small_files_are_merged_without_anybody_asking(
    client: TestClient, catalog: FakeCatalog, runner: FakeRunner, python_cluster: FakeCluster, table: str
) -> None:
    catalog.write("facts", files=60, size=6000)
    last_run(client, "running")
    asked = runner.last("maintain")
    assert (asked["table"], asked["work"], asked["without_deleted_rows"]) == ("data.facts", "merge", False)
    assert asked["catalog"]["uri"] == "http://catalog/api/catalog"
    catalog.merge("facts")
    finish(python_cluster)
    run = last_run(client, "succeeded")
    assert (run["before"]["files"], run["after"]["files"], run["asked_by"]) == (60, 1, None)
    [line] = client.get(URL).json()
    assert line["size"]["files"] == 1
    assert [one["id"] for one in client.get(f"{URL}/{table}/runs").json()] == [run["id"]]


def test_a_person_can_ask_for_it(
    client: TestClient, runner: FakeRunner, python_cluster: FakeCluster, table: str
) -> None:
    asked = client.post(f"{URL}/{table}/runs", json={"action": "merge"})
    assert (asked.status_code, asked.json()["asked_by"]) == (202, "admin@example.com")
    again = client.post(f"{URL}/{table}/runs", json={"action": "expire"})
    assert again.json()["detail"] == "There is work on facts already. Wait until it is done"
    last_run(client, "running")
    assert runner.last("maintain")["without_deleted_rows"] is True
    finish(python_cluster)
    last_run(client, "succeeded")


@pytest.mark.parametrize(
    ("end", "note"),
    [
        (lambda cluster: finish(cluster, "2026-01-10 INFO [{}] nothing"), "The log of the worker does not say"),
        (lambda cluster: fail(cluster), "disk"),
        (lambda cluster: cluster.jobs.clear(), "The job was lost"),
    ],
)
def test_work_that_fails_is_told(client: TestClient, python_cluster: FakeCluster, table: str, end, note: str) -> None:
    client.post(f"{URL}/{table}/runs", json={"action": "clean"})
    last_run(client, "running")
    end(python_cluster)
    assert note in last_run(client, "failed")["note"]
    [alert] = client.get("/api/v1/alerts").json()
    assert alert["text"].startswith("Could not look after the files of facts: ")
    assert alert["page"] == "/lake"


def fail(cluster: FakeCluster) -> None:
    [job] = cluster.running()
    job.state, job.error = "FAILED", "disk"


def test_the_runner_can_refuse(client: TestClient, runner: FakeRunner, table: str) -> None:
    runner.answers["maintain"] = {"problem": {"message": "no such table"}}
    client.post(f"{URL}/{table}/runs", json={"action": "merge"})
    assert last_run(client, "failed")["note"] == "no such table"


def test_it_waits_for_a_free_slot(client: TestClient, python_cluster: FakeCluster, table: str) -> None:
    python_cluster.slots = 0
    client.post(f"{URL}/{table}/runs", json={"action": "merge"})
    time.sleep(0.3)
    last_run(client, "queued")
    python_cluster.slots = 1
    last_run(client, "running")


def test_only_its_team_may_ask(client: TestClient, table: str) -> None:
    add_person(client, "sam@example.com", "editor", "Sales")
    sign_in_as(client, "sam@example.com")
    assert client.post(f"{URL}/{table}/runs", json={"action": "merge"}).status_code == 403
    assert client.get(f"{URL}/{table}/runs").json() == []
    assert client.get(f"{URL}/nothing/runs").status_code == 404
