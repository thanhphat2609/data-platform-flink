"""What every table of the platform's own database shares."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, Text
from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return uuid4().hex[:12]


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), str: Text}
