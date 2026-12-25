"""A live query reads Kafka, and does not touch the cluster of the jobs."""

from cluster.conftest import ORDERS_SQL
from cluster.flink import Cluster
from cluster.http import wait_for

CITIES = {"hanoi", "danang", "hcmc", "cantho"}


def test_a_live_query_reads_orders_from_kafka(live: Cluster, jobs: Cluster) -> None:
    jobs_before = jobs.overview()
    session = live.session()
    session.run(ORDERS_SQL)
    result = session.first_rows("SELECT order_id, city, amount, order_time FROM orders LIMIT 20", rows=20)
    session.close()

    assert len(result.rows) == 20
    assert {row[1] for row in result.rows} <= CITIES
    assert all(row[3] for row in result.rows), "order_time was not read"
    assert jobs.overview() == jobs_before, "a live query must not run on the cluster of the jobs"
    wait_for("the stopped query to free its slots", lambda: live.overview()["jobs-running"] == 0)
