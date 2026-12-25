"""Tests of a version beside the one that runs."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, new_id, utcnow


class Trial(Base):
    """One test of a version of a job."""

    __tablename__ = "trials"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    version: Mapped[int]
    against: Mapped[int | None]  # the version it is compared with, if there is one
    read_from: Mapped[str]
    status: Mapped[str] = mapped_column(default="running")  # see jobs/status.py
    note: Mapped[str] = mapped_column(default="")  # what it does now, or why it ended
    state_fits: Mapped[bool | None]  # None: not tried
    state_note: Mapped[str] = mapped_column(default="")
    state_copy: Mapped[str | None]  # where the copy of the saved state is, until the test is over
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)  # see trials/compare.py
    started_by: Mapped[str]
    started_at: Mapped[datetime] = mapped_column(default=utcnow)
    ended_at: Mapped[datetime | None]
