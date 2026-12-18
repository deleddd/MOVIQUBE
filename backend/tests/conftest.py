from uuid import uuid4

import pytest
from psycopg import sql

from backend.database import connect, migrate


@pytest.fixture(autouse=True)
def isolated_schema(monkeypatch):
    monkeypatch.setenv("MOVIQUBE_WORKER", "0")
    schema = "test_" + uuid4().hex
    with connect() as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        monkeypatch.setenv("PGOPTIONS", "-c search_path=" + schema)
        migrate()
        yield
    finally:
        with connect() as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
