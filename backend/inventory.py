from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from psycopg import sql
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .auth import User
from .database import Db
from .projects import Name, Offset, owned

router = APIRouter(tags=["Inventory"])
Quantity = Annotated[int, Field(strict=True, ge=1, le=999999)]
Notes = Annotated[str, Field(max_length=4000, pattern=r"^[^\x00]*$")]


class Attributes(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    room_id: UUID | None = None
    category: Name | None = None
    brand: Name | None = None
    model: Name | None = None
    condition: Name | None = None
    notes: Notes | None = None


class NewItem(Attributes):
    name: Name
    quantity: Quantity = 1


class Edit(Attributes):
    name: Name | None = None
    quantity: Quantity | None = None
    version: int = Field(strict=True, ge=1)

    @model_validator(mode="after")
    def check_fields(self):
        fields = self.model_fields_set - {"version"}
        if not fields or any(
            getattr(self, k) is None for k in fields & {"name", "quantity"}
        ):
            raise ValueError(
                "Supply changes with non-null name and quantity when present"
            )
        return self


def validate_room(db, project_id, room_id):
    if (
        room_id
        and not db.execute(
            """SELECT 1 FROM rooms r JOIN homes h ON r.home_id=h.id
        WHERE r.id=%s AND h.project_id=%s""",
            (room_id, project_id),
        ).fetchone()
    ):
        raise HTTPException(404, "Room unavailable")


def record(db, user, item):
    db.execute(
        """INSERT INTO item_history(item_id,actor_id,version,snapshot)
        SELECT i.id,%s,i.version,to_jsonb(i) FROM items i WHERE i.id=%s""",
        (user, item["id"]),
    )
    return item


@router.post("/projects/{project_id}/items", status_code=201)
def create(project_id: UUID, data: NewItem, user: User, db: Db):
    owned(db, user, project_id)
    validate_room(db, project_id, data.room_id)
    item = db.execute(
        """INSERT INTO items
        (project_id,room_id,name,quantity,category,brand,model,condition,notes)
        VALUES (%(project)s,%(room_id)s,%(name)s,%(quantity)s,%(category)s,
        %(brand)s,%(model)s,%(condition)s,%(notes)s) RETURNING *""",
        dict(data.model_dump(), project=project_id),
    ).fetchone()
    return record(db, user, item)


@router.get("/projects/{project_id}/items")
def catalog(
    project_id: UUID,
    user: User,
    db: Db,
    offset: Offset = 0,
    q: Annotated[str, Query(max_length=120, pattern=r"^[^\x00]*$")] = "",
    room_id: UUID | None = None,
    category: Name | None = None,
):
    owned(db, user, project_id)
    validate_room(db, project_id, room_id)
    return db.execute(
        """SELECT i.* FROM items i LEFT JOIN rooms r ON r.id=i.room_id
        WHERE i.project_id=%s AND i.deleted_at IS NULL
        AND (%s::uuid IS NULL OR i.room_id=%s)
        AND (%s::text IS NULL OR lower(i.category)=lower(%s))
        AND strpos(lower(concat_ws(' ',i.name,i.category,i.brand,i.model,r.name)),lower(%s))>0
        ORDER BY i.created_at,i.id LIMIT 100 OFFSET %s""",
        (project_id, room_id, room_id, category, category, q.strip(), offset),
    ).fetchall()


def lookup(db, user, item_id, version=None):
    query: sql.Composable = sql.SQL("""SELECT i.* FROM items i JOIN projects p ON i.project_id=p.id
        WHERE i.id=%s AND p.owner_id=%s AND p.deleted_at IS NULL AND i.deleted_at IS NULL""")
    if version is not None:
        query += sql.SQL(" FOR SHARE OF p FOR UPDATE OF i")
    item = db.execute(query, (item_id, user)).fetchone()
    if not item:
        raise HTTPException(404, "Item unavailable")
    if version is not None and version != item["version"]:
        raise HTTPException(409, jsonable_encoder(item))
    return item


@router.get("/items/{item_id}")
def detail(item_id: UUID, user: User, db: Db):
    return lookup(db, user, item_id)


@router.patch("/items/{item_id}")
def edit(item_id: UUID, data: Edit, user: User, db: Db):
    current = lookup(db, user, item_id, data.version)
    if current["packing_status"] not in ("NOT_PACKED", "UNPACKED"):
        raise HTTPException(409, "Unassign the item before editing")
    if db.execute(
        "SELECT id FROM item_actions WHERE item_id=%s AND archived_at IS NULL AND (listing_status IN ('PUBLISHED','SOLD') OR donation_status IN ('ARRANGED','DONATED') OR disposal_status IN ('ARRANGED','DISPOSED'))",
        (item_id,),
    ).fetchone():
        raise HTTPException(409, "Resolve linked workflow first")
    validate_room(db, current["project_id"], data.room_id)
    changes = data.model_dump(exclude_unset=True, exclude={"version"})
    assignments = sql.SQL(", ").join(
        sql.SQL("{}=%s").format(sql.Identifier(k)) for k in changes
    )
    stmt = sql.SQL(
        "UPDATE items SET {}, updated_at=now(),version=version+1 WHERE id=%s RETURNING *"
    ).format(assignments)
    return record(db, user, db.execute(stmt, (*changes.values(), item_id)).fetchone())


@router.delete("/items/{item_id}", status_code=204)
def remove(item_id: UUID, user: User, db: Db, version: Annotated[int, Query(ge=1)]):
    current = lookup(db, user, item_id, version)
    if (
        current["decision"] not in (None, "KEEP")
        or current["packing_status"] != "NOT_PACKED"
    ):
        raise HTTPException(409, "Resolve linked workflow first")
    item = db.execute(
        """UPDATE items SET deleted_at=now(),updated_at=now(),version=version+1
        WHERE id=%s RETURNING *""",
        (item_id,),
    ).fetchone()
    record(db, user, item)
