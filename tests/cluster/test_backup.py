"""The database of the platform can be put back from a backup."""

from cluster.machines import run

DATABASE = "flink-master-database-1"


def sql(statement: str) -> str:
    return run("docker", "exec", DATABASE, "psql", "-U", "platform", "-Atc", statement).strip()


def backup(*command: str) -> str:
    return run("docker", "exec", "flink-master-backup-1", "/backup.sh", *command)


def test_a_backup_brings_everything_back() -> None:
    people = "SELECT email, role FROM users ORDER BY email"
    before = sql(people)
    assert "admin" in before
    assert "Saved /backups/platform-" in backup("now")

    run("docker", "stop", "flink-master-api-1")
    try:
        sql("DROP TABLE users CASCADE")
        assert "Restored" in backup("restore")
        assert sql(people) == before
    finally:
        run("docker", "start", "flink-master-api-1")
