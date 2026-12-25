"""Tells a team that something needs attention.

An alert is saved first and sent later, so that a restart of the server or a slow webhook loses nothing.
"""

import asyncio

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, sessionmaker

from ..connections.secrets import Secrets, Unreadable
from ..db.operations import Alert, AlertChannel

_PAUSES = (0, 1, 5)  # seconds before each try


def raise_alert(db: Session, team: str, text: str, page: str) -> None:
    db.add(Alert(team=team, text=text, page=page))


class Alerts:
    def __init__(self, sessions: sessionmaker[Session], secrets: Secrets, public_url: str) -> None:
        self._sessions = sessions
        self._secrets = secrets
        self._public_url = public_url.rstrip("/")
        self._http = httpx.AsyncClient(timeout=10)

    async def send_new(self) -> None:
        with self._sessions() as db:
            for alert in db.scalars(select(Alert).where(Alert.sent.is_(False)).order_by(Alert.at).limit(20)):
                mine = or_(AlertChannel.team == alert.team, AlertChannel.team.is_(None))
                channels = list(db.scalars(select(AlertChannel).where(mine)))
                problems = await asyncio.gather(*(self.send(one, alert.text, alert.page) for one in channels))
                alert.sent, alert.problem = True, ". ".join(filter(None, problems))
                db.commit()

    async def send(self, channel: AlertChannel, text: str, page: str) -> str:
        """Gives the problem, or an empty text. Never the address: it is a secret."""
        problem = ""
        for pause in _PAUSES:
            await asyncio.sleep(pause)
            try:
                url = self._secrets.unlock(channel.url)
                answer = await self._http.post(url, json={"text": f"{text}\n{self._public_url}{page}"})
            except Unreadable as error:
                return f"{channel.name}: {error}"
            except httpx.HTTPError as error:
                problem = f"{channel.name} does not answer ({type(error).__name__})"
                continue
            if answer.is_success:
                return ""
            problem = f"{channel.name} answered {answer.status_code}"
        return problem

    async def close(self) -> None:
        await self._http.aclose()
