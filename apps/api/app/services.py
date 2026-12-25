"""Everything the server needs to run, built once from the settings."""

from sqlalchemy.orm import Session, sessionmaker

from .batch.runner import BatchRunner
from .config import Settings
from .connections.secrets import Secrets
from .db.session import make_engine, session_factory
from .flink.gateway import Gateway
from .flink.jobmanager import JobManager
from .flink.runner import Runner
from .ingestion.sources import Sources
from .ingestion.watcher import SourceWatcher
from .jobs.cleanup import Cleanup
from .jobs.deployer import Deployer
from .jobs.engines import Engines, PythonEngine, SqlEngine
from .jobs.statements import JOBS, PYTHON
from .jobs.watcher import Watcher
from .lake.catalog import Catalog
from .lake.options import Lake
from .loop import Loop
from .maintenance.keeper import Keeper
from .maintenance.planner import Planner
from .operations.alerts import Alerts
from .operations.sampler import Sampler
from .queries.runner import QueryRunner
from .tables.ddl import Ddl
from .tables.topics import Topics
from .trials.tester import Tester
from .users.attempts import Attempts


class Services:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = make_engine(settings.database_url)
        self.sessions: sessionmaker[Session] = session_factory(self.engine)
        self.live = Gateway(settings.live_gateway)
        self.live_cluster = JobManager(settings.live_jobmanager)
        self.jobs = Gateway(settings.jobs_gateway)
        self.jobs_cluster = JobManager(settings.jobs_jobmanager)
        self.runner = Runner(settings.python_runner)
        self.python_cluster = JobManager(settings.python_jobmanager)
        self.engines = Engines(SqlEngine(self.jobs, self.jobs_cluster), PythonEngine(self.runner, self.python_cluster))
        self.topics = Topics(settings.kafka_bootstrap)
        self.secrets = Secrets(settings.secret_key)
        self.catalog = Catalog(
            settings.lake_catalog, settings.lake_secret, settings.lake_location, settings.lake_storage
        )
        lake = Lake(settings.lake_catalog, settings.lake_secret, settings.lake_files)
        self.ddl = Ddl(settings.kafka_bootstrap, self.secrets, lake)
        self.queries = QueryRunner(self.live, self.sessions, settings)
        self.deployer = Deployer(self.engines, self.ddl, self.sessions, settings)
        patience = settings.alert_after_restarting_seconds
        self.batch = BatchRunner(self.engines, self.ddl, self.sessions, settings)
        self.tester = Tester(self.engines, self.ddl, self.topics, self.sessions, settings)
        self.alerts = Alerts(self.sessions, self.secrets, settings.public_url)
        self.attempts = Attempts()
        self.sources = Sources(self.live, self.topics, self.secrets)
        source_watcher = SourceWatcher(self.sources, self.sessions, self.deployer)
        planner = Planner(self.catalog, self.sessions, settings)
        keeper = Keeper(self.runner, self.python_cluster, self.catalog, lake, self.sessions, settings)
        cleanup = Cleanup(self.jobs_cluster, self.sessions, settings.states_to_keep)
        self._loops = [
            Loop(self.batch.look, settings.watch_every_seconds),
            Loop(self.alerts.send_new, settings.watch_every_seconds),
            Loop(self.tester.look, settings.watch_every_seconds),
            Loop(cleanup.look, settings.clean_up_every_seconds),
            Loop(source_watcher.look, settings.check_sources_every_seconds),
            Loop(planner.look, settings.look_after_lake_every_seconds),
            Loop(keeper.look, settings.watch_every_seconds),
        ]
        self.watchers: dict[str, Watcher] = {}
        for name, cluster in ((JOBS, self.jobs_cluster), (PYTHON, self.python_cluster)):
            self.watchers[name] = Watcher(name, cluster, self.sessions, self.deployer, patience)
            sampler = Sampler(name, cluster, self.sessions)
            self._loops.append(Loop(self.watchers[name].look, settings.watch_every_seconds))
            self._loops.append(Loop(sampler.look, settings.sample_every_seconds))

    def start(self) -> None:
        for loop in self._loops:
            loop.start()

    async def close(self) -> None:
        for loop in self._loops:
            await loop.close()
        await self.deployer.close()
        await self.tester.close()
        await self.queries.close()
        await self.alerts.close()
        clusters = (self.live, self.live_cluster, self.jobs, self.jobs_cluster, self.runner, self.python_cluster)
        for client in (*clusters, self.catalog):
            await client.close()
        self.engine.dispose()
