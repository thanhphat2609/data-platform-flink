"""The tables of the lake: how their files are doing, and the work on them."""

from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from ..db.lake import MaintenanceRun, TableSize
from ..db.models import StreamTable
from ..maintenance import store
from ..maintenance.plan import QUEUED, Action
from ..operations.audit import record
from .deps import Db, Editor, Me, must_be_theirs

router = APIRouter(prefix="/lake", tags=["lake"])
_HISTORY = 50


class Size(BaseModel):
    """See maintenance/numbers.py."""

    model_config = ConfigDict(extra="ignore")
    files: int
    bytes: int
    rows: int
    delete_files: int
    deletes: int
    versions: int


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    action: Action
    status: str
    asked_by: str | None
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    before: Size | None
    after: Size | None
    deleted_files: int | None
    note: str


class LakeTable(BaseModel):
    id: str
    name: str
    description: str
    team: str
    size: Size | None  # None: not measured yet
    measured_at: datetime | None
    last_run: RunOut | None


class Wanted(BaseModel):
    action: Action


@router.get("")
def list_tables(_: Me, db: Db) -> list[LakeTable]:
    sizes = {size.table_id: size for size in db.scalars(select(TableSize))}
    newest = store.newest_of_each_table(db)
    found = db.scalars(select(StreamTable).where(StreamTable.lake).order_by(StreamTable.name))
    return [_out(table, sizes.get(table.id), newest.get(table.id)) for table in found]


@router.get("/{table_id}/runs")
def history(table_id: str, _: Me, db: Db) -> list[RunOut]:
    return [RunOut.model_validate(run) for run in store.runs(db, _find(db, table_id).id, _HISTORY)]


@router.post("/{table_id}/runs", status_code=202)
def ask(table_id: str, body: Wanted, me: Editor, db: Db) -> RunOut:
    """Do it now, also when it is not needed yet."""
    table = _find(db, table_id)
    must_be_theirs(me, table)
    if store.open_run(db, table.id):
        raise HTTPException(409, f"There is work on {table.name} already. Wait until it is done")
    run = MaintenanceRun(table_id=table.id, action=body.action, status=QUEUED, asked_by=me.email)
    db.add(run)
    record(db, me, "looked after", f"table {table.name}", body.action)
    db.commit()
    return RunOut.model_validate(run)


def _find(db: Db, table_id: str) -> StreamTable:
    table = db.get(StreamTable, table_id)
    if table is None or not table.lake:
        raise HTTPException(404, "There is no such table in the lake")
    return table


def _out(table: StreamTable, size: TableSize | None, run: MaintenanceRun | None) -> LakeTable:
    return LakeTable(
        id=table.id,
        name=table.name,
        description=table.description,
        team=table.team,
        size=Size(**size.numbers) if size else None,
        measured_at=size.at if size else None,
        last_run=RunOut.model_validate(run) if run else None,
    )
