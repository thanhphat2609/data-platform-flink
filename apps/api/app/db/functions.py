"""Python functions that SQL can call."""

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow


class Function(Base):
    """A function has the same name in Python and in SQL."""

    __tablename__ = "functions"
    name: Mapped[str] = mapped_column(primary_key=True)
    description: Mapped[str] = mapped_column(default="")
    team: Mapped[str]  # only its people may change it
    created_by: Mapped[str]


class FunctionVersion(Base):
    """A version never changes. A version of a job keeps the versions of the functions that it was saved with."""

    __tablename__ = "function_versions"
    name: Mapped[str] = mapped_column(ForeignKey("functions.name", ondelete="CASCADE"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str]
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
