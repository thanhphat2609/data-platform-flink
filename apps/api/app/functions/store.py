"""Read and write functions, and find the ones that a query calls."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from ..db.functions import Function, FunctionVersion
from ..flink.statements import calls

Numbers = dict[str, int]  # the version of each function, by name


def versions(db: Session, name: str) -> list[FunctionVersion]:
    """The newest first."""
    mine = select(FunctionVersion).where(FunctionVersion.name == name)
    return list(db.scalars(mine.order_by(FunctionVersion.number.desc())))


def newest(db: Session) -> dict[str, FunctionVersion]:
    found = select(FunctionVersion).ext(distinct_on(FunctionVersion.name))
    return {v.name: v for v in db.scalars(found.order_by(FunctionVersion.name, FunctionVersion.number.desc()))}


def add_version(db: Session, function: Function, code: str, by: str) -> bool:
    """Makes a new version, if the code is not the same as before."""
    before = versions(db, function.name)[:1]
    if before and before[0].code == code:
        return False
    number = before[0].number + 1 if before else 1
    db.add(FunctionVersion(name=function.name, number=number, code=code, created_by=by))
    return True


def called_by(db: Session, sql: str, python: str = "") -> Numbers:
    """The newest version of each saved function that this code calls."""
    names = calls(sql, python)
    return {name: version.number for name, version in newest(db).items() if name in names}


def code_of(db: Session, functions: Numbers) -> dict[str, str]:
    return {name: db.get_one(FunctionVersion, (name, number)).code for name, number in sorted(functions.items())}
