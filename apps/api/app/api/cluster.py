from fastapi import APIRouter
from pydantic import BaseModel

from .deps import Me, Platform

router = APIRouter(prefix="/cluster", tags=["cluster"])


class ClusterOut(BaseModel):
    workers: int
    slots: int
    free_slots: int


@router.get("/live")
async def live(_: Me, platform: Platform) -> ClusterOut:
    """How busy the live cluster is. A query needs a free slot to start."""
    now = await platform.live_cluster.overview()
    return ClusterOut(workers=now["taskmanagers"], slots=now["slots-total"], free_slots=now["slots-available"])
