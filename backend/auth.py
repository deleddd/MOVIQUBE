from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .database import Db

router = APIRouter()
hasher = PasswordHasher()
dummy = hasher.hash(token_urlsafe())
Bearer = Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,64}$")
    password: SecretStr = Field(min_length=12, max_length=128)


def issue(db, user_id):
    token = token_urlsafe(32)
    row = db.execute(
        "INSERT INTO sessions(digest,user_id) VALUES (%s,%s) RETURNING expires_at",
        (sha256(token.encode()).digest(), user_id),
    ).fetchone()
    return {"access_token": token, "token_type": "bearer", **row}


@router.post("/auth/register", status_code=201)
def register(data: Credentials, db: Db):
    row = db.execute(
        "INSERT INTO users(username,password_hash) VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING id",
        (data.username.lower(), hasher.hash(data.password.get_secret_value())),
    ).fetchone()
    if not row:
        raise HTTPException(409, "Username unavailable")
    return issue(db, row["id"])


@router.post("/auth/login")
def login(data: Credentials, db: Db):
    row = db.execute(
        "SELECT id,password_hash FROM users WHERE username=%s", (data.username.lower(),)
    ).fetchone()
    try:
        hasher.verify(
            row["password_hash"] if row else dummy, data.password.get_secret_value()
        )
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid credentials")
    if not row:
        raise HTTPException(401, "Invalid credentials")
    return issue(db, row["id"])


def digest(token: Bearer):
    return sha256(token.credentials.encode()).digest()


def current_user(token: Bearer, db: Db) -> UUID:
    row = db.execute(
        "SELECT user_id FROM sessions WHERE digest=%s AND expires_at>now() FOR UPDATE",
        (digest(token),),
    ).fetchone()
    if not row:
        raise HTTPException(401, "Invalid session")
    return row["user_id"]


User = Annotated[UUID, Depends(current_user, scope="function")]


@router.get("/users/me")
def profile(user: User, db: Db):
    return db.execute("SELECT id,username FROM users WHERE id=%s", (user,)).fetchone()


@router.post("/auth/logout", status_code=204)
def logout(user: User, token: Bearer, db: Db):
    db.execute(
        "DELETE FROM sessions WHERE digest=%s AND user_id=%s", (digest(token), user)
    )


@router.post("/auth/refresh")
def refresh(user: User, token: Bearer, db: Db):
    logout(user, token, db)
    return issue(db, user)
