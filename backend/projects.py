from datetime import date
from typing import Annotated
from uuid import UUID
from zoneinfo import available_timezones

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .auth import User
from .database import Db

router = APIRouter()
Name = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[^\x00-\x1F]+$")]
Offset = Annotated[int, Query(ge=0)]
zones = available_timezones()


class Named(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Name


class Project(Named):
    move_date: date | None = None
    timezone: str = "UTC"

    @field_validator("timezone")
    @classmethod
    def zone(cls, value):
        if value not in zones:
            raise ValueError("Invalid timezone")
        return value


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(ge=1)
    name: Name | None = None
    move_date: date | None = None


def owned(db, user, project_id):
    row = db.execute(
        "SELECT * FROM projects WHERE id=%s AND owner_id=%s AND deleted_at IS NULL FOR SHARE",
        (project_id, user),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Project unavailable")
    return row


@router.post("/projects", status_code=201)
def create(data: Project, user: User, db: Db):
    return db.execute(
        "INSERT INTO projects(owner_id,name,move_date,timezone) VALUES (%s,%s,%s,%s) RETURNING *",
        (user, data.name, data.move_date, data.timezone),
    ).fetchone()


@router.get("/projects")
def projects(user: User, db: Db, offset: Offset = 0):
    return db.execute(
        "SELECT * FROM projects WHERE owner_id=%s AND deleted_at IS NULL ORDER BY created_at,id LIMIT 100 OFFSET %s",
        (user, offset),
    ).fetchall()


@router.get("/projects/{project_id}")
def get(project_id: UUID, user: User, db: Db):
    return owned(db, user, project_id)


def changed(db, user, project_id, row):
    if not row:
        from fastapi.encoders import jsonable_encoder

        raise HTTPException(409, jsonable_encoder(owned(db, user, project_id)))
    return row


@router.patch("/projects/{project_id}")
def update(project_id: UUID, data: Change, user: User, db: Db):
    if not data.model_fields_set - {"version"} or (
        "name" in data.model_fields_set and data.name is None
    ):
        raise HTTPException(422, "Provide name or move_date")
    row = db.execute(
        """UPDATE projects SET name=coalesce(%s,name),
        move_date=CASE WHEN %s THEN %s ELSE move_date END,
        updated_at=now(),version=version+1 WHERE id=%s AND owner_id=%s
        AND deleted_at IS NULL AND version=%s RETURNING *""",
        (
            data.name,
            "move_date" in data.model_fields_set,
            data.move_date,
            project_id,
            user,
            data.version,
        ),
    ).fetchone()
    return changed(db, user, project_id, row)


@router.delete("/projects/{project_id}", status_code=204)
def delete(project_id: UUID, version: int, user: User, db: Db):
    row = db.execute(
        """UPDATE projects SET deleted_at=now(),updated_at=now(),version=version+1
        WHERE id=%s AND owner_id=%s AND version=%s AND deleted_at IS NULL RETURNING id""",
        (project_id, user, version),
    ).fetchone()
    changed(db, user, project_id, row)


@router.post("/projects/{project_id}/homes", status_code=201)
def add_home(project_id: UUID, data: Named, user: User, db: Db):
    owned(db, user, project_id)
    return db.execute(
        "INSERT INTO homes(project_id,name) VALUES (%s,%s) RETURNING *",
        (project_id, data.name),
    ).fetchone()


@router.get("/projects/{project_id}/homes")
def homes(project_id: UUID, user: User, db: Db, offset: Offset = 0):
    owned(db, user, project_id)
    return db.execute(
        "SELECT * FROM homes WHERE project_id=%s ORDER BY created_at,id LIMIT 100 OFFSET %s",
        (project_id, offset),
    ).fetchall()


@router.post("/homes/{home_id}/rooms", status_code=201)
def add_room(home_id: UUID, data: Named, user: User, db: Db):
    home = db.execute("SELECT project_id FROM homes WHERE id=%s", (home_id,)).fetchone()
    if not home:
        raise HTTPException(404, "Project unavailable")
    owned(db, user, home["project_id"])
    return db.execute(
        "INSERT INTO rooms(home_id,name) VALUES (%s,%s) RETURNING *",
        (home_id, data.name),
    ).fetchone()


@router.get("/projects/{project_id}/rooms")
def rooms(project_id: UUID, user: User, db: Db, offset: Offset = 0):
    owned(db, user, project_id)
    return db.execute(
        "SELECT r.* FROM rooms r JOIN homes h ON h.id=r.home_id WHERE h.project_id=%s ORDER BY r.created_at,r.id LIMIT 100 OFFSET %s",
        (project_id, offset),
    ).fetchall()
