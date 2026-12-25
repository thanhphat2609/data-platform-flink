"""Flink checks a table before it is saved, by planning a query on it: CREATE TABLE alone finds too few mistakes."""

from ..db.models import StreamTable
from ..flink.gateway import Gateway
from .ddl import Ddl, Use


async def check_table(gateway: Gateway, ddl: Ddl, table: StreamTable, use: Use = "live") -> None:
    async with gateway.session() as session:
        await session.run(ddl.create(table, use=use))
        await session.run(f"EXPLAIN SELECT * FROM `{table.name}`")
