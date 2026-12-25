"""Copies into the lake."""

from typing import Any

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Ingestion(Base):
    """A job that the platform wrote: it copies one source into one table of the lake, and the source is watched."""

    __tablename__ = "ingestions"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("stream_tables.id", ondelete="CASCADE"))
    table_id: Mapped[str] = mapped_column(ForeignKey("stream_tables.id", ondelete="CASCADE"))
    # The columns of the source that somebody has decided about, and their types. null: Flink cannot read it.
    known: Mapped[dict[str, str | None]] = mapped_column(JSON)
    changes: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)  # see ingestion/changes.py
