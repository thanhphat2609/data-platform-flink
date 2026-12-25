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
            # Flink counts a new worker a moment before its slots.
            more = slots + slots // 2
            wait_for(f"{more} slots", lambda c=cluster, more=more: c.overview()["slots-total"] == more)
    finally:
        stop_worker(3)
