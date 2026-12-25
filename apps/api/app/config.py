"""Settings, read from environment variables that start with DPF_."""

from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DPF_", extra="ignore")

    database_url: str
    secret_key: str = Field(min_length=32)  # locks the passwords of connections. Without it they cannot be read again
    kafka_bootstrap: str

    # The live cluster: its SQL Gateway, and its JobManager.
    live_gateway: str
    live_jobmanager: str

    # The jobs cluster: the same two parts.
    jobs_gateway: str
    jobs_jobmanager: str

    # The Python cluster: its JobManager, and the runner that starts jobs on it.
    python_jobmanager: str
    python_runner: str

    # The lake: the Iceberg catalog, its secret, and where the files of the tables are.
    lake_catalog: str  # the workers use this address too
    lake_secret: str
    lake_location: str  # such as s3://bucket/tables
    lake_storage: dict[str, Any]  # how the catalog reaches it: the "storageConfigInfo" of Apache Polaris
    lake_files: dict[str, str]  # how Flink reaches it: the options of Iceberg
    check_sources_every_seconds: float = 60  # has a table changed that is copied into the lake?

    # Looking after the files of the lake.
    look_after_lake_every_seconds: float = 300
    lake_merge_after_files: int = 50  # new files since the last time
    lake_keep_hours: int = 48  # old versions of a table. A backup that is older cannot bring its rows back
    lake_unused_hours: int = 72  # a file that no version knows may belong to a job that still writes

    # The first admin, created when there are no users yet.
    admin_email: str = ""
    admin_password: str = ""
    session_hours: int = 24 * 7
    cookie_secure: bool = True  # False only for http on localhost

    # Limits of a live query. They protect the cluster from queries that nobody watches.
    query_max_rows: int = 1000
    query_max_seconds: int = 300
    queries_per_user: int = 2

    # Jobs. A new version that is not healthy after this time is taken back.
    deploy_max_seconds: int = 120
    watch_every_seconds: float = 5

    # Tests of a version beside the one that runs.
    trial_max_seconds: int = 600  # for each of the two versions
    trial_max_rows: int = 200_000  # written by one version. They are compared in the memory of this server

    # A version that an editor saves runs only after an admin has approved it.
    reviews: bool = True

    # Saved states of each job that people can go back to. Older ones are deleted.
    states_to_keep: int = 5
    clean_up_every_seconds: float = 3600

    # Alerts: a job that cannot start again for so long, and the address of the web app for the links.
    alert_after_restarting_seconds: float = 300
    public_url: str = "http://localhost:8080"
    sample_every_seconds: float = 60  # for the charts

    # Batch jobs run on the same cluster, so they must leave slots for the streaming jobs.
    batch_tasks_at_once: int = 4

    # Kafka topics that the platform creates for the results of jobs.
    topic_partitions: int = 4
    topic_replication: int = 1
