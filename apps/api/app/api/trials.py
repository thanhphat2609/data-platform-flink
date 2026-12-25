"""Test a version of a job beside the one that runs."""

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..db.models import Job, JobVersion
from ..db.trials import Trial
from ..operations.audit import record
from ..trials import store
from .deps import Db, Editor, Me, Platform, must_be_theirs
from .jobs import find_job

router = APIRouter(prefix="/jobs/{job_id}/trials", tags=["jobs"])


class TrialInput(BaseModel):
    version: int
    read_from: Literal["earliest", "15m", "1h", "24h"] = "1h"


class TrialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    against: int | None
    read_from: str
    status: str
    words: str
    state_fits: bool | None
    state_note: str
    result: dict[str, Any] | None
    started_by: str
    started_at: datetime
    ended_at: datetime | None


@router.get("")
def list_trials(job_id: str, _: Me, db: Db) -> list[TrialOut]:
    find_job(db, job_id)
    return [_out(trial) for trial in store.of_job(db, job_id)]


@router.post("", status_code=202)
async def start(job_id: str, body: TrialInput, me: Editor, db: Db, platform: Platform) -> TrialOut:
    """Any version may be tested, also one that waits for a review: the result helps to decide."""
    job = _theirs(db, me, job_id)
    if db.get(JobVersion, (job_id, body.version)) is None:
        raise HTTPException(404, f"There is no version {body.version}")
    if store.open_one(db, job_id):
        raise HTTPException(409, "Another test of this job is not over yet")
    store.forget_old(db, job_id)
    against = store.compare_with(db, job_id, body.version)
    trial = Trial(job_id=job_id, against=against, started_by=me.email, note="Getting ready", **body.model_dump())
    db.add(trial)
    record(db, me, "tested", f"job {job.name}", f"version {body.version}")
    db.commit()
    platform.tester.start(trial.id)
    return _out(trial)


@router.post("/stop", status_code=202)
async def stop(job_id: str, me: Editor, db: Db, platform: Platform) -> TrialOut:
    """The one that runs now."""
    _theirs(db, me, job_id)
    trial = store.open_one(db, job_id)
    if trial is None:
        raise HTTPException(409, "No test is running")
    platform.tester.stop(trial.id, f"Stopped by {me.email}")
    db.refresh(trial)
    return _out(trial)


def _theirs(db: Session, me: Editor, job_id: str) -> Job:
    job = find_job(db, job_id)
    must_be_theirs(me, job)
    return job


def _out(trial: Trial) -> TrialOut:
    fields = {name: getattr(trial, name) for name in TrialOut.model_fields if name != "words"}
    return TrialOut(**fields, words=store.words(trial))
