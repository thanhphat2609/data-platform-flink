import pytest
from fastapi.testclient import TestClient

from .conftest import ADMIN

SIGN_IN = "/api/v1/auth/sign-in"


def test_sign_in_and_out(anonymous: TestClient) -> None:
    assert anonymous.get("/api/v1/auth/me").status_code == 401
    assert anonymous.post(SIGN_IN, json={**ADMIN, "email": "  Admin@Example.com "}).status_code == 200
    assert anonymous.get("/api/v1/auth/me").json()["email"] == ADMIN["email"]
    cookie = dict(anonymous.cookies)
    assert anonymous.post("/api/v1/auth/sign-out").status_code == 204
    assert anonymous.get("/api/v1/auth/me", cookies=cookie).status_code == 401, "the old cookie must be dead"


@pytest.mark.parametrize("body", [{**ADMIN, "password": "wrong"}, {**ADMIN, "email": "nobody@example.com"}])
def test_a_wrong_password_and_an_unknown_email_look_the_same(anonymous: TestClient, body: dict) -> None:
    answer = anonymous.post(SIGN_IN, json=body)
    assert (answer.status_code, answer.json()["detail"]) == (401, "Email or password is wrong")


def test_every_route_needs_a_person(anonymous: TestClient) -> None:
    paths = anonymous.get("/api/openapi.json").json()["paths"]
    free = {SIGN_IN, "/api/v1/auth/sign-out", "/api/v1/health"}
    for path, methods in paths.items():
        for method in set(methods) if path not in free else ():
            answer = anonymous.request(method, path.replace("{", "").replace("}", ""))
            assert answer.status_code == 401, f"{method} {path}"


def test_another_site_cannot_write_with_the_cookie(client: TestClient) -> None:
    del client.headers["X-Requested-With"]
    assert client.get("/api/v1/worksheets").status_code == 200
    assert client.post("/api/v1/worksheets", json={"name": "a"}).status_code == 403
