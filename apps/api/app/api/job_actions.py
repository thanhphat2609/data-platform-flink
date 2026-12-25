"""What people do with a job: deploy a version, stop it, read its log."""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..db.models import Deployment, JobVersion
from ..jobs import store
from ..jobs.deployer import Busy
from ..jobs.logs import lines_of
from ..jobs.reviews import why_not
from ..jobs.statements import Start, query_of
from ..jobs.status import ACTIVE, STOPPING
from ..operations.audit import record
from ..tables.ddl import ReadFrom
from .deps import Db, Editor, Me, Platform, must_be_theirs
from .jobs import JobOut, find_job, job_out

router = APIRouter(prefix="/jobs/{job_id}", tags=["jobs"])

_IN_WORDS: dict[str, str] = {
    "earliest": "the oldest message",
    "latest": "new messages only",
    "15m": "15 minutes ago",
    "1h": "1 hour ago",
    "24h": "24 hours ago",
}


class Deploy(BaseModel):
    version: int
    start: Literal["state"] | ReadFrom = "state"  # go on from saved state, or start without state
    state_of: str | None = None  # the deployment whose state to use; the newest one if not given


class Log(BaseModel):
    lines: list[str]


@router.post("/deploy", status_code=202)
async def deploy(job_id: str, body: Deploy, me: Editor, db: Db, platform: Platform) -> JobOut:
    job = find_job(db, job_id)
    must_be_theirs(me, job)
    version = db.get(JobVersion, (job_id, body.version))
    if version is None:
        raise HTTPException(404, f"There is no version {body.version}")
    if reason := why_not(version):
        raise HTTPException(409, reason)
    if platform.deployer.is_busy(job_id):
        raise HTTPException(409, "Wait until the last change of this job is done")
    past = store.deployments(db, job_id)
    old = past[0] if past and past[0].status in ACTIVE else None
    if old and not old.flink_job_id:
        raise HTTPException(409, "The job is still starting")
    start, words = _start(body, past, old)
    new = Deployment(
        job_id=job_id,
        version=body.version,
        cluster=query_of(version).cluster,
        started_from=words,
        started_by=me.email,
    )
    db.add(new)
    record(db, me, "deployed", f"job {job.name}", f"version {body.version}, from {words}")
    db.commit()
    platform.deployer.deploy(job_id, new, start, old)
    return job_out(db, job, platform)


@router.post("/stop", status_code=202)
async def stop(job_id: str, me: Editor, db: Db, platform: Platform) -> JobOut:
    """Save the state, then stop."""
    job = find_job(db, job_id)
    must_be_theirs(me, job)
    past = store.deployments(db, job_id, 1)
    if not past or past[0].status not in ACTIVE or not past[0].flink_job_id:
        raise HTTPException(409, "The job does not run")
    try:
        platform.deployer.stop(past[0], f"Stopped by {me.email}")
    except Busy as error:
        raise HTTPException(409, str(error)) from error
    record(db, me, "stopped", f"job {job.name}")
    db.commit()
    answer = job_out(db, job, platform)
    answer.deployments[0].status = STOPPING
    return answer


@router.get("/log")
async def log(job_id: str, _: Me, db: Db, platform: Platform) -> Log:
    """The newest lines of the newest deployment."""
    past = store.deployments(db, job_id, 1)
    if not past or not past[0].flink_job_id:
        return Log(lines=[])
    return Log(lines=await lines_of(platform.engines.of(past[0].cluster).cluster, past[0].flink_job_id))


def _start(body: Deploy, past: list[Deployment], old: Deployment | None) -> tuple[Start, str]:
    """Where to start, and the same in words for the history."""
    if body.start != "state":
        return Start(read_from=body.start), _IN_WORDS[body.start]
    if body.state_of:
        saved = next((one for one in past if one.id == body.state_of and one.state_path), None)
    else:
        saved = old or next((one for one in past if one.state_path), None)
    if saved is None:
        raise HTTPException(422, "There is no saved state. Choose where in the topic to start")
    words = "where version {0} is stopped" if saved is old else "the state of version {0}"
    return Start(state_of=saved.id), words.format(saved.version)
