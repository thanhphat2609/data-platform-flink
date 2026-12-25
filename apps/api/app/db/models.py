"""What the platform remembers: people, tables, worksheets, jobs. For the rest, see functions.py, lake.py,
operations.py and trials.py."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, new_id, utcnow


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    password_hash: Mapped[str]
    role: Mapped[str]  # see users/roles.py
    team: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class UserSession(Base):
    """A signed-in browser. Only the hash of its token is stored."""

    __tablename__ = "user_sessions"
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime]


class Connection(Base):
    """How to reach a database of somebody else."""

    __tablename__ = "connections"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(unique=True)
    kind: Mapped[str]  # "mysql" or "sqlserver"
    host: Mapped[str]
    port: Mapped[int]
    database: Mapped[str]
    username: Mapped[str]
    password: Mapped[str]  # locked, see connections/secrets.py
    tls: Mapped[str]  # "verify" checks the certificate, "trust" takes any
    follow: Mapped[bool]  # streaming jobs follow the changes of its tables, instead of reading them once
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class StreamTable(Base):
    """A Kafka topic, or a table of a database or the lake, with names and types for its fields, for SQL."""

    __tablename__ = "stream_tables"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str] = mapped_column(default="")
    lake: Mapped[bool] = mapped_column(default=False)  # this, or the next one, or the next two
    topic: Mapped[str | None]
    connection_id: Mapped[str | None] = mapped_column(ForeignKey("connections.id"))
    database_table: Mapped[str | None]
    columns: Mapped[list[dict[str, str]]] = mapped_column(JSON)  # [{"name": ..., "type": ...}]
    time_column: Mapped[str | None]  # event time: needed for windows
    late_seconds: Mapped[int] = mapped_column(default=5)
    # Which row a message is about. With a key, a new message replaces the older one with the same key.
    key_columns: Mapped[list[str]] = mapped_column(JSON, default=list)
    team: Mapped[str]  # only its people may change it
    created_by: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    connection: Mapped[Connection | None] = relationship()


class Worksheet(Base):
    __tablename__ = "worksheets"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str]
    sql: Mapped[str] = mapped_column(default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class QueryRecord(Base):
    """One run of a live query, for the history. The rows themselves are not kept."""

    __tablename__ = "queries"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    sql: Mapped[str]
    status: Mapped[str]
    note: Mapped[str] = mapped_column(default="")
    row_count: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    ended_at: Mapped[datetime | None]


class Job(Base):
    """A streaming job: one query that always runs, and writes into one table."""

    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str] = mapped_column(default="")
    team: Mapped[str]  # only its people may change it
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class JobVersion(Base):
    """What a job does. A version never changes: an edit makes the next one."""

    __tablename__ = "job_versions"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    sql: Mapped[str]  # this, or `python`; the other one is empty
    python: Mapped[str] = mapped_column(default="")
    functions: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)  # the versions of those that it calls
    output: Mapped[str]  # the name of a StreamTable
    output_columns: Mapped[list[str]] = mapped_column(JSON, default=list)  # the ones it had then
    parallelism: Mapped[int]
    forget_after_days: Mapped[int]  # state of a key that is not seen for so long is dropped; 0 is never
    note: Mapped[str]
    review: Mapped[str]  # see jobs/reviews.py
    reviewed_by: Mapped[str | None]
    review_note: Mapped[str] = mapped_column(default="")
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Deployment(Base):
    """One time that a version was started. `state_path` is the newest saved state, to go on from."""

    __tablename__ = "deployments"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    version: Mapped[int]
    cluster: Mapped[str] = mapped_column(default="jobs")  # see jobs/engines.py
    status: Mapped[str] = mapped_column(default="starting")  # see jobs/status.py
    note: Mapped[str] = mapped_column(default="")
    started_from: Mapped[str]  # in words, such as "the oldest message"
    flink_job_id: Mapped[str | None]
    state_path: Mapped[str | None]
    state_at: Mapped[datetime | None]
    state_bytes: Mapped[int | None] = mapped_column(BigInteger)
    started_by: Mapped[str]
    started_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    ended_at: Mapped[datetime | None]


class BatchJob(Base):
    """Tasks that run one after another, by a schedule, after another job, or by hand."""

    __tablename__ = "batch_jobs"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str] = mapped_column(default="")
    cron: Mapped[str | None]
    time_zone: Mapped[str]
    after_id: Mapped[str | None] = mapped_column(ForeignKey("batch_jobs.id"))  # runs when this job has succeeded
    paused: Mapped[bool] = mapped_column(default=False)
    next_at: Mapped[datetime | None]
    retries: Mapped[int]
    retry_minutes: Mapped[int]
    max_minutes: Mapped[int]  # a task that takes longer is stopped
    team: Mapped[str]  # only its people may change it
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class BatchVersion(Base):
    """The tasks of a batch job. A version never changes: an edit makes the next one."""

    __tablename__ = "batch_versions"
    job_id: Mapped[str] = mapped_column(ForeignKey("batch_jobs.id", ondelete="CASCADE"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    tasks: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # see batch/tasks.py
    review: Mapped[str]  # see jobs/reviews.py
    reviewed_by: Mapped[str | None]
    review_note: Mapped[str] = mapped_column(default="")
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Run(Base):
    """One run of a batch job, for one period of time."""

    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(ForeignKey("batch_jobs.id", ondelete="CASCADE"), index=True)
    version: Mapped[int]
    status: Mapped[str] = mapped_column(default="queued", index=True)  # see batch/status.py
    started_by: Mapped[str]  # in words, such as "the schedule"
    period_start: Mapped[datetime]
    period_end: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]


class TaskRun(Base):
    __tablename__ = "task_runs"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    name: Mapped[str]
    status: Mapped[str] = mapped_column(default="waiting")
    note: Mapped[str] = mapped_column(default="")
    attempt: Mapped[int] = mapped_column(default=0)  # how often it was started
    tries_left: Mapped[int]
    not_before: Mapped[datetime | None]  # when to try again
    flink_job_id: Mapped[str | None]
    started_at: Mapped[datetime | None]  # the last attempt
    ended_at: Mapped[datetime | None]
