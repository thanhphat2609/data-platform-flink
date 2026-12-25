from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from ..db.models import User
from ..users import passwords, sessions
from .deps import Db, Me, Platform

router = APIRouter(prefix="/auth", tags=["auth"])


class SignIn(BaseModel):
    email: str
    password: str


class Person(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    name: str


@router.post("/sign-in")
def sign_in(body: SignIn, response: Response, db: Db, platform: Platform) -> Person:
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    # Checks a password in both cases, so that the time taken does not tell which emails exist.
    correct = passwords.verify_password(body.password, user.password_hash if user else passwords.DUMMY_HASH)
    if user is None or not correct:
        raise HTTPException(401, "Email or password is wrong")
    settings = platform.settings
    token = sessions.start(db, user, settings.session_hours)
    db.commit()
    response.set_cookie(
        sessions.COOKIE,
        token,
        max_age=settings.session_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return Person.model_validate(user)


@router.post("/sign-out", status_code=204)
def sign_out(response: Response, db: Db, dpf_session: Annotated[str | None, Cookie()] = None) -> None:
    if dpf_session:
        sessions.end(db, dpf_session)
        db.commit()
    response.delete_cookie(sessions.COOKIE)


@router.get("/me")
def me(user: Me) -> Person:
    return Person.model_validate(user)
