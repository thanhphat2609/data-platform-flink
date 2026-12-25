"""Work that is done again and again while the server runs."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from .flink.errors import FlinkError

log = logging.getLogger(__name__)


class Loop:
    def __init__(self, work: Callable[[], Awaitable[None]], every_seconds: float) -> None:
        self._work = work
        self._every = every_seconds
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._go())

    async def close(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.wait([self._task])

    async def _go(self) -> None:
        while True:
            try:
                await self._work()
            except FlinkError:
                pass  # the cluster does not answer: ask again soon
            except Exception:
                log.exception("%s failed", self._work.__qualname__)
            await asyncio.sleep(self._every)
