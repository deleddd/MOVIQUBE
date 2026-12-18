from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .auth import User
from .database import Db
from .inventory import Quantity, record, validate_room
from .projects import Name, Offset, owned

router = APIRouter(tags=["Scanning"])
CHUNK = 1024 * 1024


class Upload(BaseModel):
    kind: Literal["photo", "video"]
    size: int = Field(ge=1, le=64 * CHUNK)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Name
    quantity: Quantity = 1
    room_id: UUID | None = None


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["confirm", "reject", "link"]
    entries: list[Entry] = Field(default_factory=list, max_length=20)
    item_id: UUID | None = None


def session(db, user, sid):
    row = db.execute(
        """SELECT c.*,p.id AS project_id FROM captures c JOIN rooms r ON c.room_id=r.id
        JOIN homes h ON r.home_id=h.id JOIN projects p ON h.project_id=p.id
        WHERE c.id=%s AND p.owner_id=%s AND p.deleted_at IS NULL FOR UPDATE OF c FOR SHARE OF p""",
        (sid, user),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Session unavailable")
    return row


@router.post("/rooms/{room_id}/sessions", status_code=201)
def start(room_id: UUID, user: User, db: Db):
    room = db.execute(
        """SELECT h.project_id FROM rooms r JOIN homes h ON r.home_id=h.id WHERE r.id=%s""",
        (room_id,),
    ).fetchone()
    if not room:
        raise HTTPException(404, "Room unavailable")
    owned(db, user, room["project_id"])
    return db.execute(
        "INSERT INTO captures(room_id) VALUES (%s) RETURNING *", (room_id,)
    ).fetchone()


@router.get("/projects/{project_id}/sessions")
def listing(project_id: UUID, user: User, db: Db, offset: Offset = 0):
    owned(db, user, project_id)
    return db.execute(
        """SELECT c.* FROM captures c JOIN rooms r ON c.room_id=r.id JOIN homes h ON h.id=r.home_id
        WHERE h.project_id=%s ORDER BY c.created_at DESC,c.id LIMIT 100 OFFSET %s""",
        (project_id, offset),
    ).fetchall()


@router.get("/sessions/{sid}")
def detail(sid: UUID, user: User, db: Db):
    row = session(db, user, sid)
    row["media"] = db.execute(
        "SELECT * FROM media WHERE session_id=%s ORDER BY created_at", (sid,)
    ).fetchall()
    return row


@router.patch("/sessions/{sid}")
def pause(sid: UUID, paused: bool, user: User, db: Db):
    session(db, user, sid)
    return db.execute(
        "UPDATE captures SET paused=%s WHERE id=%s RETURNING *", (paused, sid)
    ).fetchone()


def writable(db, user, sid):
    if session(db, user, sid)["paused"]:
        raise HTTPException(409, "Paused")


@router.post("/sessions/{sid}/media")
def register(sid: UUID, data: Upload, user: User, db: Db):
    writable(db, user, sid)
    return db.execute(
        """INSERT INTO media(session_id,kind,size,sha256) VALUES (%s,%s,%s,%s)
        ON CONFLICT(session_id,sha256) DO UPDATE SET sha256=excluded.sha256 RETURNING *""",
        (sid, data.kind, data.size, data.sha256),
    ).fetchone()


async def chunk(request: Request):
    data = bytearray()
    async for part in request.stream():
        if len(data) + len(part) > CHUNK:
            raise HTTPException(413, "Chunk too large")
        data.extend(part)
    return bytes(data)


@router.put("/sessions/{sid}/media/{mid}")
def upload(
    sid: UUID,
    mid: UUID,
    offset: int,
    user: User,
    db: Db,
    data: Annotated[bytes, Depends(chunk)],
):
    writable(db, user, sid)
    row = db.execute(
        "SELECT * FROM media WHERE session_id=%s AND id=%s FOR UPDATE", (sid, mid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Media unavailable")
    if offset < row["received"]:
        prev = db.execute(
            "SELECT payload FROM media_chunks WHERE media_id=%s AND pos=%s",
            (mid, offset),
        ).fetchone()
        if prev and prev["payload"] == data:
            return row
    if (
        row["received"] != offset
        or not data
        or len(data) != min(CHUNK, row["size"] - offset)
    ):
        raise HTTPException(409, "Offset mismatch")
    db.execute("INSERT INTO media_chunks VALUES (%s,%s,%s)", (mid, offset, bytes(data)))
    end = offset + len(data)
    return db.execute(
        "UPDATE media SET received=%s,state=%s WHERE id=%s RETURNING *",
        (end, "queued" if end == row["size"] else "uploading", mid),
    ).fetchone()


@router.post("/sessions/{sid}/media/{mid}/retry")
def retry(sid: UUID, mid: UUID, user: User, db: Db):
    writable(db, user, sid)
    result = db.execute(
        "UPDATE media SET state='queued' WHERE session_id=%s AND id=%s AND state='failed' RETURNING *",
        (sid, mid),
    ).fetchone()
    if not result:
        raise HTTPException(409, "Retry unavailable")
    return result


@router.get("/sessions/{sid}/proposals")
def proposals(sid: UUID, user: User, db: Db, offset: Offset = 0):
    session(db, user, sid)
    return db.execute(
        """SELECT p.* FROM proposals p JOIN media m ON m.id=p.media_id
      WHERE m.session_id=%s ORDER BY m.created_at,p.time_ms,p.id LIMIT 100 OFFSET %s""",
        (sid, offset),
    ).fetchall()


@router.post("/sessions/{sid}/review/{pid}")
def review(sid: UUID, pid: UUID, data: Review, user: User, db: Db):
    capture = session(db, user, sid)
    project = capture["project_id"]
    proposal = db.execute(
        """SELECT p.* FROM proposals p JOIN media m ON m.id=p.media_id
      WHERE m.session_id=%s AND p.id=%s FOR UPDATE OF p""",
        (sid, pid),
    ).fetchone()
    if not proposal:
        raise HTTPException(404, "Proposal unavailable")
    if proposal["decision"]:
        raise HTTPException(409, "Already reviewed")
    if bool(data.item_id) != (data.action == "link") or bool(data.entries) != (
        data.action == "confirm"
    ):
        raise HTTPException(422, "Invalid review")
    ids = []
    if data.item_id:
        if not db.execute(
            "SELECT id FROM items WHERE id=%s AND project_id=%s AND deleted_at IS NULL FOR SHARE",
            (data.item_id, project),
        ).fetchone():
            raise HTTPException(404, "Item unavailable")
        ids.append(data.item_id)
    for entry in data.entries:
        room = entry.room_id or capture["room_id"]
        validate_room(db, project, room)
        item = db.execute(
            """INSERT INTO items(project_id,room_id,name,quantity,created_source)
        VALUES (%s,%s,%s,%s,'AI') RETURNING *""",
            (project, room, entry.name, entry.quantity),
        ).fetchone()
        record(db, user, item)
        assert item
        ids.append(item["id"])
    for item_id in ids:
        db.execute("INSERT INTO observations VALUES (%s,%s)", (pid, item_id))
    db.execute(
        "UPDATE proposals SET decision=%s,reviewed_by=%s,reviewed_at=now() WHERE id=%s",
        (data.action, user, pid),
    )
    return {"item_ids": ids}
