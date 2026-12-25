import re
from collections.abc import Iterator

import pytest

from cluster.flink import Cluster
from cluster.http import wait_for
from cluster.machines import ROOT, start_worker

ORDERS_SQL = (ROOT / "infrastructure/non-prod/sample-data/orders.sql").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def live() -> Cluster:
    return Cluster("http://127.0.0.1:8081", "http://127.0.0.1:8083")


@pytest.fixture(scope="session")
def jobs() -> Cluster:
    return Cluster("http://127.0.0.1:8082", "http://127.0.0.1:8084")


@pytest.fixture(scope="session")
def python() -> Cluster:
    """It has no SQL Gateway."""
    return Cluster("http://127.0.0.1:8085", "")


@pytest.fixture(autouse=True)
def two_workers(live: Cluster, jobs: Cluster, python: Cluster) -> Iterator[None]:
    """Every test starts with workers 1 and 2, whatever the test before it broke."""
    start_worker(1)
    start_worker(2)
    for cluster in (live, jobs, python):
        wait_for("two workers", lambda c=cluster: c.overview()["taskmanagers"] == 2)
    yield


def _all_free(cluster: Cluster) -> bool:
    now = cluster.overview()
    return now["slots-available"] == now["slots-total"]


@pytest.fixture
def streaming_job(jobs: Cluster) -> Iterator[str]:
    """A job that never ends and has state: orders and money per city.

    It uses two slots, as many as one worker has. So after a worker is lost, no other job may need one.
    """
    wait_for("all slots to be free. Stop your jobs first", lambda: _all_free(jobs))
    session = jobs.session(execution__checkpointing__interval="3s", parallelism__default="2")
    session.run(ORDERS_SQL)
    session.run(
        "CREATE TABLE totals (city STRING, orders BIGINT, amount DECIMAL(20, 2)) WITH ('connector' = 'blackhole')"
    )
    started = session.run("INSERT INTO totals SELECT city, COUNT(*), SUM(amount) FROM orders GROUP BY city")
    job_id = started.job_id or next(v for row in started.rows for v in row if re.fullmatch(r"[0-9a-f]{32}", str(v)))
    session.close()
    wait_for("a first checkpoint", lambda: jobs.checkpoints(job_id)["counts"]["completed"] > 0)
    yield job_id
    jobs.cancel(job_id)
    wait_for("the job to stop", lambda: jobs.job(job_id)["state"] == "CANCELED")
