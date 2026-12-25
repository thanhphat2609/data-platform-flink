"""The people who can sign in, their roles and teams. For admins."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from ..db.models import User
from ..operations.audit import record
from ..users.roles import Role
from .auth import Person, set_password
from .deps import Admin, Db

router = APIRouter(prefix="/people", tags=["people"])


class PersonInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    role: Role
    team: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,59}$")


class NewPerson(PersonInput):
    email: str = Field(max_length=254)
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if value.count("@") != 1 or value.startswith("@") or value.endswith("@") or " " in value:
            raise ValueError("This is not an email address")
        return value


class Password(BaseModel):
    password: str


@router.get("")
def list_people(_: Admin, db: Db) -> list[Person]:
    return [Person.model_validate(one) for one in db.scalars(select(User).order_by(User.team, User.name))]


@router.post("", status_code=201)
def add(body: NewPerson, me: Admin, db: Db) -> Person:
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(409, f"{body.email} can sign in already")
    user = User(email=body.email, name=body.name, role=body.role, team=body.team, password_hash="")
    db.add(user)
    db.flush()
    set_password(db, user, body.password)
    record(db, me, "added", f"person {user.email}", f"{user.role}, {user.team}")
    db.commit()
    return Person.model_validate(user)


@router.put("/{user_id}")
def change(user_id: str, body: PersonInput, me: Admin, db: Db) -> Person:
    user = _find(db, user_id)
    if user.id == me.id and body.role != me.role:
        raise HTTPException(409, "You cannot change your own role. Ask another admin")
    user.name, user.role, user.team = body.name, body.role, body.team
    record(db, me, "changed", f"person {user.email}", f"{user.role}, {user.team}")
    db.commit()
    return Person.model_validate(user)


@router.post("/{user_id}/password", status_code=204)
def reset_password(user_id: str, body: Password, me: Admin, db: Db) -> None:
    """For somebody who forgot it. Signs this person out everywhere."""
    user = _find(db, user_id)
    set_password(db, user, body.password)
    record(db, me, "set a new password for", f"person {user.email}")
    db.commit()


@router.delete("/{user_id}", status_code=204)
def delete(user_id: str, me: Admin, db: Db) -> None:
    """Their worksheets go too. What they built stays with their team."""
    user = _find(db, user_id)
    if user.id == me.id:
        raise HTTPException(409, "You cannot delete yourself. Ask another admin")
    db.delete(user)
    record(db, me, "deleted", f"person {user.email}")
    db.commit()


def _find(db: Db, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "This person does not exist")
    return user
