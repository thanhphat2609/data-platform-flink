"""Who changed what. For admins."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict
from sqlalchemy import or_, select

from ..db.operations import AuditEvent
from .deps import Admin, Db

router = APIRouter(prefix="/audit", tags=["audit"])

PAGE = 100


class Event(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    at: datetime
    who: str
    action: str
    thing: str
    detail: str


@router.get("")
def list_events(_: Admin, db: Db, search: str = "", before: int | None = None) -> list[Event]:
    """The newest first, a page at a time: `before` is the id of the last one that was seen."""
    events = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(PAGE)
    if before is not None:
        events = events.where(AuditEvent.id < before)
    if search:
        columns = (AuditEvent.who, AuditEvent.action, AuditEvent.thing, AuditEvent.detail)
        events = events.where(or_(*(column.icontains(search, autoescape=True) for column in columns)))
    return [Event.model_validate(event) for event in db.scalars(events)]
