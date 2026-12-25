from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from ..db.models import User
from ..users import passwords, sessions
from ..users.roles import Role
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
    role: Role
    team: str


class NewPassword(BaseModel):
    old: str
    new: str


@router.post("/sign-in")
def sign_in(body: SignIn, response: Response, db: Db, platform: Platform) -> Person:
    email = body.email.strip().lower()
    if platform.attempts.too_many(email):
        raise HTTPException(429, "Too many wrong passwords. Wait 15 minutes")
    user = db.scalar(select(User).where(User.email == email))
    # Checks a password in both cases, so that the time taken does not tell which emails exist.
    correct = passwords.verify_password(body.password, user.password_hash if user else passwords.DUMMY_HASH)
    if user is None or not correct:
        platform.attempts.was_wrong(email)
        raise HTTPException(401, "Email or password is wrong")
    platform.attempts.was_right(email)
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


@router.post("/password", status_code=204)
def change_password(body: NewPassword, me: Me, db: Db, dpf_session: Annotated[str, Cookie()]) -> None:
    """Signs this person out everywhere else."""
    if not passwords.verify_password(body.old, me.password_hash):
        raise HTTPException(422, "The old password is wrong")
    set_password(db, me, body.new, but=dpf_session)
    db.commit()


def set_password(db: Db, user: User, password: str, but: str = "") -> None:
    try:
        passwords.check_policy(password)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    user.password_hash = passwords.hash_password(password)
    sessions.end_all(db, user, but)
