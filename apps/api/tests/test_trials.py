"""A version is tested beside the one that runs."""

import json
import time
from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient

from app.jobs import health
from app.main import app
from app.trials.compare import Message, Results, compare

from .conftest import add_person, make_job, sign_in_as
from .fake_cluster import FakeCluster
from .fake_gateway import FakeGateway
from .test_deployments import URL, deploy, until


def message(**row: object) -> Message:
    return json.dumps({"city": row["city"]}).encode(), json.dumps(row).encode()


def results(*messages: Message, columns: str = "city total", key: str = "city") -> Results:
    return Results(columns.split(), key.split(), list(messages))


def test_with_a_key_only_the_last_row_counts() -> None:
    old = results(message(city="Hue", total=1), message(city="Hue", total=2), message(city="Hanoi", total=5))
    new = results(message(city="Hue", total=2), message(city="Hanoi", total=6), message(city="Can Tho", total=1))
    found = compare(old, new)
    assert (found.rows, found.same, found.changed, found.missing, found.added) == (3, 1, 1, 0, 1)
    assert found.columns == {"total": 1}
    assert {"old": {"city": "Hanoi", "total": 5}, "new": {"city": "Hanoi", "total": 6}} in found.examples


def test_a_row_that_was_deleted_is_missing() -> None:
    old = results(message(city="Hue", total=1))
    new = results(message(city="Hue", total=1), (message(city="Hue")[0], None))
    assert (compare(old, new).missing, compare(old, new).rows) == (1, 0)


def test_without_a_key_equal_rows_are_counted() -> None:
    row = message(city="Hue", total=1)
    found = compare(results(row, row, key=""), results(row, message(city="Hue", total=2), key=""))
    assert (found.same, found.missing, found.added) == (1, 1, 1)


@pytest.mark.parametrize("key", ["city", ""])
def test_the_last_digits_of_a_sum_do_not_count(key: str) -> None:
    old = results(message(city="Hue", total=104870.26999999947), key=key)
    assert compare(old, results(message(city="Hue", total=104870.2700000001), key=key)).same == 1
    assert compare(old, results(message(city="Hue", total=104870.28), key=key)).same == 0


def test_only_columns_that_both_have_are_compared() -> None:
    old = results(message(city="Hue", gone=1, _ingested_at="1"), columns="city gone _ingested_at")
    new = results(message(city="Hue", fresh=1, _ingested_at="2"), columns="city fresh _ingested_at")
    found = compare(old, new)
    assert (found.same, found.changed) == (1, 0), "every copy has another time of copying"
    assert (found.new_columns, found.gone_columns) == (["fresh"], ["gone"])


@dataclass
class FakeTopics:
    there: set[str] = field(default_factory=set)
    old: list[Message] = field(default_factory=lambda: [message(city="Hue")])
    new: list[Message] | None = field(default_factory=lambda: [message(city="Hue")])

    def ends(self, topics: set[str]) -> dict[str, dict[int, int]]:
        return {topic: {0: 7} for topic in topics}

    def create(self, topic: str, *_: object) -> None:
        self.there.add(topic)

    def delete(self, topics: list[str]) -> None:
        self.there -= set(topics)

    def everything(self, topic: str, _most: int) -> list[Message] | None:
        return self.old if topic.endswith("old") else self.new


@pytest.fixture
def topics(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> FakeTopics:
    monkeypatch.setattr(health, "_LOOK_EVERY", 0.01)
    fake = app.state.services.tester._topics = FakeTopics()
    return fake


@pytest.fixture
def running(client: TestClient, topics: FakeTopics) -> dict:
    """Version 1 runs, and there is a version 2."""
    job = make_job(client)
    client.post(
        f"{URL}/{job['id']}/versions", json={"sql": "SELECT UPPER(city) AS city FROM orders", "output": "totals"}
    )
    deploy(client, job, start="earliest")
    return until(client, job, "running")


def try_out(client: TestClient, job: dict, version: int = 2, stop: bool = False) -> dict:
    """The test when it is over."""
    started = client.post(f"{URL}/{job['id']}/trials", json={"version": version})
    assert started.status_code == 202, started.text
    if stop:
        assert client.post(f"{URL}/{job['id']}/trials", json={"version": 1}).status_code == 409
        assert client.delete(f"{URL}/{job['id']}").status_code == 409
        assert client.post(f"{URL}/{job['id']}/trials/stop").json()["status"] == "stopping"
    for _ in range(300):
        last = client.get(f"{URL}/{job['id']}/trials").json()[0]
        if last["ended_at"]:
            return last
        time.sleep(0.02)
    raise AssertionError(last)


def test_a_test_changes_nothing_of_the_job(
    client: TestClient, cluster: FakeCluster, gateway: FakeGateway, topics: FakeTopics, running: dict
) -> None:
    gateway.statements.clear()
    trial = try_out(client, running)
    assert (trial["status"], trial["state_fits"], trial["against"]) == ("finished", True, 1), trial
    assert trial["words"] == "The same results as version 1, 1 row. It goes on from the saved state"
    outputs = [one for one in gateway.statements if one.startswith("CREATE TEMPORARY TABLE `totals`")]
    assert len(outputs) == 3
    assert all("'topic' = 'data-platform-flink-test-" in one for one in outputs), "never the real one"
    [read] = {one for one in gateway.statements if "`orders` (" in one and "partition:0,offset:7" in one}
    assert "'scan.startup.timestamp-millis'" in read, "both versions read exactly the same"
    [now] = cluster.running()
    assert now.name == f"Totals v1 [{running['deployment']['id']}]"
    assert topics.there == set()
    for _ in range(100):
        if len(cluster.deleted_states) == 2:
            break
        time.sleep(0.02)
    assert f"s3://state/{running['deployment']['flink_job_id']}" in cluster.deleted_states, "the copy of the state"


def test_differences_are_shown(client: TestClient, topics: FakeTopics, running: dict) -> None:
    topics.new = [message(city="HUE")]
    trial = try_out(client, running)
    assert trial["words"].startswith("1 row. Compared with version 1: 1 missing, 1 new.")
    assert {"old": None, "new": {"city": "HUE"}} in trial["result"]["examples"]


def test_no_rows_at_all_prove_nothing(client: TestClient, topics: FakeTopics, running: dict) -> None:
    topics.old = topics.new = []
    assert try_out(client, running)["words"].startswith("Neither version makes any row")


def test_a_version_that_fails_says_why(client: TestClient, cluster: FakeCluster, running: dict) -> None:
    cluster.broken["UPPER"] = "Division by zero"
    trial = try_out(client, running)
    assert (trial["status"], trial["words"]) == ("failed", "Version 2: Division by zero")
    assert len(cluster.running()) == 1


def test_state_that_cannot_be_copied(client: TestClient, cluster: FakeCluster, running: dict) -> None:
    cluster.refuse_savepoint = "Storage is full"
    trial = try_out(client, running)
    assert (trial["state_fits"], trial["state_note"]) == (None, "The state could not be copied: Storage is full")


def test_state_that_does_not_fit(client: TestClient, cluster: FakeCluster, running: dict) -> None:
    cluster.misfit = "Failed to rollback to checkpoint/savepoint s3://state/1"
    trial = try_out(client, running)
    assert trial["words"].endswith("It does not go on from the saved state")
    assert trial["state_note"].startswith("The saved state does not fit the new SQL")


def test_too_many_rows(client: TestClient, topics: FakeTopics, running: dict) -> None:
    topics.new = None
    assert "wrote more than 200,000 rows" in try_out(client, running)["words"]


def test_stop(client: TestClient, cluster: FakeCluster, topics: FakeTopics, running: dict) -> None:
    cluster.slow = True
    trial = try_out(client, running, stop=True)
    assert (trial["status"], trial["words"]) == ("stopped", "Stopped by admin@example.com")
    assert len(cluster.running()) == 1
    assert topics.there == set()


def test_a_first_version_has_nothing_to_compare_with(client: TestClient, topics: FakeTopics) -> None:
    trial = try_out(client, make_job(client), version=1)
    assert trial["words"] == "It makes 1 row. There is no other version to compare with"
    assert (trial["state_fits"], trial["state_note"]) == (None, "There is no saved state yet")


def test_only_the_own_team_can_test_and_the_result_helps_a_reviewer(client: TestClient, topics: FakeTopics) -> None:
    add_person(client, "eve@example.com", "editor", "sales")
    add_person(client, "bob@example.com", "editor", "other")
    sign_in_as(client, "eve@example.com")
    job = make_job(client)
    try_out(client, job, version=1)
    sign_in_as(client, "bob@example.com")
    assert client.post(f"{URL}/{job['id']}/trials", json={"version": 1}).status_code == 403
    sign_in_as(client, "admin@example.com")
    [review] = client.get("/api/v1/reviews").json()
    assert review["tested"].startswith("It makes 1 row")
