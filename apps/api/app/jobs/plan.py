"""Ask Flink about the query of a job before it runs."""

import re

from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..flink.errors import FlinkError
from ..flink.gateway import Gateway
from ..tables.ddl import Ddl
from . import store
from .statements import BATCH, insert

_CHANGES = re.compile(r"changelogMode=\[([A-Z,]*)\]")
_MUST_REPLACE = "doesn't support consuming"
_HAS_KEY = re.compile(r"INSERT-only table sources\. But the source for table '(?:\w+\.)*(\w+)'")


class Plan(BaseModel):
    columns: list[dict[str, str]]
    updates: bool  # rows change later, so the table for the results needs a key


async def plan(gateway: Gateway, ddl: Ddl, db: Session, sql: str, batch: bool = False) -> Plan:
    async with gateway.session(BATCH if batch else None) as session:
        for table in store.tables_of(db, sql, ""):
            await session.run(ddl.create(table, batch=batch))
        text = await session.run(f"EXPLAIN CHANGELOG_MODE\n{sql}")
        await session.run(f"CREATE TEMPORARY VIEW `the results` AS\n{sql}")
        described = await session.run("DESCRIBE `the results`")
    found = _CHANGES.search(str(text[0].changes[0][1][0]).split("Optimized Physical Plan")[-1])
    columns = [{"name": row[0], "type": _plain(row[1])} for page in described for _, row in page.changes]
    return Plan(columns=columns, updates=found is not None and found[1] != "I")


async def check(gateway: Gateway, ddl: Ddl, db: Session, sql: str, output: str, batch: bool = False) -> None:
    """Raises FlinkError, with the place in the user's SQL."""
    tables = store.tables_of(db, sql, output)
    if output not in {table.name for table in tables}:
        raise FlinkError(f"There is no table {output}", from_statement=True)
    try:
        async with gateway.session(BATCH if batch else None) as session:
            for table in tables:
                await session.run(ddl.create(table, batch=batch))
            await session.run(f"EXPLAIN {insert(sql, output)}")
    except FlinkError as error:
        if _MUST_REPLACE in error.message:
            error.message = f"The rows of this query change later. Choose a table with a key, or add a key to {output}"
        if found := _HAS_KEY.search(error.message):
            error.message = f"A batch job cannot read {found[1]}: it is a Kafka topic with a key. Read what fills it"
        error.line = error.line - 1 if error.line else None  # the first line is ours
        raise


def _plain(flink_type: str) -> str:
    """Without what a table for results does not need."""
    return re.sub(r" (NOT NULL|\*ROWTIME\*|\*PROCTIME\*)", "", flink_type)
