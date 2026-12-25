"""Alerts, and the webhooks that get them."""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select

from ..db.operations import Alert, AlertChannel
from ..operations.audit import record
from .deps import Admin, Db, Me, Platform

router = APIRouter(tags=["alerts"])


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    at: datetime
    team: str
    text: str
    page: str
    problem: str


class ChannelOut(BaseModel):
    """Without its address: whoever knows it can write into the channel."""

    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    team: str | None
    created_by: str


class NewChannel(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9#][A-Za-z0-9 _.#\-]{0,99}$")
    team: str | None = Field(None, max_length=60)
    url: HttpUrl


@router.get("/alerts")
def list_alerts(_: Me, db: Db) -> list[AlertOut]:
    return [AlertOut.model_validate(one) for one in db.scalars(select(Alert).order_by(Alert.at.desc()).limit(100))]


@router.get("/alert-channels")
def list_channels(_: Admin, db: Db) -> list[ChannelOut]:
    return [ChannelOut.model_validate(one) for one in db.scalars(select(AlertChannel).order_by(AlertChannel.name))]


@router.post("/alert-channels", status_code=201)
async def add(body: NewChannel, me: Admin, db: Db, platform: Platform) -> ChannelOut:
    """Saved only if the channel takes a first message."""
    if db.scalar(select(AlertChannel).where(AlertChannel.name == body.name)):
        raise HTTPException(409, f"There is already a channel {body.name}")
    url = platform.secrets.lock(str(body.url))
    channel = AlertChannel(name=body.name, team=body.team, url=url, created_by=me.email)
    who = f"the team {body.team}" if body.team else "all teams"
    if problem := await platform.alerts.send(channel, f"This channel gets the alerts of {who} from now on.", "/"):
        raise HTTPException(422, problem)
    db.add(channel)
    record(db, me, "added", f"alert channel {body.name}", who)
    db.commit()
    return ChannelOut.model_validate(channel)


@router.delete("/alert-channels/{channel_id}", status_code=204)
def delete(channel_id: str, me: Admin, db: Db) -> None:
    channel = db.get(AlertChannel, channel_id)
    if channel is None:
        raise HTTPException(404, "This channel does not exist")
    db.delete(channel)
    record(db, me, "deleted", f"alert channel {channel.name}")
    db.commit()
