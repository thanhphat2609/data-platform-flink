from fastapi.testclient import TestClient

from app.db.models import User
from app.main import app
from app.users.passwords import hash_password

URL = "/api/v1/worksheets"


def test_create_change_delete(client: TestClient) -> None:
    sheet = client.post(URL, json={"name": "Worksheet 1"}).json()
    client.patch(f"{URL}/{sheet['id']}", json={"sql": "SELECT 1"})
    client.patch(f"{URL}/{sheet['id']}", json={"name": "Totals"})
    [found] = client.get(URL).json()
    assert (found["name"], found["sql"]) == ("Totals", "SELECT 1")
    assert client.delete(f"{URL}/{sheet['id']}").status_code == 204
    assert client.get(URL).json() == []


def test_worksheets_are_private(client: TestClient) -> None:
    mine = client.post(URL, json={"name": "Mine"}).json()
    other = {"email": "other@example.com", "password": "another-password"}
    with app.state.services.sessions() as db:
        password = hash_password(other["password"])
        db.add(User(email=other["email"], name="Other", password_hash=password, role="viewer", team="Data Team"))
        db.commit()
    client.post("/api/v1/auth/sign-in", json=other)
    assert client.get(URL).json() == []
    assert client.patch(f"{URL}/{mine['id']}", json={"sql": "x"}).status_code == 404
    assert client.delete(f"{URL}/{mine['id']}").status_code == 404
