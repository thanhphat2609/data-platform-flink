import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.db.base import Base
from app.db.session import make_engine
from app.main import app

from .fake_catalog import FakeCatalog
from .fake_cluster import FakeCluster
from .fake_gateway import FakeGateway
from .fake_runner import FakeRunner

DATABASE = os.environ["DPF_TEST_DATABASE_URL"]  # scripts/test-api.sh sets it
ADMIN = {"email": "admin@example.com", "password": "a-long-password"}
ORDERS = {
    "name": "orders",
    "topic": "orders",
    "columns": [{"name": "city", "type": "STRING"}, {"name": "order_time", "type": "TIMESTAMP_LTZ(3)"}],
    "time_column": "order_time",
}


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    """What the server reads from its environment. Kafka and Flink do not answer at these addresses."""
    values = {
        "DATABASE_URL": DATABASE,
        "SECRET_KEY": "for the tests only, long enough for a key",
        "KAFKA_BOOTSTRAP": "127.0.0.1:1",
        "LIVE_GATEWAY": "http://127.0.0.1:1",
        "LIVE_JOBMANAGER": "http://127.0.0.1:1",
        "JOBS_GATEWAY": "http://127.0.0.1:1",
        "JOBS_JOBMANAGER": "http://127.0.0.1:1",
        "PYTHON_JOBMANAGER": "http://127.0.0.1:1",
        "PYTHON_RUNNER": "http://127.0.0.1:1",
        "LAKE_CATALOG": "http://catalog",
        "LAKE_SECRET": "a-secret",
        "LAKE_LOCATION": "s3://lake/tables",
        "LAKE_STORAGE": '{"storageType": "S3"}',
        "LAKE_FILES": '{"io-impl": "S3FileIO"}',
        "CHECK_SOURCES_EVERY_SECONDS": "0.05",
        "LOOK_AFTER_LAKE_EVERY_SECONDS": "0.05",
        "WATCH_EVERY_SECONDS": "0.05",
        "SAMPLE_EVERY_SECONDS": "0.05",
        "CLEAN_UP_EVERY_SECONDS": "0.05",
        "ADMIN_EMAIL": ADMIN["email"],
        "ADMIN_PASSWORD": ADMIN["password"],
        "COOKIE_SECURE": "false",
    }
    for name, value in values.items():
        monkeypatch.setenv(f"DPF_{name}", value)
    return Settings()


@pytest.fixture
def gateway() -> FakeGateway:
    return FakeGateway()


@pytest.fixture
def cluster(gateway: FakeGateway) -> FakeCluster:
    return FakeCluster(gateway)


@pytest.fixture
def runner() -> FakeRunner:
    return FakeRunner()


@pytest.fixture
def python_cluster(runner: FakeRunner) -> FakeCluster:
    return FakeCluster(runner)


@pytest.fixture
def catalog() -> FakeCatalog:
    return FakeCatalog()


@pytest.fixture
def anonymous(
    settings: Settings,
    gateway: FakeGateway,
    cluster: FakeCluster,
    runner: FakeRunner,
    python_cluster: FakeCluster,
    catalog: FakeCatalog,
) -> Iterator[TestClient]:
    """The real server with a real database, and a stand-in for Flink."""
    with TestClient(app, headers={"X-Requested-With": "test"}) as client:
        services = app.state.services
        services.live._http = services.jobs._http = gateway.client()
        services.jobs_cluster._http = cluster.client()
        services.runner._http, services.python_cluster._http = runner.client(), python_cluster.client()
        services.catalog._http = catalog.client()
        yield client
    # The server has stopped: while it runs, its loops use the same tables.
    engine = make_engine(DATABASE)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {', '.join(Base.metadata.tables)} CASCADE"))
    engine.dispose()


@pytest.fixture
def client(anonymous: TestClient) -> TestClient:
    assert anonymous.post("/api/v1/auth/sign-in", json=ADMIN).status_code == 200
    return anonymous


def add_person(client: TestClient, email: str, role: str, team: str) -> dict:
    person = {"email": email, "name": email.split("@")[0], "role": role, "team": team, "password": "another-password"}
    made = client.post("/api/v1/people", json=person)
    assert made.status_code == 201, made.text
    return made.json()


def sign_in_as(client: TestClient, email: str) -> None:
    password = ADMIN["password"] if email == ADMIN["email"] else "another-password"
    assert client.post("/api/v1/auth/sign-in", json={"email": email, "password": password}).status_code == 200


TOTALS = {"name": "totals", "topic": "totals", "columns": [{"name": "city", "type": "STRING"}], "key_columns": ["city"]}


def make_job(client: TestClient) -> dict:
    """The job "Totals", which reads "orders" and writes "totals". It is not deployed."""
    for table in (ORDERS, TOTALS):
        assert client.post("/api/v1/tables", json=table).status_code == 201
    job = client.post("/api/v1/jobs", json={"name": "Totals", "sql": "SELECT city FROM orders", "output": "totals"})
    assert job.status_code == 201, job.text
    return job.json()


CONNECTION = {
    "name": "Shop",
    "kind": "mysql",
    "host": "db.example.com",
    "port": 3306,
    "database": "shop",
    "username": "reader",
}
COLUMNS = [{"name": "id", "type": "BIGINT"}]


def connect(client: TestClient, **change: str) -> dict:
    made = client.post("/api/v1/connections", json={**CONNECTION, "password": "s3cret", **change})
    assert made.status_code == 201, made.text
    return made.json()
