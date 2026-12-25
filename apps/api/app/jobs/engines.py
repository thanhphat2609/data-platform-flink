"""The two clusters that run jobs, and how each one plans, checks and starts a job.

Plain SQL goes to the cluster "jobs", through its SQL Gateway. What needs Python goes to the cluster "python", through
the runner. So the Python of users never shares a worker process with a plain SQL job.
"""

from dataclasses import dataclass
from typing import Any, Protocol

from ..flink.errors import FlinkError
from ..flink.gateway import Gateway, GatewaySession
from ..flink.jobmanager import JobManager
from ..flink.runner import Runner
from .statements import PYTHON, Query, Script


@dataclass(frozen=True)
class Planned:
    columns: list[dict[str, str]]
    text: str  # Flink's plan, with the changelog mode of each step


class Engine(Protocol):
    cluster: JobManager

    async def plan(self, wanted: Script) -> Planned: ...

    async def check(self, wanted: Script) -> None:
        """FlinkError with the place in the user's text, if it does not run or does not fit the table it writes to."""

    async def submit(self, wanted: Script) -> str:
        """Start it, and give Flink's id of the job."""


class SqlEngine:
    def __init__(self, gateway: Gateway, cluster: JobManager) -> None:
        self._gateway = gateway
        self.cluster = cluster

    async def plan(self, wanted: Script) -> Planned:
        async with self._gateway.session(wanted.settings) as session:
            await _add_tables(session, wanted)
            text = await session.run(f"EXPLAIN CHANGELOG_MODE\n{wanted.sql}")
            await session.run(f"CREATE TEMPORARY VIEW `the results` AS\n{wanted.sql}")
            described = await session.run("DESCRIBE `the results`")
        columns = [{"name": row[0], "type": row[1]} for page in described for _, row in page.changes]
        return Planned(columns, str(text[0].changes[0][1][0]))

    async def check(self, wanted: Script) -> None:
        try:
            async with self._gateway.session(wanted.settings) as session:
                await _add_tables(session, wanted)
                await session.run(f"EXPLAIN {_insert(wanted)}")
        except FlinkError as error:
            error.line = error.line - 1 if error.line else None  # the first line is ours
            raise

    async def submit(self, wanted: Script) -> str:
        async with self._gateway.session(wanted.settings) as session:
            await _add_tables(session, wanted)
            pages = await session.run(_insert(wanted))
        found = next((page.job_id for page in pages if page.job_id), None)
        if found is None:
            raise FlinkError("Flink did not say which job it started")
        return found


class PythonEngine:
    def __init__(self, runner: Runner, cluster: JobManager) -> None:
        self._runner = runner
        self.cluster = cluster

    async def plan(self, wanted: Script) -> Planned:
        answer = await self._ask("plan", wanted)
        return Planned(answer["columns"], answer["plan"])

    async def check(self, wanted: Script) -> None:
        await self._ask("check", wanted)

    async def submit(self, wanted: Script) -> str:
        return (await self._ask("submit", wanted))["job_id"]

    async def _ask(self, action: str, wanted: Script) -> dict[str, Any]:
        return await self._runner.ask(action, **vars(wanted))


class Engines:
    def __init__(self, sql: SqlEngine, python: PythonEngine) -> None:
        self._sql = sql
        self._python = python

    def of(self, cluster: str) -> Engine:
        return self._python if cluster == PYTHON else self._sql

    def for_query(self, query: Query) -> Engine:
        return self.of(query.cluster)


async def _add_tables(session: GatewaySession, wanted: Script) -> None:
    for table in wanted.tables:
        await session.run(table)


def _insert(wanted: Script) -> str:
    """The SQL stays on lines of its own, so that Flink's line numbers are the user's, plus one."""
    columns = f" ({', '.join(f'`{name}`' for name in wanted.output_columns)})" if wanted.output_columns else ""
    if wanted.replace:  # Iceberg replaces rows by their key, or all of them. The option turns the first off
        return f"INSERT OVERWRITE `{wanted.output}` /*+ OPTIONS('upsert-enabled'='false') */{columns}\n{wanted.sql}"
    return f"INSERT INTO `{wanted.output}`{columns}\n{wanted.sql}"
