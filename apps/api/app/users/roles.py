"""What a person may do.

A viewer looks and runs live queries. An editor also builds, but only changes things of the own team. An admin looks
after the platform: people, connections, reviews, and the things of every team.
"""

from typing import Literal

from ..db.models import User

Role = Literal["viewer", "editor", "admin"]
VIEWER: Role = "viewer"
ADMIN: Role = "admin"


def may_change(user: User, team: str) -> bool:
    return user.role == ADMIN or (user.role != VIEWER and user.team == team)
