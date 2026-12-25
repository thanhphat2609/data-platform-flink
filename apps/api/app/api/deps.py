"""What routes ask for: a database session, the signed-in user, the running services."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..db.models import User
from ..services import Services
from ..users import sessions

SAFE = {"GET", "HEAD"}
CSRF_HEADER = "x-requested-with"  # a form on another site cannot send it, so the cookie alone changes nothing


def services(request: Request) -> Services:
    return request.app.state.services


def database(request: Request) -> Iterator[Session]:
    with request.app.state.services.sessions() as db:
        yield db


Db = Annotated[Session, Depends(database)]
Platform = Annotated[Services, Depends(services)]


def signed_in(request: Request, db: Db) -> User:
    token = request.cookies.get(sessions.COOKIE)
    user = sessions.user_of(db, token) if token else None
    if user is None:
        raise HTTPException(401, "Sign in first")
    if request.method not in SAFE and CSRF_HEADER not in request.headers:
        raise HTTPException(403, f"Missing the {CSRF_HEADER} header")
    return user


Me = Annotated[User, Depends(signed_in)]
