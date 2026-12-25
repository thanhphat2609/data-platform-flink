"""What the platform knows about the files of the lake, and the work it does on them."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, new_id, utcnow


class TableSize(Base):
    """The newest numbers of a table of the lake. See maintenance/numbers.py."""

    __tablename__ = "table_sizes"
    table_id: Mapped[str] = mapped_column(ForeignKey("stream_tables.id", ondelete="CASCADE"), primary_key=True)
    at: Mapped[datetime]
    numbers: Mapped[dict[str, Any]] = mapped_column(JSON)


class MaintenanceRun(Base):
    """One piece of work on the files of one table."""

    __tablename__ = "maintenance_runs"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    table_id: Mapped[str] = mapped_column(ForeignKey("stream_tables.id", ondelete="CASCADE"), index=True)
    action: Mapped[str]  # see maintenance/plan.py
    status: Mapped[str]  # queued, running, succeeded or failed
    asked_by: Mapped[str | None]  # None: the platform saw that it was needed
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    flink_job_id: Mapped[str | None]
    before: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    deleted_files: Mapped[int | None]
    note: Mapped[str] = mapped_column(default="")
