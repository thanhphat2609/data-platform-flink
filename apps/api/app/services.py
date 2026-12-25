"""Everything the server needs to run, built once from the settings."""

from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .db.session import make_engine, session_factory
from .flink.gateway import Gateway
from .flink.jobmanager import JobManager
from .queries.runner import QueryRunner
from .tables.topics import Topics


class Services:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = make_engine(settings.database_url)
        self.sessions: sessionmaker[Session] = session_factory(self.engine)
        self.live = Gateway(settings.live_gateway)
        self.live_cluster = JobManager(settings.live_jobmanager)
        self.topics = Topics(settings.kafka_bootstrap)
        self.queries = QueryRunner(self.live, self.sessions, settings)

    async def close(self) -> None:
        await self.queries.close()
        await self.live.close()
        await self.live_cluster.close()
        self.engine.dispose()
