"""Owner-scoped local listing drafts."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .auth import User
from .database import Db
from .decisions import active, save
from .inventory import lookup

router = APIRouter(tags=["Listings"])


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(strict=True, ge=1)
    text: str = Field(min_length=1, max_length=4000, pattern=r"^[^\x00]+$")


def for_sale(db, user, item_id, version=None):
    item = lookup(db, user, item_id, version)
    action = active(db, item_id)
    if not action or action["listing_status"] != "DRAFT":
        raise HTTPException(409, "Draft required")
    return item, action


@router.patch("/items/{item_id}/listing")
def draft(item_id: UUID, data: Draft, user: User, db: Db):
    item, action = for_sale(db, user, item_id, data.version)
    db.execute(
        "UPDATE item_actions SET listing_text=%s WHERE id=%s", (data.text, action["id"])
    )
    return save(db, user, item, "SELL", "Черновик сохранён")
