import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.db.models import Base
from app.main import app

from .fake_gateway import FakeGateway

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
        "KAFKA_BOOTSTRAP": "127.0.0.1:1",
        "LIVE_GATEWAY": "http://127.0.0.1:1",
        "LIVE_JOBMANAGER": "http://127.0.0.1:1",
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
def anonymous(settings: Settings, gateway: FakeGateway) -> Iterator[TestClient]:
    """The real server with a real database, and a stand-in for Flink."""
    with TestClient(app, headers={"X-Requested-With": "test"}) as client:
        services = app.state.services
        services.live._http = gateway.client()
        yield client
        with services.engine.begin() as connection:
            names = ", ".join(Base.metadata.tables)
            connection.execute(text(f"TRUNCATE {names} CASCADE"))


@pytest.fixture
def client(anonymous: TestClient) -> TestClient:
    assert anonymous.post("/api/v1/auth/sign-in", json=ADMIN).status_code == 200
    return anonymous
