"""Find tests, and say in one sentence what they have shown."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.trials import Trial
from ..jobs import store as jobs

_KEPT = 20  # of each job


def of_job(db: Session, job_id: str) -> list[Trial]:
    """The newest first."""
    return list(db.scalars(select(Trial).where(Trial.job_id == job_id).order_by(Trial.started_at.desc())))


def open_one(db: Session, job_id: str) -> Trial | None:
    return db.scalar(select(Trial).where(Trial.job_id == job_id, Trial.ended_at.is_(None)))


def forget_old(db: Session, job_id: str) -> None:
    """Makes room for a new one."""
    for trial in of_job(db, job_id)[_KEPT - 1 :]:
        db.delete(trial)


def compare_with(db: Session, job_id: str, version: int) -> int | None:
    """The version that runs now, or ran last. Else the one before."""
    deployed = next((one.version for one in jobs.deployments(db, job_id) if one.version != version), None)
    return deployed or (version - 1 or None)


def last_words(db: Session, job_id: str, version: int) -> str | None:
    last = next((one for one in of_job(db, job_id) if one.version == version), None)
    return words(last) if last else None


def words(trial: Trial) -> str:
    if trial.result is None or trial.ended_at is None:
        return trial.note
    state = {True: ". It goes on from the saved state", False: ". It does not go on from the saved state"}
    return _difference(trial) + (state[trial.state_fits] if trial.state_fits is not None else "")


def _difference(trial: Trial) -> str:
    result = trial.result or {}
    rows = f"{result['rows']:,} row{'' if result['rows'] == 1 else 's'}"
    if trial.against is None:
        return f"It makes {rows}. There is no other version to compare with"
    if not (result["rows"] or result["missing"]):
        return "Neither version makes any row. Test it with a longer time"
    parts = {"changed": "changed", "missing": "missing", "added": "new"}
    found = [f"{result[name]:,} {word}" for name, word in parts.items() if result[name]]
    if not found:
        return f"The same results as version {trial.against}, {rows}"
    return f"{rows}. Compared with version {trial.against}: {', '.join(found)}"
