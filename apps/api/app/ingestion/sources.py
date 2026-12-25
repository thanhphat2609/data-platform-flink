"""Asks a source which columns it has now."""

import asyncio

from ..connections import browse
from ..connections.secrets import Secrets
from ..db.models import StreamTable
from ..flink.gateway import Gateway
from ..tables.topics import Topics
from . import messages
from .changes import Known


class Sources:
    def __init__(self, gateway: Gateway, topics: Topics, secrets: Secrets) -> None:
        self._gateway = gateway
        self._topics = topics
        self._secrets = secrets

    async def look(self, table: StreamTable, known: Known) -> Known:
        """`known` is what is known already: of a topic, only its newest messages can be seen."""
        if table.topic:
            newest = await asyncio.to_thread(self._topics.newest, table.topic)
            return messages.look(newest, table.columns, known)
        assert table.connection and table.database_table
        password = self._secrets.unlock(table.connection.password)
        found = await browse.describe(self._gateway, table.connection, password, table.database_table)
        return {**{column["name"]: column["type"] for column in found.columns}, **dict.fromkeys(found.skipped)}
