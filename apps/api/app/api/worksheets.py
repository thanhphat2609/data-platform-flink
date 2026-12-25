"""Worksheets: SQL that a person is working on. Private to that person."""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import User, Worksheet
from .deps import Db, Me

router = APIRouter(prefix="/worksheets", tags=["worksheets"])


class NewWorksheet(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    sql: str = Field("", max_length=100_000)


class WorksheetChange(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    sql: str | None = Field(None, max_length=100_000)


class WorksheetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    sql: str
    updated_at: datetime


@router.get("")
def list_worksheets(me: Me, db: Db) -> list[WorksheetOut]:
    mine = db.scalars(select(Worksheet).where(Worksheet.owner_id == me.id).order_by(Worksheet.created_at))
    return [WorksheetOut.model_validate(sheet) for sheet in mine]


@router.post("", status_code=201)
def create(body: NewWorksheet, me: Me, db: Db) -> WorksheetOut:
    sheet = Worksheet(owner_id=me.id, **body.model_dump())
    db.add(sheet)
    db.commit()
    return WorksheetOut.model_validate(sheet)


@router.patch("/{sheet_id}")
def change(sheet_id: str, body: WorksheetChange, me: Me, db: Db) -> WorksheetOut:
    sheet = _find(db, me, sheet_id)
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(sheet, field, value)
    db.commit()
    return WorksheetOut.model_validate(sheet)


@router.delete("/{sheet_id}", status_code=204)
def delete(sheet_id: str, me: Me, db: Db) -> None:
    db.delete(_find(db, me, sheet_id))
    db.commit()


def _find(db: Session, me: User, sheet_id: str) -> Worksheet:
    sheet = db.get(Worksheet, sheet_id)
    if sheet is None or sheet.owner_id != me.id:
        raise HTTPException(404, "This worksheet does not exist")
    return sheet
