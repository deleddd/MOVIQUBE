from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .auth import User
from .database import Db
from .projects import Name, owned

router = APIRouter(tags=["Move plan"])


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: Name
    due_date: date | None = None
    depends_on: UUID | None = None


class Edit(BaseModel):
    model_config = Task.model_config
    version: int = Field(strict=True, ge=1)
    title: Name | None = None
    due_date: date | None = None
    depends_on: UUID | None = None
    done: StrictBool | None = None


def tasks(db, project_id):
    return db.execute(
        """SELECT * FROM move_tasks WHERE project_id=%s AND deleted_at IS NULL
      ORDER BY due_date NULLS LAST,created_at,id""",
        (project_id,),
    ).fetchall()


def audit(db, user, row):
    db.execute(
        """INSERT INTO task_history(task_id,actor_id,version,snapshot)
      SELECT id,%s,version,to_jsonb(t) FROM move_tasks t WHERE id=%s""",
        (user, row["id"]),
    )
    return row


def lock_plan(db, user, project_id):
    owned(db, user, project_id)
    db.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s::text,5))", (project_id,)
    )
    return {t["id"]: t for t in tasks(db, project_id)}


def check_parent(graph, parent, task_id=None, done=False):
    while parent:
        if parent == task_id:
            raise HTTPException(409, "Dependency cycle")
        if parent not in graph:
            raise HTTPException(404, "Task unavailable")
        if done and not graph[parent]["completed_at"]:
            raise HTTPException(409, "Prerequisite unfinished")
        parent = graph[parent]["depends_on"]


@router.post("/projects/{project_id}/tasks", status_code=201)
def create(project_id: UUID, data: Task, user: User, db: Db):
    graph = lock_plan(db, user, project_id)
    check_parent(graph, data.depends_on)
    return audit(
        db,
        user,
        db.execute(
            """INSERT INTO move_tasks(project_id,title,due_date,depends_on)
     VALUES (%s,%s,%s,%s) RETURNING *""",
            (project_id, data.title, data.due_date, data.depends_on),
        ).fetchone(),
    )


def modify(db, user, task_id, version, data=None):
    project = db.execute(
        """SELECT t.project_id FROM move_tasks t JOIN projects p ON t.project_id=p.id
        WHERE t.id=%s AND p.owner_id=%s""",
        (task_id, user),
    ).fetchone()
    if not project:
        raise HTTPException(404, "Task unavailable")
    graph = lock_plan(db, user, project["project_id"])
    if task_id not in graph:
        raise HTTPException(404, "Task unavailable")
    task = graph[task_id]
    if version != task["version"]:
        raise HTTPException(409, jsonable_encoder(task))
    children = [t for t in graph.values() if t["depends_on"] == task_id]
    if data is None:
        if children:
            raise HTTPException(409, "Task has dependents")
        return audit(
            db,
            user,
            db.execute(
                "UPDATE move_tasks SET deleted_at=now(),version=version+1 WHERE id=%s RETURNING *",
                (task_id,),
            ).fetchone(),
        )
    changes = data.model_dump(exclude_unset=True, exclude={"version"})
    if (
        not changes
        or changes.get("title", "") is None
        or changes.get("done", False) is None
    ):
        raise HTTPException(422, "Invalid changes")
    updated = {**task, **changes}
    completed = task["completed_at"]
    if data.done is True and not completed:
        completed = datetime.now(UTC)
    if data.done is False:
        completed = None
    if not completed and any(t["completed_at"] for t in children):
        raise HTTPException(409, "Completed dependent")
    check_parent(graph, updated["depends_on"], task_id, bool(completed))
    return audit(
        db,
        user,
        db.execute(
            """UPDATE move_tasks SET title=%s,due_date=%s,depends_on=%s,
      completed_at=%s,version=version+1 WHERE id=%s RETURNING *""",
            (
                updated["title"],
                updated["due_date"],
                updated["depends_on"],
                completed,
                task_id,
            ),
        ).fetchone(),
    )


@router.patch("/tasks/{task_id}")
def edit(task_id: UUID, data: Edit, user: User, db: Db):
    return modify(db, user, task_id, data.version, data)


@router.delete("/tasks/{task_id}", status_code=204)
def delete(task_id: UUID, version: int, user: User, db: Db):
    modify(db, user, task_id, version)


def schedule(db, project):
    today = datetime.now(ZoneInfo(project["timezone"])).date()
    rows = tasks(db, project["id"])
    pending = {t["id"] for t in rows if not t["completed_at"]}
    for task in rows:
        task["blocked"] = task["depends_on"] in pending
        task["overdue"] = bool(
            task["id"] in pending and task["due_date"] and task["due_date"] < today
        )
    return today, rows


@router.get("/projects/{project_id}/move-plan")
def move_plan(project_id: UUID, user: User, db: Db):
    return schedule(db, owned(db, user, project_id))[1]


def recommend(today, move_date, rows, items, boxes):
    def action(kind, target=None):
        return {"type": kind, "target_id": target}

    ready = [t for t in rows if not t["completed_at"] and not t["blocked"]]
    if ready and ready[0]["due_date"] and ready[0]["due_date"] <= today:
        return action("task", ready[0]["id"])
    for item in items:
        if not item["decision"]:
            return action("sort", item["id"])
    for item in items:
        if item["status"] in ("PENDING", "DRAFT") or (
            item["status"] == "ARRANGED" and item["scheduled_on"] <= today
        ):
            return action("prepare", item["id"])
    if any(i["eligible_for_packing"] for i in items):
        dest = next((b for b in boxes if b["status"] in ("EMPTY", "IN_PROGRESS")), None)
        return action("fill", dest["id"]) if dest else action("newbox")
    for status in ("IN_PROGRESS", "PACKED", "LOADED", "DELIVERED"):
        if status == "PACKED" and move_date and today < move_date:
            continue
        for box in boxes:
            if box["status"] == status:
                return action(status, box["id"])
    if ready:
        return action("task", ready[0]["id"])
    if not items:
        return action("add")
    if any(b["status"] == "PACKED" for b in boxes):
        return action("wait_move")
    if any(i["status"] in ("ARRANGED", "PUBLISHED") for i in items):
        return action("waiting")
    return action("review")


@router.get("/projects/{project_id}/dashboard")
def dashboard(project_id: UUID, user: User, db: Db):
    project = owned(db, user, project_id)
    today, rows = schedule(db, project)
    items = db.execute(
        """SELECT i.id,i.decision,i.eligible_for_packing,a.scheduled_on,
      coalesce(a.listing_status,a.donation_status,a.disposal_status) AS status
      FROM items i LEFT JOIN item_actions a ON a.item_id=i.id AND a.archived_at IS NULL
      WHERE i.project_id=%s AND i.deleted_at IS NULL ORDER BY i.created_at,i.id""",
        (project_id,),
    ).fetchall()
    boxes = db.execute(
        """SELECT id,status FROM boxes WHERE project_id=%s AND deleted_at IS NULL
      ORDER BY created_at,id""",
        (project_id,),
    ).fetchall()
    pending = db.execute(
        """SELECT c.id FROM captures c JOIN rooms r ON r.id=c.room_id
        JOIN homes h ON h.id=r.home_id JOIN media m ON m.session_id=c.id
        JOIN proposals s ON s.media_id=m.id
        WHERE h.project_id=%s AND s.decision IS NULL
        ORDER BY c.created_at,c.id LIMIT 1""",
        (project_id,),
    ).fetchone()
    return {
        "today": today,
        "tasks": rows,
        "next_action": {"type": "review_scan", "target_id": pending["id"]}
        if pending
        else recommend(today, project["move_date"], rows, items, boxes),
        "progress": {
            "sorted": sum(i["decision"] is not None for i in items),
            "items": len(items),
            "unpacked": sum(b["status"] == "UNPACKED" for b in boxes),
            "boxes": len(boxes),
            "done": sum(bool(t["completed_at"]) for t in rows),
            "tasks": len(rows),
        },
    }


@router.get("/projects/{project_id}/next-action")
def next_action(project_id: UUID, user: User, db: Db):
    return dashboard(project_id, user, db)["next_action"]


class Inspection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    room_ids: list[UUID] = Field(min_length=1, max_length=200)


@router.post("/projects/{project_id}/inspections")
def inspections(project_id: UUID, data: Inspection, user: User, db: Db):
    lock_plan(db, user, project_id)
    selected = set(data.room_ids)
    rooms = db.execute(
        """SELECT r.id,r.name,p.move_date FROM rooms r
      JOIN homes h ON r.home_id=h.id JOIN projects p ON h.project_id=p.id
      WHERE p.id=%s AND r.id=ANY(%s) ORDER BY r.created_at,r.id""",
        (project_id, list(selected)),
    ).fetchall()
    if len(rooms) != len(selected):
        raise HTTPException(404, "Room unavailable")
    created = []
    for room in rooms:
        row = db.execute(
            """INSERT INTO move_tasks(project_id,title,due_date,inspection_room_id)
        VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING *""",
            (
                project_id,
                ("Осмотреть комнату · " + room["name"])[:120],
                room["move_date"],
                room["id"],
            ),
        ).fetchone()
        if row:
            created.append(audit(db, user, row))
    return created
