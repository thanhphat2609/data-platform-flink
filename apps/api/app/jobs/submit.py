"""Start a job on Flink."""

from ..flink.errors import FlinkError
from ..flink.gateway import Gateway
from .statements import Script


async def submit(gateway: Gateway, wanted: Script) -> str:
    """Gives Flink's id of the job."""
    async with gateway.session(wanted.settings) as session:
        for table in wanted.tables:
            await session.run(table)
        pages = await session.run(wanted.insert)
    found = next((page.job_id for page in pages if page.job_id), None)
    if found is None:
        raise FlinkError("Flink did not say which job it started")
    return found
