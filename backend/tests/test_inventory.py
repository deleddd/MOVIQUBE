from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import app


def account(client, name):
    token = client.post(
        "/api/v1/auth/register", json={"username": name, "password": "test-password"}
    ).json()["access_token"]
    return {"Authorization": "Bearer " + token}


def setup_project(c):
    base = "/api/v1/projects"
    project = base + "/" + c.post(base, json={"name": "Переезд"}).json()["id"]
    home = c.post(project + "/homes", json={"name": "Дом"}).json()["id"]
    room = c.post(f"/api/v1/homes/{home}/rooms", json={"name": "Кухня"}).json()["id"]
    return project, room


@pytest.fixture
def catalog():
    with TestClient(app) as c:
        c.headers.update(account(c, "owner"))
        project, room = setup_project(c)
        data = {
            "name": "Чайник",
            "room_id": room,
            "category": "Техника",
            "brand": "ABC",
            "model": "X-1",
        }
        response = c.post(project + "/items", json=data)
        assert response.status_code == 201
        yield c, project, room, "/api/v1/items/" + response.json()["id"]


def test_persistence_search_and_history(catalog):
    c, project, room, path = catalog
    url = project + "/items"
    with TestClient(app, headers=dict(c.headers)) as restarted:
        item = restarted.get(path).json()
        assert item["name"] == "Чайник"
        assert restarted.post(url, json={"name": "Стол"}).status_code == 201
        for term in ["ЧАЙ", "кухня", "abc", "X-1", "техника"]:
            assert restarted.get(url, params={"q": term}).json() == [item]
        for params in [{"q": "%"}, {"offset": 2}, {"category": "Книги"}]:
            assert restarted.get(url, params=params).json() == []
        assert restarted.get(
            url, params={"room_id": room, "category": "техника"}
        ).json() == [item]
    edit = {"version": 1, "quantity": 3, "room_id": None}
    changed = c.patch(path, json=edit).json()
    assert changed["version"] == 2 and changed["room_id"] is None
    assert changed["quantity"] == 3 and changed["brand"] == "ABC"
    conflict = c.patch(path, json=edit)
    assert conflict.status_code == 409 and conflict.json()["detail"] == changed
    assert c.delete(path + "?version=1").status_code == 409
    assert c.delete(path + "?version=2").status_code == 204
    assert c.get(path).status_code == 404
    assert c.get(url, params={"q": "чай"}).json() == []
    with connect() as db:
        snapshots = [
            r["snapshot"]
            for r in db.execute(
                "SELECT snapshot FROM item_history WHERE item_id=%s ORDER BY version",
                (item["id"],),
            )
        ]
        assert len(snapshots) == 3

        # JSONB omits trailing zeros in fractional seconds. Compare exact instants.
        def normalize(row):
            return {
                k: datetime.fromisoformat(v) if k.endswith("_at") and v else v
                for k, v in row.items()
            }

        assert normalize(snapshots[0]) == normalize(item)
        assert normalize(snapshots[1]) == normalize(changed)
        assert snapshots[2]["version"] == 3
        assert snapshots[-1]["deleted_at"] is not None


def test_scope_and_archive(catalog):
    c, project, room, path = catalog
    _, wrong = setup_project(c)
    assert c.patch(path, json={"version": 1, "room_id": wrong}).status_code == 404
    assert (
        c.post(project + "/items", json={"name": "X", "room_id": wrong}).status_code
        == 404
    )
    other = account(c, "other")
    assert c.get(path, headers=other).status_code == 404
    assert c.get(project + "/items", headers=other).status_code == 404
    assert (
        c.post(project + "/items", headers=other, json={"name": "Y"}).status_code == 404
    )
    assert (
        c.patch(path, headers=other, json={"version": 1, "name": "Z"}).status_code
        == 404
    )
    assert c.delete(path + "?version=1", headers=other).status_code == 404
    assert c.get(path).json()["room_id"] == room
    assert c.delete(project + "?version=1").status_code == 204
    assert c.get(path).status_code == 404
    assert c.patch(path, json={"version": 1, "quantity": 2}).status_code == 404


def test_invalid(catalog):
    changes: dict
    c, project, _, path = catalog
    invalid: list[dict] = [
        {"name": " "},
        {"quantity": 0},
        {"quantity": True},
        {"decision": "SELL"},
        {"notes": "\x00"},
    ]
    for changes in invalid:
        assert (
            c.post(project + "/items", json={"name": "A", **changes}).status_code == 422
        )
        assert c.patch(path, json={"version": 1, **changes}).status_code == 422
    for changes in [{}, {"name": None}, {"quantity": None}]:
        assert c.patch(path, json={"version": 1, **changes}).status_code == 422


@pytest.mark.parametrize(
    "kind,first,second,last",
    [
        ("SELL", "DRAFT", "PUBLISHED", "SOLD"),
        ("DONATE", "PENDING", "ARRANGED", "DONATED"),
        ("DISCARD", "PENDING", "ARRANGED", "DISPOSED"),
    ],
)
def test_workflow(catalog, kind, first, second, last):
    c, _, _, path = catalog
    choice = path + "/decision"
    workflow = path + "/actions"
    other = account(c, "other")
    data = {"version": 1, "confirmed": True, "decision": kind, "reason": "Выбор"}
    assert c.post(choice, json=data, headers=other).status_code == 404
    assert c.post(choice, json={**data, "confirmed": False}).status_code == 409
    assert c.post(choice, json=data).json()["eligible_for_packing"] is False
    assert c.get(workflow, headers=other).status_code == 404
    assert c.get(workflow).json()["active"]["status"] == first
    advance = {"confirmed": True, "version": 2, "status": second}
    assert c.post(workflow, json=advance).status_code == 422
    advance.update(details="test", scheduled_on="2027-01-02")
    assert c.post(workflow, json=advance, headers=other).status_code == 404
    assert c.post(workflow, json={**advance, "status": last}).status_code == 409
    assert c.post(workflow, json={**advance, "confirmed": False}).status_code == 409
    assert c.post(workflow, json=advance).status_code == 200
    assert c.post(workflow, json=advance).status_code == 409
    final = {"confirmed": True, "version": 3, "status": last}
    assert c.post(workflow, json={**final, "confirmed": False}).status_code == 409
    assert c.post(workflow, json=final).json()["version"] == 4
    assert c.delete(path + "?version=4").status_code == 409
    assert c.patch(path, json={"version": 4, "quantity": 2}).status_code == 409
    assert (
        c.post(choice, json={**data, "version": 4, "decision": "KEEP"}).status_code
        == 409
    )
    history = c.get(workflow).json()
    assert history["active"]["status"] == last
    assert [e["version"] for e in history["events"]] == [4, 3, 2]
    assert history["active"]["details"] == "test"


def test_archive(catalog):
    c, _, _, path = catalog
    data = {"version": 1, "confirmed": True, "decision": "SELL", "reason": "Выбор"}
    assert c.post(path + "/decision", json=data).status_code == 200
    data.update(version=2, decision="KEEP")
    assert c.post(path + "/decision", json=data).json()["eligible_for_packing"]
    history = c.get(path + "/actions").json()
    assert history["active"] is None
    assert history["events"][1]["action_snapshot"]["listing_status"] == "DRAFT"
    assert history["events"][0]["old_decision"] == "SELL"


def test_boxes(catalog):
    c, project, room, path = catalog
    other = account(c, "other")
    collection = project + "/boxes"
    _, foreign = setup_project(c)
    assert c.post(collection, json={"destination_room_id": foreign}).status_code == 404
    first = c.post(collection, json={}).json()
    second = c.post(collection, json={"destination_room_id": room}).json()
    assert first["code"] == "BOX-001" and second["code"] == "BOX-002"
    a = "/api/v1/boxes/" + first["id"]
    b = "/api/v1/boxes/" + second["id"]
    for url in (a, b, b + "/qr", collection):
        assert c.get(url, headers=other).status_code == 404
    qr = c.get(b + "/qr").json()
    assert qr["link"] == "http://testserver/#box=" + second["id"]
    item_id = path.split("/")[-1]
    add = {"item_id": item_id, "item_version": 1, "version": 1}
    assert c.post(a + "/items", json=add).status_code == 409
    decision = {"version": 1, "decision": "KEEP", "reason": "test", "confirmed": True}
    assert c.post(path + "/decision", json=decision).status_code == 200
    add.update(item_version=2)
    assert c.post(a + "/items", json=add, headers=other).status_code == 404
    assert c.post(a + "/items", json=add).json()["status"] == "IN_PROGRESS"
    assert c.delete(a + "?version=2").status_code == 409
    assert c.patch(path, json={"name": "changed", "version": 3}).status_code == 409
    assert (
        c.post(
            path + "/decision", json={**decision, "version": 3, "decision": "SELL"}
        ).status_code
        == 409
    )
    add.update(item_version=3)
    assert c.post(b + "/items", json=add).status_code == 409
    assert (
        c.post(
            b + "/items", json={**add, "from_box_id": first["id"], "from_version": 1}
        ).status_code
        == 409
    )
    assert c.get(a).json()["items"][0]["id"] == item_id
    assert (
        c.post(
            b + "/items", json={**add, "from_box_id": first["id"], "from_version": 2}
        ).status_code
        == 200
    )
    assert c.get(a).json()["status"] == "EMPTY"
    assert c.get(b + "/qr").json() == qr
    assert c.delete(a + "?version=3").status_code == 204
    assert c.get(a).status_code == 404
    assert c.patch(b, json={"version": 2, "fragile": True}).json()["fragile"]
    for version, status in enumerate(["PACKED", "LOADED", "DELIVERED", "UNPACKED"], 3):
        event = {"version": version, "status": status, "confirmed": True}
        assert (
            c.post(b + "/events", json={**event, "confirmed": False}).status_code == 409
        )
        assert (
            c.post(
                b + "/events",
                json={**event, "status": "PACKED" if version > 3 else "LOADED"},
            ).status_code
            == 409
        )
        assert c.post(b + "/events", json=event).json()["status"] == status
        assert c.post(b + "/events", json=event).status_code == 409
        assert c.get(path).json()["packing_status"] == status
        assert (
            c.delete(
                b + "/items/" + item_id + "?version=" + str(version + 1)
            ).status_code
            == 409
        )
    assert c.get(b).json()["items"] == []
    with connect() as db:
        assert (
            db.execute(
                "SELECT count(*) n FROM box_items WHERE removed_at IS NOT NULL"
            ).fetchone()["n"]
            == 2
        )


def test_partial_unpack(catalog):
    c, project, room, first = catalog
    second = (
        "/api/v1/items/"
        + c.post(project + "/items", json={"name": "Стул"}).json()["id"]
    )
    box = "/api/v1/boxes/" + c.post(project + "/boxes", json={}).json()["id"]
    for version, path in enumerate((first, second), 1):
        choice = c.post(
            path + "/decision",
            json={
                "version": 1,
                "confirmed": True,
                "decision": "KEEP",
                "reason": "Переезд",
            },
        ).json()
        assert (
            c.post(
                box + "/items",
                json={"version": version, "item_version": 2, "item_id": choice["id"]},
            ).status_code
            == 200
        )
    unpack = box + "/items/" + first.split("/")[-1] + "/unpack"
    assert (
        c.post(
            unpack, json={"version": 3, "confirmed": True, "room_id": room}
        ).status_code
        == 409
    )
    for version, status in enumerate(("PACKED", "LOADED", "DELIVERED"), 3):
        assert (
            c.post(
                box + "/events",
                json={"version": version, "confirmed": True, "status": status},
            ).status_code
            == 200
        )
    assert (
        c.post(unpack, json={"version": 6, "confirmed": True, "room_id": None}).json()[
            "status"
        ]
        == "DELIVERED"
    )
    assert c.get(first).json()["room_id"] is None
    assert c.get(first).json()["packing_status"] == "UNPACKED"
    assert c.get(box).json()["items"] == [c.get(second).json()]
    assert (
        c.post(
            box + "/items/" + second.split("/")[-1] + "/unpack",
            json={"version": 7, "confirmed": True, "room_id": room},
        ).json()["status"]
        == "UNPACKED"
    )
    assert c.get(second).json()["room_id"] == room


def test_planning(catalog):
    c, project, _, item = catalog
    other = account(c, "guest")
    url = project + "/tasks"
    panel = project + "/dashboard"
    assert c.get(panel).json()["next_action"] == {
        "type": "sort",
        "target_id": item.split("/")[-1],
    }
    for route in [panel, project + "/move-plan", project + "/next-action"]:
        assert c.get(route, headers=other).status_code == 404
    assert c.post(url, headers=other, json={"title": "Test"}).status_code == 404
    assert c.post(url, json={"title": " "}).status_code == 422
    a = c.post(url, json={"title": "Разобрать шкаф", "due_date": "2020-05-04"}).json()
    b = c.post(
        url,
        json={"title": "Отдать шкаф", "due_date": "2020-05-01", "depends_on": a["id"]},
    ).json()
    other_project, _ = setup_project(c)
    assert (
        c.post(
            other_project + "/tasks", json={"title": "X", "depends_on": a["id"]}
        ).status_code
        == 404
    )
    state = c.get(panel).json()
    assert state["next_action"] == {"type": "task", "target_id": a["id"]}
    assert state["tasks"][0]["blocked"] and state["tasks"][0]["overdue"]
    first = "/api/v1/tasks/" + a["id"]
    second = "/api/v1/tasks/" + b["id"]
    done = {"version": 1, "done": True}
    assert c.patch(first, json=done, headers=other).status_code == 404
    assert c.patch(first, json={"version": 1, "depends_on": b["id"]}).status_code == 409
    assert c.patch(second, json=done).status_code == 409
    assert c.delete(first + "?version=1").status_code == 409
    assert c.patch(first, json=done).json()["completed_at"]
    assert c.patch(first, json=done).status_code == 409
    assert c.get(project + "/next-action").json()["target_id"] == b["id"]
    assert c.patch(second, json=done).status_code == 200
    assert c.patch(first, json={"version": 2, "done": False}).status_code == 409
    assert c.get(panel).json()["progress"]["done"] == 2
    assert c.delete(second + "?version=2").status_code == 204
    assert (
        c.patch(
            first, json={"version": 2, "done": False, "title": "Шкаф", "due_date": None}
        ).status_code
        == 200
    )
    assert c.get(panel).json()["next_action"]["type"] == "sort"
    with connect() as db:
        assert db.execute("SELECT count(*) n FROM task_history").fetchone()["n"] == 6


def test_inspections(catalog):
    c, project, room, _ = catalog
    _, wrong = setup_project(c)
    assert (
        c.patch(project, json={"version": 1, "move_date": "2027-05-01"}).status_code
        == 200
    )
    path = project + "/inspections"
    assert c.post(path, json={"room_ids": [room, wrong]}).status_code == 404
    assert c.get(project + "/move-plan").json() == []
    payload = {"room_ids": [room, room]}
    checklist = c.post(path, json=payload).json()
    assert len(checklist) == 1 and checklist[0]["due_date"] == "2027-05-01"
    assert c.post(path, json=payload).json() == []
    assert c.get(project + "/move-plan").json()[0]["inspection_room_id"] == room


def test_resumable_scan(catalog):
    import hashlib
    from io import BytesIO

    from PIL import Image

    from backend.scanning import CHUNK
    from backend.worker import work_once

    c, project, room, _ = catalog
    other = account(c, "guest")
    create = "/api/v1/rooms/" + room + "/sessions"
    assert c.post(create, headers=other).status_code == 404
    session = "/api/v1/sessions/" + c.post(create).json()["id"]
    assert c.get(session, headers=other).status_code == 404
    assert c.get(session + "/proposals", headers=other).status_code == 404
    buf = BytesIO()
    Image.new("RGB", (650, 650)).save(buf, format="PNG", compress_level=0)
    data = buf.getvalue()
    meta = {
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "kind": "photo",
    }
    path = session + "/media"
    assert c.post(path, json=meta, headers=other).status_code == 404
    media = c.post(path, json=meta).json()
    upload = path + "/" + media["id"]
    assert c.put(upload + "?offset=0", content=data).status_code == 413
    assert c.put(upload + "?offset=1", content=data[:CHUNK]).status_code == 409
    for _ in range(2):
        assert (
            c.put(upload + "?offset=0", content=data[:CHUNK]).json()["received"]
            == CHUNK
        )
    assert c.patch(session + "?paused=true").json()["paused"]
    tail = upload + "?offset=" + str(CHUNK)
    assert c.put(tail, content=data[CHUNK:]).status_code == 409
    assert not c.patch(session + "?paused=false").json()["paused"]
    assert c.post(path, json=meta).json()["received"] == CHUNK
    assert c.put(tail, headers=other, content=data[CHUNK:]).status_code == 404
    assert c.put(tail, content=data[CHUNK:]).json()["state"] == "queued"
    assert work_once()
    assert not work_once()
    result = c.get(session).json()["media"][0]
    assert (
        result["state"] == "completed" and result["frames"] == 1 and result["warnings"]
    )
    assert c.post(upload + "/retry").status_code == 409
    with connect() as db:
        assert db.execute("SELECT sum(length(payload)) n FROM media_chunks").fetchone()[
            "n"
        ] == len(data)
    assert len(c.get(project + "/items").json()) == 1


def test_review_and_failure(catalog):
    import hashlib

    from backend.worker import work_once

    c, project, room, item = catalog
    other = account(c, "guest")
    session = (
        "/api/v1/sessions/" + c.post("/api/v1/rooms/" + room + "/sessions").json()["id"]
    )
    path = session + "/media"
    data = b"not an image"
    meta = {
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "kind": "photo",
    }
    mid = c.post(path, json=meta).json()["id"]
    assert c.put(path + "/" + mid + "?offset=0", content=data).status_code == 200
    assert work_once()
    assert c.get(session).json()["media"][0]["state"] == "failed"
    assert c.post(path + "/" + mid + "/retry").json()["state"] == "queued"
    assert work_once()
    with connect() as db:
        db.execute("UPDATE media SET state='completed' WHERE id=%s", (mid,))
        db.execute(
            """INSERT INTO proposals(media_id,name,score,rect,time_ms,crop)
            SELECT %s,'test',0.35,'{0,0,1,1}',n,'' FROM generate_series(1,3) n""",
            (mid,),
        )
    assert c.get(project + "/next-action").json()["type"] == "review_scan"
    urls = [
        session + "/review/" + p["id"] for p in c.get(session + "/proposals").json()
    ]
    assert len(c.get(project + "/items").json()) == 1
    _, wrong = setup_project(c)
    entries = [{"name": "X", "quantity": 2}, {"name": "Y", "room_id": wrong}]
    payload = {"action": "confirm", "entries": entries}
    assert c.post(urls[0], json=payload, headers=other).status_code == 404
    assert c.post(urls[0], json=payload).status_code == 404
    assert len(c.get(project + "/items").json()) == 1
    entries[1]["room_id"] = room
    assert len(c.post(urls[0], json=payload).json()["item_ids"]) == 2
    assert c.post(urls[0], json=payload).status_code == 409
    assert (
        c.post(
            urls[1], json={"action": "link", "item_id": item.split("/")[-1]}
        ).status_code
        == 200
    )
    assert c.post(urls[2], json={"action": "reject"}).status_code == 200
    assert len(c.get(project + "/items").json()) == 3


def test_listing(catalog):
    c, _, _, path = catalog
    other = account(c, "guest")
    draft = {"version": 2, "text": "Продаю чайник"}
    assert c.patch(path + "/listing", json={**draft, "version": 1}).status_code == 409
    decision = {"version": 1, "decision": "SELL", "confirmed": True, "reason": "test"}
    assert c.post(path + "/decision", json=decision).status_code == 200
    assert c.patch(path + "/listing", json=draft, headers=other).status_code == 404
    assert c.patch(path + "/listing", json=draft).status_code == 200
    assert c.patch(path + "/listing", json=draft).status_code == 409
    active = c.get(path + "/actions").json()["active"]
    assert active["listing_text"] == draft["text"] and active["status"] == "DRAFT"


def test_project_assistant(catalog, monkeypatch):
    import httpx

    c, project, _, path = catalog
    chat = project + "/assistant"
    other = account(c, "guest")
    calls = []

    def offline(url, **kwargs):
        calls.append(url)
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "post", offline)
    question = {"question": "Где мой чайник?"}
    assert c.post(chat, json=question, headers=other).status_code == 404
    assert "Кухня" in c.post(chat, json=question).json()["text"]
    assert "нет" in c.post(chat, json={"question": "Где компьютер?"}).json()["text"]
    assert (
        "каталоге: 1" in c.post(chat, json={"question": "Мой прогресс"}).json()["text"]
    )
    assert c.patch(path, json={"version": 1, "room_id": None}).status_code == 200
    assert "место неизвестно" in c.post(chat, json=question).json()["text"]
    assert (
        "на ребро"
        in c.post(chat, json={"question": "Как упаковать посуду?"}).json()["text"]
    )
    assert (
        "ключи"
        in c.post(chat, json={"question": "Что взять в первый день?"}).json()["text"]
    )
    assert not calls
    assert c.post(chat, json={"question": "Как упаковать книги?"}).status_code == 502
    assert len(calls) == 1 and calls[0].endswith("/v1/chat/completions")
    assert c.post(chat, json={"question": "  "}).status_code == 422


def test_paid_consent(catalog, monkeypatch):
    import httpx

    c, project, _, path = catalog
    chat = project + "/assistant"
    owner = c.get("/api/v1/users/me").json()["id"]
    calls = []

    def reply(url, **kwargs):
        calls.append((url, kwargs["json"]))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": "Ответ"}],
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx, "post", reply)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("MOVIQUBE_AI_USER_ID", "")
    data = {
        "provider": "gpt",
        "question": "Как переехать?",
        "paid_consent": True,
        "previous": "secret",
    }
    assert c.post(chat, json=data).status_code == 403
    monkeypatch.setenv("MOVIQUBE_AI_USER_ID", owner)
    assert c.post(chat, json={**data, "paid_consent": False}).status_code == 403
    assert not calls
    assert c.post(chat, json=data).json()["text"] == "Ответ"
    url, body = calls[0]
    assert url == "https://api.openai.com/v1/responses"
    assert body["input"] == data["question"] and body["store"] is False
    assert body["model"] == "gpt-6.3-astra"
    assert (
        c.post(
            path + "/decision",
            json={
                "decision": "SELL",
                "confirmed": True,
                "version": 1,
                "reason": "test",
            },
        ).status_code
        == 200
    )
    assert (
        c.post(
            path + "/assistant",
            json={"version": 2, "provider": "gpt", "paid_consent": True},
        ).status_code
        == 200
    )
    assert "Чайник" in calls[1][1]["input"] and "Кухня" not in calls[1][1]["input"]
    assert c.get(path + "/actions").json()["active"]["listing_text"] is None
