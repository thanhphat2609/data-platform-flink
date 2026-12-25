"""Slows down whoever guesses passwords: after some wrong ones, an email must wait."""

from collections import defaultdict
from time import monotonic

MOST = 10
WINDOW_SECONDS = 15 * 60


class Attempts:
    def __init__(self) -> None:
        self._wrong: dict[str, list[float]] = defaultdict(list)

    def too_many(self, email: str) -> bool:
        since = monotonic() - WINDOW_SECONDS
        self._wrong = defaultdict(list, {who: at for who, at in self._wrong.items() if at[-1] > since})
        return sum(at > since for at in self._wrong.get(email, [])) >= MOST

    def was_wrong(self, email: str) -> None:
        self._wrong[email].append(monotonic())

    def was_right(self, email: str) -> None:
        self._wrong.pop(email, None)
