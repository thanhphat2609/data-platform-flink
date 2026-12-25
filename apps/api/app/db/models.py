"""What the platform remembers."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return uuid4().hex[:12]


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), str: Text}


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class UserSession(Base):
    """A signed-in browser. Only the hash of its token is stored."""

    __tablename__ = "user_sessions"
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime]


class StreamTable(Base):
    """A Kafka topic with names and types for its fields, so that SQL can read it."""

    __tablename__ = "stream_tables"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str] = mapped_column(default="")
    topic: Mapped[str]
    columns: Mapped[list[dict[str, str]]] = mapped_column(JSON)  # [{"name": ..., "type": ...}]
    time_column: Mapped[str | None]  # event time: needed for windows
    late_seconds: Mapped[int] = mapped_column(default=5)
    # Which row a message is about. With a key, a new message replaces the older one with the same key.
    key_columns: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_by: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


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
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class JobVersion(Base):
    """What a job does. A version never changes: an edit makes the next one."""

    __tablename__ = "job_versions"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    sql: Mapped[str]
    output: Mapped[str]  # the name of a StreamTable
    parallelism: Mapped[int]
    forget_after_days: Mapped[int]  # state of a key that is not seen for so long is dropped; 0 is never
    note: Mapped[str]
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Deployment(Base):
    """One time that a version was started. `state_path` is the newest saved state, to go on from."""

    __tablename__ = "deployments"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    version: Mapped[int]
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
