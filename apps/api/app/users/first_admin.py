from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import User
from .passwords import check_policy, hash_password
from .roles import ADMIN

TEAM = "Data Team"


def create_first_admin(db: Session, email: str, password: str) -> None:
    """Without any user nobody could sign in. Does nothing once there is a user."""
    if not email or db.scalar(select(User.id).limit(1)):
        return
    check_policy(password)
    db.add(
        User(
            email=email.strip().lower(),
            name=email.split("@")[0],
            password_hash=hash_password(password),
            role=ADMIN,
            team=TEAM,
        )
    )
    db.commit()
