from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from .deps import Me, Platform

router = APIRouter(prefix="/cluster", tags=["cluster"])


class ClusterOut(BaseModel):
    workers: int
    slots: int
    free_slots: int


@router.get("/{which}")
async def cluster(which: Literal["live", "jobs", "python"], _: Me, platform: Platform) -> ClusterOut:
    """How busy a cluster is. A query or a job needs a free slot to start."""
    now = await (platform.live_cluster if which == "live" else platform.engines.of(which).cluster).overview()
    return ClusterOut(workers=now["taskmanagers"], slots=now["slots-total"], free_slots=now["slots-available"])
