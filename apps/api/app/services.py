"""Everything the server needs to run, built once from the settings."""

from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .db.session import make_engine, session_factory
from .flink.gateway import Gateway
from .flink.jobmanager import JobManager
from .jobs.deployer import Deployer
from .jobs.watcher import Watcher
from .queries.runner import QueryRunner
from .tables.topics import Topics


class Services:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = make_engine(settings.database_url)
        self.sessions: sessionmaker[Session] = session_factory(self.engine)
        self.live = Gateway(settings.live_gateway)
        self.live_cluster = JobManager(settings.live_jobmanager)
        self.jobs = Gateway(settings.jobs_gateway)
        self.jobs_cluster = JobManager(settings.jobs_jobmanager)
        self.topics = Topics(settings.kafka_bootstrap)
        self.queries = QueryRunner(self.live, self.sessions, settings)
        self.deployer = Deployer(self.jobs, self.jobs_cluster, self.sessions, settings)
        self.watcher = Watcher(self.jobs_cluster, self.sessions, self.deployer, settings.watch_every_seconds)

    async def close(self) -> None:
        await self.watcher.close()
        await self.deployer.close()
        await self.queries.close()
        for client in (self.live, self.live_cluster, self.jobs, self.jobs_cluster):
            await client.close()
        self.engine.dispose()
