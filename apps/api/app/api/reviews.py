"""Versions that wait for a look by an admin."""

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..batch import store as batch_store
from ..db.models import BatchJob, BatchVersion, Job, JobVersion
from ..functions.store import code_of
from ..jobs import store
from ..jobs.reviews import APPROVED, REFUSED, WAITING
from ..operations.audit import record
from ..trials import store as trial_store
from .deps import Admin, Db

router = APIRouter(prefix="/reviews", tags=["reviews"])

Kind = Literal["job", "batch"]


class Review(BaseModel):
    kind: Kind
    job_id: str
    job_name: str
    team: str
    number: int
    note: str
    created_by: str
    created_at: datetime
    before: str  # the version that was approved last, as one text. Empty if there is none
    after: str
    tested: str | None  # what the last test of it has shown. None: there was none


class Decision(BaseModel):
    approve: bool
    note: str = Field("", max_length=1000)


@router.get("")
def list_reviews(_: Admin, db: Db) -> list[Review]:
    """The newest version of each job, if it waits. An older one that waits has been replaced."""
    newest, _deployments = store.newest_of_each_job(db)
    waiting: list[Review] = []
    for job in db.scalars(select(Job)):
        if newest[job.id].review == WAITING:
            waiting.append(_review(db, "job", job, store.versions(db, job.id)))
    for batch in db.scalars(select(BatchJob)):
        versions = batch_store.versions(db, batch.id)
        if versions[0].review == WAITING:
            waiting.append(_review(db, "batch", batch, versions))
    return sorted(waiting, key=lambda review: review.created_at)


@router.post("/{kind}/{job_id}/{number}", status_code=204)
def decide(kind: Kind, job_id: str, number: int, body: Decision, me: Admin, db: Db) -> None:
    model = JobVersion if kind == "job" else BatchVersion
    version = db.get(model, (job_id, number), with_for_update=True)
    if version is None:
        raise HTTPException(404, "This version does not exist")
    if version.review != WAITING:
        raise HTTPException(409, "Somebody has already looked at this version")
    if not body.approve and not body.note.strip():
        raise HTTPException(422, "Say what should be different")
    version.review = APPROVED if body.approve else REFUSED
    version.reviewed_by, version.review_note = me.email, body.note.strip()
    name = db.get_one(Job if kind == "job" else BatchJob, job_id).name
    thing = f"{'job' if kind == 'job' else 'batch job'} {name}"
    record(
        db,
        me,
        "approved" if body.approve else "sent back",
        thing,
        ": ".join(filter(None, [f"version {number}", version.review_note])),
    )
    db.commit()


def _review(db: Session, kind: Kind, job: Job | BatchJob, versions: list[Any]) -> Review:
    """`versions`: the newest first."""
    new = versions[0]
    before = next((version for version in versions[1:] if version.review == APPROVED), None)
    return Review(
        kind=kind,
        job_id=job.id,
        job_name=job.name,
        team=job.team,
        number=new.number,
        note=getattr(new, "note", ""),
        created_by=new.created_by,
        created_at=new.created_at,
        before=_as_text(db, before) if before else "",
        after=_as_text(db, new),
        tested=trial_store.last_words(db, job.id, new.number) if kind == "job" else None,
    )


def _as_text(db: Session, version: JobVersion | BatchVersion) -> str:
    """Everything that a version says, so that two can be compared line by line."""
    if isinstance(version, JobVersion):
        mark = "#" if version.python else "--"
        lines = [f"{mark} writes to {version.output}, parallelism {version.parallelism}"]
        if version.forget_after_days:
            lines.append(f"{mark} forgets a key after {version.forget_after_days} days")
        return "\n".join([*lines, version.sql or version.python, *_functions(db, version.functions)])
    parts = []
    for task in version.tasks:
        after = f", after {', '.join(task['depends_on'])}" if task["depends_on"] else ""
        writes = "replaces all rows of" if task.get("replace") else "writes to"
        head = f"-- {task['name']}: {writes} {task['output']}, parallelism {task['parallelism']}{after}"
        parts.append("\n".join([head, task["sql"], *_functions(db, task["functions"])]))
    return "\n\n".join(parts)


def _functions(db: Session, functions: dict[str, int]) -> list[str]:
    """The Python that this version calls is a part of what somebody approves."""
    return [
        f"\n# Python function {name}, version {functions[name]}\n{code}"
        for name, code in code_of(db, functions).items()
    ]
