"""Alerts about streaming jobs."""

from sqlalchemy.orm import Session

from ..db.models import Deployment, Job
from ..operations.alerts import raise_alert


def alert_about(db: Session, deployment: Deployment, what: str) -> None:
    job = db.get_one(Job, deployment.job_id)
    raise_alert(db, job.team, f"The job {job.name} {what}", f"/jobs/{job.id}")
