import os
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import (
    assistant,
    auth,
    boxes,
    decisions,
    inventory,
    listings,
    plan,
    projects,
    scanning,
    worker,
)
from .database import connect, migrate


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    stop = Event()
    thread = Thread(target=worker.run, args=(stop,), daemon=True)
    if os.getenv("MOVIQUBE_WORKER", "1") == "1":
        thread.start()
    try:
        yield
    finally:
        stop.set()
        if thread.is_alive():
            thread.join(timeout=3)


app = FastAPI(title="MOVIQUBE", lifespan=lifespan)
for router in (
    assistant.router,
    auth.router,
    listings.router,
    projects.router,
    inventory.router,
    decisions.router,
    boxes.router,
    plan.router,
    scanning.router,
):
    app.include_router(router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        status_code=422,
        content={"detail": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]},
    )


@app.get("/health")
def health():
    try:
        with connect() as db:
            db.execute("SELECT 1").fetchone()
    except psycopg.Error:
        raise HTTPException(503, "Database unavailable")
    return {"status": "ok"}


app.mount(
    "/", StaticFiles(directory=Path(__file__).with_name("web"), html=True), name="web"
)
