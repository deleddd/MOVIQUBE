from fastapi.testclient import TestClient

from backend.main import app


def test_health(monkeypatch):
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        with monkeypatch.context() as patch:
            patch.setenv("PGPORT", "1")
            assert client.get("/health").status_code == 503


root = "/api/v1"
credentials = {"username": "owner", "password": "testing-only-123"}


def bearer(response):
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_auth():
    with TestClient(app) as c:
        assert c.get(root + "/projects").status_code == 401
        assert (
            c.post(
                root + "/auth/register", json={**credentials, "password": "abc"}
            ).status_code
            == 422
        )
        first = bearer(c.post(root + "/auth/register", json=credentials))
        assert c.post(root + "/auth/register", json=credentials).status_code == 409
        assert (
            c.post(
                root + "/auth/login", json={**credentials, "password": "incorrect-pass"}
            ).status_code
            == 401
        )
        second = bearer(c.post(root + "/auth/refresh", headers=first))
        me = root + "/users/me"
        assert c.get(me, headers=first).status_code == 401
        assert c.get(me, headers=second).json()["username"] == "owner"
        assert c.post(root + "/auth/logout", headers=second).status_code == 204
        assert c.get(me, headers=second).status_code == 401


def test_move():
    projects = root + "/projects"
    with TestClient(app) as c:
        owner = bearer(c.post(root + "/auth/register", json=credentials))
        other = bearer(
            c.post(root + "/auth/register", json={**credentials, "username": "other"})
        )
        c.headers.update(owner)
        assert c.post(projects, json={"name": "  "}).status_code == 422
        result = c.post(projects, json={"name": "Переезд"})
        assert result.status_code == 201
        path = projects + "/" + result.json()["id"]
        home = c.post(path + "/homes", json={"name": "Дом"}).json()
        rooms = root + "/homes/" + home["id"] + "/rooms"
        room = c.post(rooms, json={"name": "Кухня"}).json()
        assert room["home_id"] == home["id"]
        edit = {"version": 1, "move_date": "2027-01-02"}
        assert c.patch(path, json=edit).json()["version"] == 2
        assert c.patch(path, json=edit).status_code == 409
        c.headers.update(other)
        assert c.get(projects).json() == []
        for suffix in ("", "/rooms", "/homes"):
            assert c.get(path + suffix).status_code == 404
        for url in (path + "/homes", rooms):
            assert c.post(url, json={"name": "x"}).status_code == 404
        assert c.patch(path, json=edit).status_code == 404
        assert c.delete(path + "?version=2").status_code == 404
    with TestClient(app) as c:
        c.headers.update(bearer(c.post(root + "/auth/login", json=credentials)))
        assert c.get(path + "/rooms").json() == [room]
        assert c.get(path + "/homes").json() == [home]
        assert c.get(path).json()["move_date"] == edit["move_date"]
        assert c.delete(path + "?version=2").status_code == 204
        assert c.get(path + "/rooms").status_code == 404
        assert c.post(rooms, json={"name": "x"}).status_code == 404
        assert c.get(projects).json() == []
