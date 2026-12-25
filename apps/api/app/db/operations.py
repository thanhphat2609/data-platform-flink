"""What the platform remembers to look after itself: who did what, alerts, how jobs are doing over time."""

from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Identity
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, new_id, utcnow


class AuditEvent(Base):
    """Something that a person changed. Events are never changed or deleted."""

    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    at: Mapped[datetime] = mapped_column(default=utcnow)
    who: Mapped[str]
    action: Mapped[str]  # a verb, such as "deployed"
    thing: Mapped[str]  # such as "job Orders per city"
    detail: Mapped[str] = mapped_column(default="")


class AlertChannel(Base):
    """A webhook that gets the alerts of one team, or of all."""

    __tablename__ = "alert_channels"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(unique=True)
    url: Mapped[str]  # locked, because whoever knows it can write into the channel
    team: Mapped[str | None]  # None is every team
    created_by: Mapped[str]


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    team: Mapped[str]
    text: Mapped[str]
    page: Mapped[str]  # where to look, such as "/jobs/1a2b"
    sent: Mapped[bool] = mapped_column(default=False)
    problem: Mapped[str] = mapped_column(default="")  # why a channel did not take it


class JobSample(Base):
    """How a running job is doing at one moment."""

    __tablename__ = "job_samples"
    deployment_id: Mapped[str] = mapped_column(ForeignKey("deployments.id", ondelete="CASCADE"), primary_key=True)
    at: Mapped[datetime] = mapped_column(primary_key=True)
    read_per_second: Mapped[float]
    written_per_second: Mapped[float]
    waiting: Mapped[int] = mapped_column(BigInteger)  # messages in Kafka that it has not read yet
    busy_percent: Mapped[float]  # of the busiest task


class UnusedState(Base):
    """Saved state in the shared storage that can be deleted."""

    __tablename__ = "unused_states"
    path: Mapped[str] = mapped_column(primary_key=True)
