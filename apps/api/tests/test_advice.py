"""Advice about the size of a job."""

from dataclasses import replace
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.db.base import utcnow
from app.db.operations import JobSample
from app.jobs import health
from app.main import app
from app.operations.advice import Load, advise

from .conftest import make_job
from .test_deployments import deploy, until

FINE = Load(samples=1440, hours=24, read_per_second=100, waiting=50, waiting_before=50, busy=40, busiest=60)


@pytest.mark.parametrize(
    ("load", "kind", "better"),
    [
        (FINE, "fine", None),
        (replace(FINE, samples=29), "wait", None),
        (replace(FINE, waiting=9000, waiting_before=5000, busy=99), "more", 8),
        (replace(FINE, waiting=9000, waiting_before=5000, busy=10), "look", None),
        (replace(FINE, waiting=9000, waiting_before=20_000, busy=99), "fine", None),
        (replace(FINE, waiting=9000, read_per_second=0, busy=0), "look", None),
        (replace(FINE, busy=90), "more", 8),
        (replace(FINE, busy=5, busiest=10), "fewer", 1),
        (replace(FINE, busy=5, busiest=10, hours=5), "fine", None),
    ],
)
def test_rules(load: Load, kind: str, better: int | None) -> None:
    advice = advise(load, 4)
    assert (advice.kind, advice.parallelism) == (kind, better)


def test_a_job_that_is_always_busy(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "_LOOK_EVERY", 0.01)
    job = make_job(client)
    assert client.get("/api/v1/advice").json() == [], "it does not run"
    deploy(client, job, start="earliest")
    until(client, job, "running")
    assert client.get("/api/v1/advice").json()[0]["kind"] == "wait"
    with app.state.services.sessions() as db:
        numbers = {"read_per_second": 10, "written_per_second": 1, "waiting": 5000, "busy_percent": 100}
        deployment = client.get(f"/api/v1/jobs/{job['id']}").json()["deployment"]["id"]
        for minute in range(60):
            at = utcnow() - timedelta(minutes=minute)
            db.add(JobSample(deployment_id=deployment, at=at, **numbers))
        db.commit()
    [advice] = client.get("/api/v1/advice").json()
    assert (advice["kind"], advice["parallelism"], advice["better"]) == ("more", 1, 2)
