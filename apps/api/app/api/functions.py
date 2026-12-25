"""Python functions that the SQL of jobs can call."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.functions import Function
from ..flink.errors import FlinkError
from ..flink.statements import check_python
from ..functions import store
from ..jobs.store import jobs_calling
from ..operations.audit import record
from ..tables.ddl import NAME
from .code import Problem
from .deps import Db, Editor, Me, Platform, must_be_theirs

router = APIRouter(prefix="/functions", tags=["functions"])


class CodeInput(BaseModel):
    code: str = Field(max_length=100_000)

    @field_validator("code")
    @classmethod
    def _code(cls, value: str) -> str:
        return check_python(value)


class Change(CodeInput):
    description: str = Field("", max_length=500)


class NewFunction(Change):
    name: str

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        if not NAME.fullmatch(value):
            raise ValueError("The name starts with a small letter; then small letters, digits and _")
        return value


class Trial(BaseModel):
    name: str
    code: str = Field(max_length=100_000)
    rows: list[list[Any]] = Field(max_length=20)  # the arguments of each call


class Tried(BaseModel):
    rows: list[Any] = []  # what each call gives
    printed: str = ""
    problem: Problem | None = None


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    number: int
    code: str
    created_by: str
    created_at: datetime


class FunctionLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    description: str
    team: str
    created_by: str
    newest_version: VersionOut


class FunctionOut(FunctionLine):
    versions: list[VersionOut]
    used_by: list[str]  # names of jobs


@router.get("")
def list_functions(_: Me, db: Db) -> list[FunctionLine]:
    newest = store.newest(db)
    return [
        FunctionLine.model_validate({**_fields(function), "newest_version": newest[function.name]})
        for function in db.scalars(select(Function).order_by(Function.name))
    ]


@router.post("", status_code=201)
async def create(body: NewFunction, me: Editor, db: Db, platform: Platform) -> FunctionOut:
    if db.get(Function, body.name):
        raise HTTPException(409, f"There is already a function {body.name}")
    await platform.runner.ask("function", name=body.name, code=body.code)
    function = Function(name=body.name, description=body.description, team=me.team, created_by=me.email)
    db.add(function)
    db.flush()
    store.add_version(db, function, body.code, me.email)
    record(db, me, "added", f"function {function.name}")
    db.commit()
    return _out(db, function)


@router.post("/try")
async def try_it(body: Trial, _: Editor, platform: Platform) -> Tried:
    """Call the function with some values, without Flink. Nothing is saved."""
    try:
        return Tried(**await platform.runner.ask("try", **body.model_dump()))
    except FlinkError as error:
        if not error.from_statement:
            raise
        return Tried(problem=Problem(message=error.message))


@router.get("/{name}")
def read(name: str, _: Me, db: Db) -> FunctionOut:
    return _out(db, _find(db, name))


@router.put("/{name}")
async def change(name: str, body: Change, me: Editor, db: Db, platform: Platform) -> FunctionOut:
    """Jobs go on with the version that they were saved with. The next version of a job takes the newest one."""
    function = _find(db, name)
    must_be_theirs(me, function)
    await platform.runner.ask("function", name=name, code=body.code)
    function.description = body.description
    new_version = store.add_version(db, function, body.code, me.email)
    record(db, me, "changed", f"function {name}", "a new version" if new_version else "")
    db.commit()
    return _out(db, function)


@router.delete("/{name}", status_code=204)
def delete(name: str, me: Editor, db: Db) -> None:
    function = _find(db, name)
    must_be_theirs(me, function)
    if users := jobs_calling(db, name):
        raise HTTPException(409, f"Still used by: {', '.join(users)}. Change or delete these jobs first")
    db.delete(function)
    record(db, me, "deleted", f"function {name}")
    db.commit()


def _find(db: Session, name: str) -> Function:
    function = db.get(Function, name)
    if function is None:
        raise HTTPException(404, "This function does not exist")
    return function


def _fields(function: Function) -> dict[str, str]:
    return {name: getattr(function, name) for name in ("name", "description", "team", "created_by")}


def _out(db: Session, function: Function) -> FunctionOut:
    versions = store.versions(db, function.name)
    return FunctionOut.model_validate(
        {
            **_fields(function),
            "newest_version": versions[0],
            "versions": versions,
            "used_by": jobs_calling(db, function.name),
        }
    )
