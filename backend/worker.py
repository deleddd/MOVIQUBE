import hashlib
import json
import logging
import subprocess
import sys

import psycopg

from .database import connect

logger = logging.getLogger(__name__)


def claim():
    with connect() as db:
        return db.execute("""UPDATE media SET state='processing',attempts=attempts+1,started_at=now()
        WHERE id=(SELECT m.id FROM media m JOIN captures c ON c.id=m.session_id
        JOIN rooms r ON r.id=c.room_id JOIN homes h ON h.id=r.home_id JOIN projects p ON p.id=h.project_id
        WHERE NOT c.paused AND p.deleted_at IS NULL AND (m.state='queued' OR
        (m.state='processing' AND m.started_at<now()-interval '2 minutes'))
        ORDER BY m.created_at LIMIT 1 FOR UPDATE OF m SKIP LOCKED) RETURNING *""").fetchone()


def process(job):
    with connect() as db:
        data = b"".join(
            row["payload"]
            for row in db.execute(
                "SELECT payload FROM media_chunks WHERE media_id=%s ORDER BY pos",
                (job["id"],),
            )
        )
    if hashlib.sha256(data).hexdigest() != job["sha256"]:
        raise ValueError("Invalid checksum")
    result = subprocess.run(
        env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "2"},
        args=[sys.executable, "-m", "backend.vision", job["kind"]],
        input=data,
        capture_output=True,
        check=True,
        timeout=80,
    )
    report = json.loads(result.stdout)
    with connect() as db:
        if not db.execute(
            """UPDATE media SET state='completed',frames=%s,warnings=%s
        WHERE id=%s AND attempts=%s AND state='processing'""",
            (report["frames"], report["warnings"], job["id"], job["attempts"]),
        ).rowcount:
            return
        for proposal in report["proposals"]:
            db.execute(
                """INSERT INTO proposals(media_id,name,score,rect,time_ms,crop)
              VALUES (%(id)s,%(name)s,%(score)s,%(rect)s,%(time_ms)s,%(crop)s)""",
                dict(proposal, id=job["id"]),
            )


def work_once():
    job = claim()
    if not job:
        return False
    try:
        process(job)
    except (ValueError, subprocess.SubprocessError, OSError) as exc:
        logger.warning("Media processing failed (%s)", type(exc).__name__)
        with connect() as db:
            db.execute(
                """UPDATE media SET state='failed' WHERE id=%s AND attempts=%s
                AND state='processing'""",
                (job["id"], job["attempts"]),
            )
    return True


def run(stop):
    while not stop.is_set():
        try:
            if work_once():
                continue
        except psycopg.Error as exc:
            logger.error("Queue unavailable (%s)", type(exc).__name__)
        stop.wait(1)
