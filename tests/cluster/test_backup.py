"""The database of the platform can be put back from a backup."""

from cluster.http import wait_for
from cluster.machines import run

DATABASE = "flink-master-database-1"
USERS_OF_IT = ("flink-master-api-1", "flink-master-catalog-1")


def sql(statement: str) -> str:
    return run("docker", "exec", DATABASE, "psql", "-U", "platform", "-Atc", statement).strip()


def backup(*command: str) -> str:
    return run("docker", "exec", "flink-master-backup-1", "/backup.sh", *command)


def test_a_backup_brings_everything_back() -> None:
    people = "SELECT email, role FROM users ORDER BY email"
    before = sql(people)
    assert "admin" in before
    assert "Saved /backups/platform-" in backup("now")

    run("docker", "stop", *USERS_OF_IT)
    try:
        sql("DROP TABLE users CASCADE")
        assert "Restored" in backup("restore")
        assert sql(people) == before
    finally:
        run("docker", "start", *USERS_OF_IT)
        for name in USERS_OF_IT:
            wait_for(f"{name} to be healthy", lambda n=name: health(n) == "healthy")


def health(container: str) -> str:
    return run("docker", "inspect", "-f", "{{.State.Health.Status}}", container).strip()
