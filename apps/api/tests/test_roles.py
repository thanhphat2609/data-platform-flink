"""Who may do what: roles, teams, people, passwords."""

import re

import pytest
from fastapi.testclient import TestClient

from app.main import app

from .conftest import ADMIN, ORDERS, TOTALS, add_person, connect, make_job, sign_in_as

API = "/api/v1"
VIEWER_MAY = {"/auth/", "/worksheets", "/queries"}  # besides looking
ADMIN_ONLY = {"/people", "/reviews", "/audit", "/alert-channels"}


@pytest.fixture
def people(client: TestClient) -> TestClient:
    add_person(client, "viewer@example.com", "viewer", "Sales")
    add_person(client, "sales@example.com", "editor", "Sales")
    add_person(client, "food@example.com", "editor", "Food")
    return client


def _routes() -> list[tuple[str, str]]:
    paths = app.openapi()["paths"]
    return [(method.upper(), path.removeprefix(API)) for path, methods in paths.items() for method in methods]


@pytest.mark.parametrize("role", ["viewer", "editor"])
def test_every_route_knows_the_role(people: TestClient, role: str) -> None:
    """A new route that changes something is refused to a viewer, or this test fails."""
    sign_in_as(people, "viewer@example.com" if role == "viewer" else "sales@example.com")
    for method, path in _routes():
        if path == "/auth/sign-out":
            continue
        answer = people.request(method, API + re.sub(r"{\w+}", "none", path)).status_code
        admin_only = path.startswith(tuple(ADMIN_ONLY)) or (path.startswith("/connections") and method != "GET")
        looking = method == "GET" and not path.startswith("/connections/")
        allowed = not admin_only and (role == "editor" or looking or path.startswith(tuple(VIEWER_MAY)))
        assert (answer != 403) == allowed, f"{role} {method} {path}: {answer}"


def test_only_the_own_team_changes_a_thing(people: TestClient) -> None:
    sign_in_as(people, "sales@example.com")
    job = make_job(people)
    table = people.get(f"{API}/tables").json()[0]
    assert job["team"] == table["team"] == "Sales"
    tasks = [{"name": "one", "sql": "SELECT city FROM orders", "output": "totals"}]
    batch = people.post(f"{API}/batch-jobs", json={"name": "Nightly", "tasks": tasks}).json()

    sign_in_as(people, "food@example.com")
    version = {"sql": "SELECT 1", "output": "totals"}
    for method, path, body in [
        ("DELETE", f"/jobs/{job['id']}", None),
        ("POST", f"/jobs/{job['id']}/versions", version),
        ("POST", f"/jobs/{job['id']}/deploy", {"version": 1}),
        ("POST", f"/jobs/{job['id']}/stop", None),
        ("PUT", f"/tables/{table['id']}", ORDERS),
        ("DELETE", f"/tables/{table['id']}", None),
        ("PUT", f"/batch-jobs/{batch['id']}", {"name": "Nightly", "tasks": tasks}),
        ("POST", f"/batch-jobs/{batch['id']}/pause", {"paused": True}),
        ("POST", f"/batch-jobs/{batch['id']}/runs", {}),
        ("DELETE", f"/batch-jobs/{batch['id']}", None),
        ("POST", "/jobs", {**version, "name": "Mine"}),  # it would write into a table of the other team
        ("POST", "/batch-jobs", {"name": "Mine", "tasks": tasks}),
    ]:
        answer = people.request(method, API + path, json=body)
        assert answer.status_code == 403, f"{method} {path}"
        assert "belongs to the team Sales" in answer.json()["detail"]
    assert people.get(f"{API}/jobs/{job['id']}").status_code == 200, "looking is free"

    sign_in_as(people, ADMIN["email"])
    assert people.delete(f"{API}/jobs/{job['id']}").status_code == 204


def test_an_editor_uses_a_connection_but_cannot_change_it(people: TestClient) -> None:
    shop = connect(people)
    sign_in_as(people, "sales@example.com")
    table = {**TOTALS, "topic": None, "connection_id": shop["id"], "database_table": "totals"}
    assert people.post(f"{API}/tables", json=table).status_code == 201
    assert people.delete(f"{API}/connections/{shop['id']}").status_code == 403


def test_a_deleted_person_is_signed_out_and_the_work_stays(people: TestClient) -> None:
    sales = next(one for one in people.get(f"{API}/people").json() if one["email"] == "sales@example.com")
    sign_in_as(people, "sales@example.com")
    job = make_job(people)
    cookie = dict(people.cookies)
    sign_in_as(people, ADMIN["email"])
    assert people.delete(f"{API}/people/{sales['id']}").status_code == 204
    assert people.get(f"{API}/jobs/{job['id']}").json()["created_by"] == "sales@example.com"
    people.cookies.clear()
    assert people.get(f"{API}/auth/me", cookies=cookie).status_code == 401


def test_there_is_always_an_admin(client: TestClient) -> None:
    me = client.get(f"{API}/auth/me").json()
    change = {"name": "New name", "role": "admin", "team": "Data Team"}
    assert client.put(f"{API}/people/{me['id']}", json=change).json()["name"] == "New name"
    assert client.put(f"{API}/people/{me['id']}", json={**change, "role": "viewer"}).status_code == 409
    assert client.delete(f"{API}/people/{me['id']}").status_code == 409


@pytest.mark.parametrize(
    "wrong",
    [{"email": "nobody"}, {"email": "ADMIN@example.com "}, {"password": "short"}, {"role": "king"}, {"team": ""}],
)
def test_wrong_people_are_refused(client: TestClient, wrong: dict) -> None:
    person = {"email": "a@example.com", "name": "A", "role": "viewer", "team": "Sales", "password": "another-password"}
    assert client.post(f"{API}/people", json={**person, **wrong}).status_code in (409, 422)
    assert len(client.get(f"{API}/people").json()) == 1


def test_a_new_password_signs_out_the_other_browsers(client: TestClient) -> None:
    other_browser = dict(client.cookies)
    sign_in_as(client, ADMIN["email"])
    url, new = f"{API}/auth/password", "a-new-long-password"
    assert client.post(url, json={"old": "wrong", "new": new}).status_code == 422
    assert client.post(url, json={"old": ADMIN["password"], "new": "short"}).status_code == 422
    assert client.post(url, json={"old": ADMIN["password"], "new": new}).status_code == 204
    assert client.get(f"{API}/auth/me").status_code == 200
    client.cookies.clear()
    assert client.get(f"{API}/auth/me", cookies=other_browser).status_code == 401


def test_guessing_a_password_is_slowed_down(anonymous: TestClient) -> None:
    wrong = {**ADMIN, "password": "wrong"}
    answers = [anonymous.post(f"{API}/auth/sign-in", json=wrong).status_code for _ in range(11)]
    assert answers == [401] * 10 + [429]
    assert anonymous.post(f"{API}/auth/sign-in", json=ADMIN).status_code == 429, "also for the right one"
    other = {"email": "other@example.com", "password": "wrong"}
    assert anonymous.post(f"{API}/auth/sign-in", json=other).status_code == 401
