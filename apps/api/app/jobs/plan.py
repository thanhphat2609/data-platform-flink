"""Ask Flink about the query of a job before it runs."""

import re

from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..flink.errors import FlinkError
from ..functions.store import code_of
from ..tables.ddl import Ddl
from . import store
from .engines import Engines
from .statements import BATCH, Query, Script, create_tables

_CHANGES = re.compile(r"changelogMode=\[([A-Z,]*)\]")
_MUST_REPLACE = "doesn't support consuming"
_HAS_KEY = re.compile(r"INSERT-only table sources\. But the source for table '(?:\w+\.)*(\w+)'")


class Plan(BaseModel):
    columns: list[dict[str, str]]
    updates: bool  # rows change later, so the table for the results needs a key


async def plan(engines: Engines, ddl: Ddl, db: Session, query: Query, batch: bool = False) -> Plan:
    planned = await engines.for_query(query).plan(_script(ddl, db, query, "", batch))
    found = _CHANGES.search(planned.text.split("Optimized Physical Plan")[-1])
    columns = [{**column, "type": _plain(column["type"])} for column in planned.columns]
    return Plan(columns=columns, updates=found is not None and found[1] != "I")


async def check(engines: Engines, ddl: Ddl, db: Session, query: Query, output: str, batch: bool = False) -> None:
    """Raises FlinkError, with the place in the user's text."""
    if not store.table_exists(db, output):
        raise FlinkError(f"There is no table {output}", from_statement=True)
    try:
        await engines.for_query(query).check(_script(ddl, db, query, output, batch))
    except FlinkError as error:
        if _MUST_REPLACE in error.message:
            error.message = f"The rows of this query change later. Choose a table with a key, or add a key to {output}"
        if found := _HAS_KEY.search(error.message):
            error.message = f"A batch job cannot read {found[1]}: it is a Kafka topic with a key. Read what fills it"
        raise


def _script(ddl: Ddl, db: Session, query: Query, output: str, batch: bool) -> Script:
    return Script(
        settings=BATCH if batch else {},
        tables=create_tables(ddl, store.tables_of(db, query, output), output, "batch" if batch else "stream"),
        sql=query.sql,
        python=query.python,
        functions=code_of(db, query.functions),
        output=output,
    )


def _plain(flink_type: str) -> str:
    """Without what a table for results does not need."""
    return re.sub(r" (NOT NULL|\*ROWTIME\*|\*PROCTIME\*)", "", flink_type)
