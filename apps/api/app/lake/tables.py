"""Makes a table in the lake."""

from ..db.models import StreamTable
from ..flink.errors import FlinkError
from ..flink.gateway import Gateway
from ..tables.check import check_table
from ..tables.ddl import Ddl
from .catalog import Catalog, LakeError
from .types import can_be_key, lake_columns


async def make(catalog: Catalog, gateway: Gateway, ddl: Ddl, table: StreamTable) -> None:
    """The columns get the types of the lake. If Flink cannot read the new table, it is dropped again."""
    try:
        table.columns = lake_columns(table.columns)
        wrong = [
            one["name"] for one in table.columns if one["name"] in table.key_columns and not can_be_key(one["type"])
        ]
    except ValueError as error:
        raise LakeError(str(error), refused=True) from error
    if wrong:
        raise LakeError(f"{wrong[0]} cannot be a part of the key: its type is not exact", refused=True)
    await catalog.create(table.name, table.columns, table.key_columns)
    try:
        await check_table(gateway, ddl, table)
    except FlinkError:
        await catalog.drop(table.name)
        raise
