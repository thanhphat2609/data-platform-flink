"""Signed-in browsers: a random token in an HttpOnly cookie. The database keeps only its hash."""

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.base import utcnow
from ..db.models import User, UserSession

COOKIE = "dpf_session"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start(db: Session, user: User, hours: int) -> str:
    """A new session; returns the value of the cookie."""
    token = secrets.token_urlsafe(32)
    db.execute(delete(UserSession).where(UserSession.expires_at < utcnow()))
    db.add(UserSession(token_hash=_hash(token), user_id=user.id, expires_at=utcnow() + timedelta(hours=hours)))
    return token


def user_of(db: Session, token: str) -> User | None:
    return db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == _hash(token), UserSession.expires_at > utcnow())
    )


def end(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == _hash(token)))


def end_all(db: Session, user: User, but: str) -> None:
    """Sign a person out everywhere, except in the browser with the token `but`."""
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.token_hash != _hash(but)))
