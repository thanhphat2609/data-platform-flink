"""A version is looked at before it runs. What an admin saves needs no second look."""

from ..config import Settings
from ..db.models import BatchVersion, JobVersion, User
from ..users.roles import ADMIN

WAITING = "waiting"
APPROVED = "approved"
REFUSED = "refused"


def first_review(author: User, settings: Settings) -> dict[str, str | None]:
    """The review fields of a new version."""
    if not settings.reviews or author.role == ADMIN:
        return {"review": APPROVED, "reviewed_by": author.email}
    return {"review": WAITING, "reviewed_by": None}


def why_not(version: JobVersion | BatchVersion) -> str:
    """Why this version may not run, or an empty text."""
    if version.review == WAITING:
        return f"Version {version.number} waits for a review by an admin"
    if version.review == REFUSED:
        return f"{version.reviewed_by} sent version {version.number} back: {version.review_note}"
    return ""
