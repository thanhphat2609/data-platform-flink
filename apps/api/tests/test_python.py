"""Python functions in SQL, and jobs in Python. Both run on a cluster of their own."""

import time

import pytest
from fastapi.testclient import TestClient

from app.jobs import health

from .conftest import make_job
from .fake_cluster import FakeCluster
from .fake_runner import FakeRunner
from .test_deployments import deploy, until

API = "/api/v1"
SHOUT = "@udf(result_type='STRING')\ndef shout(text):\n    return text.upper()"
CALLS = {"sql": "SELECT shout(city) FROM orders", "output": "totals"}
JOB = 'def job(t_env):\n    return t_env.from_path("orders")'


@pytest.fixture(autouse=True)
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "_LOOK_EVERY", 0.01)


@pytest.fixture
def shout(client: TestClient) -> dict:
    made = client.post(f"{API}/functions", json={"name": "shout", "code": SHOUT})
    assert made.status_code == 201, made.text
    return made.json()


def test_a_job_keeps_the_version_of_a_function(client: TestClient, runner: FakeRunner, shout: dict) -> None:
    job = make_job(client)
    versions = f"{API}/jobs/{job['id']}/versions"
    assert client.post(versions, json=CALLS).json()["newest_version"]["functions"] == {"shout": 1}
    louder = SHOUT.replace("upper()", "upper() + '!'")
    changed = client.put(f"{API}/functions/shout", json={"code": louder}).json()
    assert (changed["newest_version"]["number"], changed["used_by"]) == (2, ["Totals"])
    deploy(client, job, version=2, start="earliest")
    until(client, job, "running")
    assert runner.last("submit")["functions"] == {"shout": SHOUT}, "version 1, which the job was saved with"
    assert client.post(versions, json=CALLS).json()["newest_version"]["functions"] == {"shout": 2}


def test_a_job_moves_between_the_clusters_with_its_state(
    client: TestClient, cluster: FakeCluster, python_cluster: FakeCluster, shout: dict
) -> None:
    job = make_job(client)
    deploy(client, job, start="earliest")
    first = until(client, job, "running")["deployment"]
    client.post(f"{API}/jobs/{job['id']}/versions", json=CALLS)
    python_cluster.broken["shout"] = "It does not work"
    deploy(client, job, version=2)
    back = until(client, job, "running")
    assert [(d["version"], d["cluster"], d["status"]) for d in back["deployments"]] == [
        (1, "jobs", "running"),
        (2, "python", "failed"),
        (1, "jobs", "stopped"),
    ]
    python_cluster.broken.clear()
    deploy(client, job, version=2)
    assert until(client, job, "running")["deployment"]["cluster"] == "python"
    [now] = python_cluster.running()
    assert now.started_from and now.started_from.startswith("s3://state/")
    assert first["flink_job_id"] in cluster.jobs
    assert cluster.running() == []


def test_a_job_in_python(client: TestClient, runner: FakeRunner, python_cluster: FakeCluster) -> None:
    make_job(client)
    made = client.post(f"{API}/jobs", json={"name": "In Python", "python": JOB, "output": "totals"})
    assert made.status_code == 201, made.text
    deploy(client, made.json(), start="earliest")
    until(client, made.json(), "running")
    asked = runner.last("submit")
    assert (asked["python"], asked["sql"], asked["output"]) == (JOB, "", "totals")
    assert [table.split("`")[1] for table in asked["tables"]] == ["orders", "totals"], "it names orders in a text"
    assert len(python_cluster.running()) == 1


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ({"python": "def job(:"}, "invalid syntax"),
        ({"python": JOB, "sql": "SELECT 1"}, "Value error, Write SQL or Python, not both"),
        ({}, "Value error, Write a query first"),
    ],
)
def test_wrong_code_is_not_saved(client: TestClient, code: dict, message: str) -> None:
    make_job(client)
    answer = client.post(f"{API}/jobs", json={"name": "Wrong", "output": "totals", **code})
    assert answer.status_code == 422
    assert message in answer.json()["detail"][0]["msg"]


def test_problems_say_where(client: TestClient, runner: FakeRunner) -> None:
    make_job(client)

    def problem(answer: dict) -> tuple:
        runner.answers["check"] = {"problem": answer}
        found = client.post(f"{API}/jobs/check", json={"python": JOB, "output": "totals"}).json()["problem"]
        return found["message"], found["line"]

    trace = "org.apache.flink.table.api.ValidationException: Table `orderz` was not found.\n\tat org.apache.X"
    assert problem({"trace": trace, "line": 2}) == ("Table `orderz` was not found", 2)
    assert problem({"message": "KeyError: 1", "line": 4, "function": "shout"}) == (
        "Function shout, line 4: KeyError: 1",
        None,
    )


def test_a_worksheet_says_where_functions_run(client: TestClient, shout: dict) -> None:
    for path in ("queries/check", "queries"):
        answer = client.post(f"{API}/{path}", json={"sql": "SELECT shout('a')"}).text
        assert "shout is a Python function. It runs in jobs" in answer


def test_try_a_function(client: TestClient, runner: FakeRunner) -> None:
    runner.answers["try"] = {"rows": ["A"], "printed": "hello"}
    body = {"name": "shout", "code": SHOUT, "rows": [["a"]]}
    assert client.post(f"{API}/functions/try", json=body).json() == {"rows": ["A"], "printed": "hello", "problem": None}
    runner.answers["try"] = {"problem": {"message": "KeyError: 1", "line": 3, "function": "shout"}}
    tried = client.post(f"{API}/functions/try", json=body).json()
    assert tried["problem"]["message"] == "Function shout, line 3: KeyError: 1"


def test_a_function_that_flink_refuses_is_not_saved(client: TestClient, runner: FakeRunner) -> None:
    runner.answers["function"] = {"problem": {"message": "There is no type `STRNG`"}}
    answer = client.post(f"{API}/functions", json={"name": "shout", "code": SHOUT})
    assert (answer.status_code, answer.json()["detail"]) == (422, "There is no type `STRNG`")
    assert client.get(f"{API}/functions").json() == []


def test_a_function_that_a_job_calls_stays(client: TestClient, shout: dict) -> None:
    job = make_job(client)
    client.post(f"{API}/jobs/{job['id']}/versions", json=CALLS)
    client.post(f"{API}/jobs/{job['id']}/versions", json={"sql": "SELECT 1", "output": "totals"})
    assert client.delete(f"{API}/functions/shout").status_code == 409, "people can go back to version 2"
    client.delete(f"{API}/jobs/{job['id']}")
    assert client.delete(f"{API}/functions/shout").status_code == 204


def test_a_batch_task_calls_a_function(
    client: TestClient, cluster: FakeCluster, python_cluster: FakeCluster, shout: dict
) -> None:
    make_job(client)
    tasks = [
        {"name": "plain", "sql": "SELECT city FROM orders", "output": "totals"},
        {"name": "loud", **CALLS, "depends_on": ["plain"]},
    ]
    job = client.post(f"{API}/batch-jobs", json={"name": "Nightly", "tasks": tasks}).json()
    [run] = client.post(f"{API}/batch-jobs/{job['id']}/runs", json={}).json()
    for _ in range(200):
        if client.get(f"{API}/runs/{run['id']}").json()["status"] == "succeeded":
            break
        time.sleep(0.02)
    assert [len(one.jobs) for one in (cluster, python_cluster)] == [1, 1]
