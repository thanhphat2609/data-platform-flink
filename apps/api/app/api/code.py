"""What people write: SQL, or Python. And what Flink says about it."""

from collections.abc import Awaitable
from typing import Self

from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from ..flink.errors import FlinkError
from ..flink.statements import NotAllowed, check_python, one_select
from ..functions.store import called_by
from ..jobs.statements import Query


class Problem(BaseModel):
    message: str
    line: int | None = None
    column: int | None = None


class Check(BaseModel):
    problem: Problem | None


class Sql(BaseModel):
    sql: str = Field(max_length=100_000)


class Code(BaseModel):
    """One of the two."""

    sql: str = Field("", max_length=100_000)
    python: str = Field("", max_length=100_000)

    def query(self, db: Session) -> Query:
        """With the newest versions of the functions that it calls. NotAllowed if it cannot be a job."""
        if self.python:
            code = check_python(self.python)
            return Query("", code, called_by(db, "", code))
        sql = one_select(self.sql)
        return Query(sql, functions=called_by(db, sql))


class ValidCode(Code):
    """For what is saved: a mistake is refused at once."""

    @model_validator(mode="after")
    def _one(self) -> Self:
        if self.sql and self.python:
            raise ValueError("Write SQL or Python, not both")
        if self.python:
            check_python(self.python)
        else:
            self.sql = one_select(self.sql)
        return self


async def checked(work: Awaitable[None]) -> Check:
    """The answer to a check: the problem that Flink found, if there is one."""
    try:
        await work
    except NotAllowed as error:
        return Check(problem=Problem(message=str(error), line=error.line))
    except FlinkError as error:
        return Check(problem=Problem(message=error.message, line=error.line, column=error.column))
    return Check(problem=None)
