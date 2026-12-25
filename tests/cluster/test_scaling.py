"""Adding a worker gives more slots, with no change on the master."""

from cluster.flink import Cluster
from cluster.http import wait_for
from cluster.machines import start_worker, stop_worker


def test_a_third_worker_joins_by_itself(live: Cluster, jobs: Cluster, python: Cluster) -> None:
    before = {cluster: cluster.overview()["slots-total"] for cluster in (live, jobs, python)}
    start_worker(3)
    try:
        for cluster, slots in before.items():
            wait_for("three workers", lambda c=cluster: c.overview()["taskmanagers"] == 3)
            assert cluster.overview()["slots-total"] == slots + slots // 2
    finally:
        stop_worker(3)
