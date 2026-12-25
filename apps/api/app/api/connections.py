"""Connections to databases. A password comes in, and never goes out."""

import re
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..connections import browse
from ..connections.browse import DatabaseTable
from ..db.models import Connection, StreamTable
from ..operations.audit import record
from .deps import Admin, Db, Editor, Me, Platform

router = APIRouter(prefix="/connections", tags=["connections"])

# These become a part of an address, so nothing that starts an option is allowed in them.
_HOST = re.compile(r"[A-Za-z0-9]([A-Za-z0-9.\-]{0,251}[A-Za-z0-9])?")
_DATABASE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_\-]{0,127}")


class ConnectionInput(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,99}$")
    kind: Literal["mysql", "sqlserver"]
    host: str
    port: int = Field(ge=1, le=65535)
    database: str
    username: str = Field(min_length=1, max_length=128)
    tls: Literal["verify", "trust"] = "verify"
    follow: bool = False  # streaming jobs follow the changes of its tables

    @field_validator("host")
    @classmethod
    def _host(cls, value: str) -> str:
        if not _HOST.fullmatch(value):
            raise ValueError("This is not the name or the address of a server")
        return value

    @field_validator("database")
    @classmethod
    def _database(cls, value: str) -> str:
        if not _DATABASE.fullmatch(value):
            raise ValueError("The name of the database may only have letters, digits, - and _")
        return value


class NewConnection(ConnectionInput):
    password: SecretStr = Field(max_length=500)


class ChangedConnection(ConnectionInput):
    password: SecretStr | None = Field(None, max_length=500)  # the old one stays if there is none


class ConnectionOut(ConnectionInput):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_by: str


@router.get("")
def list_connections(_: Me, db: Db) -> list[ConnectionOut]:
    return [ConnectionOut.model_validate(one) for one in db.scalars(select(Connection).order_by(Connection.name))]


@router.post("", status_code=201)
async def create(body: NewConnection, me: Admin, db: Db, platform: Platform) -> ConnectionOut:
    """Saved only if Flink can reach the database with it."""
    _free_name(db, body.name)
    password = body.password.get_secret_value()
    connection = Connection(
        created_by=me.email, password=platform.secrets.lock(password), **body.model_dump(exclude={"password"})
    )
    await browse.tables(platform.live, connection, password)
    record(db, me, "added", f"connection {connection.name}", f"{connection.host}, user {connection.username}")
    return _save(db, connection)


@router.put("/{connection_id}")
async def change(connection_id: str, body: ChangedConnection, me: Admin, db: Db, platform: Platform) -> ConnectionOut:
    connection = _find(db, connection_id)
    if body.name != connection.name:
        _free_name(db, body.name)
    if body.password is None and (body.host, body.port) != (connection.host, connection.port):
        # Else anybody could send a password that they do not know to a server of their own.
        raise HTTPException(422, "Type the password again when the server changes")
    if body.password is not None:
        connection.password = platform.secrets.lock(body.password.get_secret_value())
    for field, value in body.model_dump(exclude={"password"}).items():
        setattr(connection, field, value)
    with db.no_autoflush:
        await browse.tables(platform.live, connection, platform.secrets.unlock(connection.password))
    record(db, me, "changed", f"connection {connection.name}", f"{connection.host}, user {connection.username}")
    return _save(db, connection)


@router.delete("/{connection_id}", status_code=204)
def delete(connection_id: str, me: Admin, db: Db) -> None:
    connection = _find(db, connection_id)
    using = select(StreamTable.name).where(StreamTable.connection_id == connection_id).order_by(StreamTable.name)
    if tables := list(db.scalars(using)):
        raise HTTPException(409, f"Still used by: {', '.join(tables)}. Delete these tables first")
    db.delete(connection)
    record(db, me, "deleted", f"connection {connection.name}")
    db.commit()


@router.get("/{connection_id}/tables")
async def tables(connection_id: str, _: Editor, db: Db, platform: Platform) -> list[str]:
    connection = _find(db, connection_id)
    return await browse.tables(platform.live, connection, platform.secrets.unlock(connection.password))


@router.get("/{connection_id}/tables/{name}")
async def describe(connection_id: str, name: str, _: Editor, db: Db, platform: Platform) -> DatabaseTable:
    connection = _find(db, connection_id)
    found = await browse.describe(platform.live, connection, platform.secrets.unlock(connection.password), name)
    if not found.columns:
        raise HTTPException(404, f"There is no table {name}")
    return found


def _free_name(db: Session, name: str) -> None:
    if db.scalar(select(Connection).where(Connection.name == name)):
        raise HTTPException(409, f"There is already a connection {name}")


def _save(db: Session, connection: Connection) -> ConnectionOut:
    db.add(connection)
    db.commit()
    return ConnectionOut.model_validate(connection)


def _find(db: Session, connection_id: str) -> Connection:
    connection = db.get(Connection, connection_id)
    if connection is None:
        raise HTTPException(404, "This connection does not exist")
    return connection
