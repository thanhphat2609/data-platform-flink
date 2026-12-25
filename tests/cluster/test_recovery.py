"""A streaming job goes on from its last checkpoint after a machine or a process is lost."""

from cluster.flink import Cluster
from cluster.http import wait_for
from cluster.machines import kill_and_restart, kill_worker


def restored(cluster: Cluster, job_id: str) -> dict | None:
    """The checkpoint the job came back from, once all of its tasks run again."""
    if not cluster.is_running(job_id):
        return None
    return cluster.checkpoints(job_id)["latest"]["restored"]


def test_a_job_survives_a_killed_worker(jobs: Cluster, streaming_job: str) -> None:
    lost = sorted(jobs.hosts(streaming_job))[0]
    kill_worker(lost)

    wait_for("the job to continue from a checkpoint", lambda: restored(jobs, streaming_job))
    assert lost not in jobs.hosts(streaming_job)


def test_a_job_survives_a_killed_jobmanager(jobs: Cluster, streaming_job: str) -> None:
    kill_and_restart("flink-master-jobmanager-jobs-1")

    wait_for("the job to continue from a checkpoint", lambda: restored(jobs, streaming_job))
