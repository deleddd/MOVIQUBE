from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .auth import User
from .database import Db
from .inventory import lookup, record
from .projects import Name

router = APIRouter(tags=["Decisions"])
transitions = {
    "SELL": {"DRAFT": "PUBLISHED", "PUBLISHED": "SOLD"},
    "DONATE": {"PENDING": "ARRANGED", "ARRANGED": "DONATED"},
    "DISCARD": {"PENDING": "ARRANGED", "ARRANGED": "DISPOSED"},
}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(strict=True, ge=1)
    confirmed: StrictBool


class Decision(Command):
    decision: Literal["KEEP", "SELL", "DONATE", "DISCARD"]
    reason: Name


class Advance(Command):
    status: Literal["PUBLISHED", "SOLD", "ARRANGED", "DONATED", "DISPOSED"]
    details: (
        Annotated[str, Field(min_length=1, max_length=2000, pattern=r"^[^\x00]*$")]
        | None
    ) = None
    scheduled_on: date | None = None


def active(db, item_id):
    return db.execute(
        """SELECT *,coalesce(listing_status,donation_status,disposal_status) AS status
        FROM item_actions WHERE item_id=%s AND archived_at IS NULL""",
        (item_id,),
    ).fetchone()


def save(db, user, item, decision, reason):
    updated = db.execute(
        """UPDATE items SET decision=%s,version=version+1,updated_at=now()
        WHERE id=%s RETURNING *""",
        (decision, item["id"]),
    ).fetchone()
    record(db, user, updated)
    db.execute(
        """INSERT INTO decision_events
        (item_id,actor_id,version,old_decision,new_decision,reason,action_snapshot)
        VALUES (%s,%s,%s,%s,%s,%s,(SELECT to_jsonb(a) FROM item_actions a
        WHERE a.item_id=%s AND archived_at IS NULL))""",
        (
            item["id"],
            user,
            updated["version"],
            item["decision"],
            decision,
            reason,
            item["id"],
        ),
    )
    return updated


@router.get("/items/{item_id}/actions")
def history(item_id: UUID, user: User, db: Db):
    lookup(db, user, item_id)
    return {
        "active": active(db, item_id),
        "events": db.execute(
            "SELECT * FROM decision_events WHERE item_id=%s ORDER BY version DESC",
            (item_id,),
        ).fetchall(),
    }


@router.post("/items/{item_id}/decision")
def decide(item_id: UUID, data: Decision, user: User, db: Db):
    item = lookup(db, user, item_id, data.version)
    action = active(db, item_id)
    if (
        not data.confirmed
        or item["decision"] == data.decision
        or item["packing_status"] != "NOT_PACKED"
    ):
        raise HTTPException(409, "Decision requires confirmation and an unpacked item")
    if action:
        if action["status"] not in ("DRAFT", "PENDING"):
            raise HTTPException(409, "Resolve the linked workflow first")
        db.execute(
            "UPDATE item_actions SET archived_at=now() WHERE id=%s", (action["id"],)
        )
    kind = data.decision
    if kind != "KEEP":
        db.execute(
            """INSERT INTO item_actions(item_id,kind,listing_status,donation_status,disposal_status)
            VALUES (%s,%s,%s,%s,%s)""",
            (
                item_id,
                kind,
                "DRAFT" if kind == "SELL" else None,
                "PENDING" if kind == "DONATE" else None,
                "PENDING" if kind == "DISCARD" else None,
            ),
        )
    return save(db, user, item, kind, data.reason)


@router.post("/items/{item_id}/actions")
def advance(item_id: UUID, data: Advance, user: User, db: Db):
    item = lookup(db, user, item_id, data.version)
    action = active(db, item_id)
    if (
        not action
        or not data.confirmed
        or transitions[action["kind"]].get(action["status"]) != data.status
    ):
        raise HTTPException(409, "Invalid or unconfirmed transition")
    if data.status == "ARRANGED" and not (data.details and data.scheduled_on):
        raise HTTPException(422, "Provide recipient or disposal method and date")
    if data.status == "PUBLISHED" and not data.details:
        raise HTTPException(422, "Provide listing reference")
    db.execute(
        """UPDATE item_actions SET
        listing_status=CASE WHEN kind='SELL' THEN %s::text END,
        donation_status=CASE WHEN kind='DONATE' THEN %s::text END,
        disposal_status=CASE WHEN kind='DISCARD' THEN %s::text END,
        details=coalesce(%s,details),scheduled_on=coalesce(%s,scheduled_on) WHERE id=%s""",
        (
            data.status,
            data.status,
            data.status,
            data.details,
            data.scheduled_on,
            action["id"],
        ),
    )
    return save(db, user, item, item["decision"], data.status)
