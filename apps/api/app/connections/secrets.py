"""Locks the passwords of connections, so that a copy of the database does not give them away."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


class Unreadable(Exception):
    """The password was locked with another key."""


class Secrets:
    def __init__(self, key: str) -> None:
        self._lock = Fernet(base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()))

    def lock(self, text: str) -> str:
        return self._lock.encrypt(text.encode()).decode()

    def unlock(self, locked: str) -> str:
        try:
            return self._lock.decrypt(locked.encode()).decode()
        except InvalidToken as error:
            raise Unreadable("DPF_SECRET_KEY has changed. Type the password of this connection again") from error
