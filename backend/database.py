import os
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import Depends
from psycopg import Connection
from psycopg.rows import DictRow, dict_row


def connect():
    return psycopg.connect(
        host=os.getenv("PGHOST", "127.0.0.1"),
        port=os.getenv("PGPORT", "55432"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", "local_only"),
        dbname=os.getenv("PGDATABASE", "moviqube"),
        connect_timeout=3,
        row_factory=dict_row,
    )


def migrate():
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(748193)")
        db.execute("CREATE TABLE IF NOT EXISTS migrations (name text PRIMARY KEY)")
        for file in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            if not db.execute(
                "SELECT name FROM migrations WHERE name=%s", (file.name,)
            ).fetchone():
                db.execute(file.read_text())
                db.execute("INSERT INTO migrations VALUES (%s)", (file.name,))


def transaction():
    with connect() as db:
        yield db


Db = Annotated[Connection[DictRow], Depends(transaction, scope="function")]
