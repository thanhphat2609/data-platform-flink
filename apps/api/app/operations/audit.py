"""Writes down who changed what. It is saved together with the change, or not at all."""

from sqlalchemy.orm import Session

from ..db.models import User
from ..db.operations import AuditEvent


def record(db: Session, who: User, action: str, thing: str, detail: str = "") -> None:
    db.add(AuditEvent(who=who.email, action=action, thing=thing, detail=detail))
