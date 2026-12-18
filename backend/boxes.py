import os
from typing import Literal
from uuid import UUID

import segno
from fastapi import APIRouter, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .auth import User
from .database import Db
from .inventory import Notes, lookup, record, validate_room
from .projects import Offset, owned

router = APIRouter(tags=["Boxes"])
NEXT = {
    "IN_PROGRESS": "PACKED",
    "PACKED": "LOADED",
    "LOADED": "DELIVERED",
    "DELIVERED": "UNPACKED",
}


class Fields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Box(Fields):
    destination_room_id: UUID | None = None
    notes: Notes | None = None
    fragile: StrictBool = False


class Version(Fields):
    version: int = Field(strict=True, ge=1)


class Update(Box, Version):
    pass


class Assignment(Version):
    item_id: UUID
    item_version: int = Field(strict=True, ge=1)
    from_box_id: UUID | None = None
    from_version: int | None = None


class Event(Version):
    status: Literal["PACKED", "LOADED", "DELIVERED", "UNPACKED"]
    confirmed: StrictBool


def get_box(db, user, box_id, version=None):
    # Serialize writes per project so transfers can lock two boxes in either order.
    if version is not None:
        db.execute(
            """SELECT pg_advisory_xact_lock(hashtextextended(p.id::text,0)) FROM projects p JOIN boxes b ON b.project_id=p.id
        WHERE b.id=%s AND p.owner_id=%s AND p.deleted_at IS NULL""",
            (box_id, user),
        )
    row = db.execute(
        """SELECT b.* FROM boxes b JOIN projects p ON p.id=b.project_id
        WHERE b.id=%s AND p.owner_id=%s AND p.deleted_at IS NULL AND b.deleted_at IS NULL FOR SHARE OF b,p""",
        (box_id, user),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Box unavailable")
    if version is not None and version != row["version"]:
        raise HTTPException(409, jsonable_encoder(row))
    return row


def log(db, user, box, event, item_id=None):
    db.execute(
        """INSERT INTO box_events(box_id,actor_id,version,event,item_id)
    VALUES (%s,%s,%s,%s,%s)""",
        (box["id"], user, box["version"], event, item_id),
    )
    return box


def change(db, user, box, status, event, item_id=None):
    row = db.execute(
        """UPDATE boxes SET status=%s,version=version+1,updated_at=now()
    WHERE id=%s RETURNING *""",
        (status, box["id"]),
    ).fetchone()
    return log(db, user, row, event, item_id)


def unlocked(box):
    if box["status"] not in ("EMPTY", "IN_PROGRESS"):
        raise HTTPException(409, "Box already packed")


@router.post("/projects/{project_id}/boxes", status_code=201)
def create(project_id: UUID, data: Box, user: User, db: Db):
    db.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(id::text,0)) FROM projects WHERE id=%s AND owner_id=%s",
        (project_id, user),
    )
    owned(db, user, project_id)
    validate_room(db, project_id, data.destination_room_id)
    count = db.execute(
        "SELECT count(*) AS n FROM boxes WHERE project_id=%s", (project_id,)
    ).fetchone()
    assert count
    code = f"BOX-{count['n'] + 1:03d}"
    box = db.execute(
        """INSERT INTO boxes(project_id,code,destination_room_id,fragile,notes)
    VALUES (%s,%s,%s,%s,%s) RETURNING *""",
        (project_id, code, data.destination_room_id, data.fragile, data.notes),
    ).fetchone()
    return log(db, user, box, "CREATED")


@router.get("/projects/{project_id}/boxes")
def listing(project_id: UUID, user: User, db: Db, offset: Offset = 0):
    owned(db, user, project_id)
    return db.execute(
        """SELECT b.*,ARRAY(SELECT item_id FROM box_items WHERE box_id=b.id AND removed_at IS NULL) AS item_ids
        FROM boxes b WHERE project_id=%s AND deleted_at IS NULL ORDER BY created_at,id LIMIT 100 OFFSET %s""",
        (project_id, offset),
    ).fetchall()


def contents(db, box_id):
    return db.execute(
        """SELECT i.* FROM items i JOIN box_items bi ON bi.item_id=i.id
        WHERE bi.box_id=%s AND bi.removed_at IS NULL ORDER BY bi.assigned_at,i.id""",
        (box_id,),
    ).fetchall()


@router.get("/boxes/{box_id}")
def detail(box_id: UUID, user: User, db: Db):
    box = get_box(db, user, box_id)
    return {
        **box,
        "items": contents(db, box_id),
        "events": db.execute(
            "SELECT * FROM box_events WHERE box_id=%s ORDER BY version DESC", (box_id,)
        ).fetchall(),
    }


@router.get("/boxes/{box_id}/qr")
def qr(box_id: UUID, user: User, db: Db, request: Request):
    get_box(db, user, box_id)
    base = os.getenv("MOVIQUBE_PUBLIC_URL") or str(request.base_url)
    link = base.rstrip("/") + "/#box=" + str(box_id)
    return {"link": link, "image": segno.make_qr(link, error="m").png_data_uri(scale=8)}


@router.patch("/boxes/{box_id}")
def edit(box_id: UUID, data: Update, user: User, db: Db):
    box = get_box(db, user, box_id, data.version)
    unlocked(box)
    values = {**box, **data.model_dump(exclude_unset=True)}
    validate_room(db, box["project_id"], values["destination_room_id"])
    row = db.execute(
        """UPDATE boxes SET destination_room_id=%s,fragile=%s,notes=%s,
    version=version+1,updated_at=now() WHERE id=%s RETURNING *""",
        (values["destination_room_id"], values["fragile"], values["notes"], box_id),
    ).fetchone()
    return log(db, user, row, "EDITED")


@router.delete("/boxes/{box_id}", status_code=204)
def delete(box_id: UUID, version: int, user: User, db: Db):
    box = get_box(db, user, box_id, version)
    if box["status"] != "EMPTY":
        raise HTTPException(409, "Box not empty")
    db.execute("UPDATE boxes SET deleted_at=now() WHERE id=%s", (box_id,))
    change(db, user, box, "EMPTY", "DELETED")


def set_packing(db, user, item_id, status, destination=None):
    row = db.execute(
        """UPDATE items SET packing_status=%s,version=version+1,updated_at=now(),
        room_id=CASE WHEN %s THEN %s ELSE room_id END WHERE id=%s RETURNING *""",
        (status, status == "UNPACKED", destination, item_id),
    ).fetchone()
    record(db, user, row)


def detach(db, user, box, item_id):
    unlocked(box)
    if not db.execute(
        """UPDATE box_items SET removed_at=now(),removed_by=%s
        WHERE item_id=%s AND box_id=%s AND removed_at IS NULL""",
        (user, item_id, box["id"]),
    ).rowcount:
        raise HTTPException(409, "Assignment unavailable")
    status = "IN_PROGRESS" if contents(db, box["id"]) else "EMPTY"
    return change(db, user, box, status, "REMOVED", item_id)


@router.post("/boxes/{box_id}/items")
def assign(box_id: UUID, data: Assignment, user: User, db: Db):
    box = get_box(db, user, box_id, data.version)
    unlocked(box)
    if not db.execute(
        "SELECT id FROM items WHERE id=%s AND project_id=%s",
        (data.item_id, box["project_id"]),
    ).fetchone():
        raise HTTPException(404, "Item unavailable")
    item = lookup(db, user, data.item_id, data.item_version)
    if item["project_id"] != box["project_id"] or item["decision"] != "KEEP":
        raise HTTPException(409, "Item not eligible")
    if data.from_box_id:
        if data.from_box_id == box_id or not data.from_version:
            raise HTTPException(409, "Invalid transfer")
        if not db.execute(
            "SELECT id FROM boxes WHERE id=%s AND project_id=%s",
            (data.from_box_id, box["project_id"]),
        ).fetchone():
            raise HTTPException(404, "Box unavailable")
        source = get_box(db, user, data.from_box_id, data.from_version)
        if source["project_id"] != box["project_id"]:
            raise HTTPException(409, "Invalid project")
        detach(db, user, source, data.item_id)
    elif not item["eligible_for_packing"]:
        raise HTTPException(409, "Item already assigned")
    db.execute(
        "INSERT INTO box_items(box_id,item_id,assigned_by) VALUES (%s,%s,%s)",
        (box_id, data.item_id, user),
    )
    set_packing(db, user, data.item_id, "IN_PROGRESS")
    return change(db, user, box, "IN_PROGRESS", "ASSIGNED", data.item_id)


@router.delete("/boxes/{box_id}/items/{item_id}")
def remove(box_id: UUID, item_id: UUID, version: int, user: User, db: Db):
    box = detach(db, user, get_box(db, user, box_id, version), item_id)
    set_packing(db, user, item_id, "NOT_PACKED")
    return box


@router.post("/boxes/{box_id}/events")
def advance(box_id: UUID, data: Event, user: User, db: Db):
    box = get_box(db, user, box_id, data.version)
    if not data.confirmed or NEXT.get(box["status"]) != data.status:
        raise HTTPException(409, "Invalid or unconfirmed transition")
    for item in contents(db, box_id):
        set_packing(db, user, item["id"], data.status, box["destination_room_id"])
    if data.status == "UNPACKED":
        db.execute(
            """UPDATE box_items SET removed_at=now(),removed_by=%s
            WHERE box_id=%s AND removed_at IS NULL""",
            (user, box_id),
        )
    return change(db, user, box, data.status, data.status)


class Unpack(Version):
    confirmed: StrictBool
    room_id: UUID | None


@router.post("/boxes/{box_id}/items/{item_id}/unpack")
def unpack(box_id: UUID, item_id: UUID, data: Unpack, user: User, db: Db):
    box = get_box(db, user, box_id, data.version)
    if not data.confirmed or box["status"] != "DELIVERED":
        raise HTTPException(409, "Confirm unpacking after delivery")
    validate_room(db, box["project_id"], data.room_id)
    if not db.execute(
        """UPDATE box_items SET removed_at=now(),removed_by=%s
        WHERE box_id=%s AND item_id=%s AND removed_at IS NULL""",
        (user, box_id, item_id),
    ).rowcount:
        raise HTTPException(404, "Item unavailable")
    set_packing(db, user, item_id, "UNPACKED", data.room_id)
    status = "DELIVERED" if contents(db, box_id) else "UNPACKED"
    return change(db, user, box, status, "ITEM_UNPACKED", item_id)
