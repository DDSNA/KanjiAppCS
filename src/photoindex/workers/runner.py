"""Worker entrypoint: python -m photoindex.workers.runner

Polls the Postgres jobs table (replaces RQ/Redis). Single worker; claims a
pending row, runs the analysis, marks done/failed. Crash-safe: unclaimed rows
stay pending and are picked up on the next start.

Per spec 4.3, background analysis holds the DK in memory for the batch only:
the operator supplies PHOTOINDEX_DK_B64 (base64) at worker start; it is never
written to disk and dropped when the process exits.
"""
from __future__ import annotations

import base64
import os
import time

from sqlalchemy import select, update

from ..app.db import get_session
from ..app.models import Job
from ..config.settings import Settings
from .jobs import analyze_photo

POLL_INTERVAL_SECONDS = 2.0
MAX_ATTEMPTS = 3


def claim_next_job() -> Job | None:
    with get_session() as db:
        job = db.scalar(
            select(Job).where(Job.status == "pending", Job.attempts < MAX_ATTEMPTS)
            .order_by(Job.id).limit(1).with_for_update(skip_locked=True)
        )
        if job is None:
            return None
        db.execute(
            update(Job).where(Job.id == job.id, Job.status == "pending")
            .values(status="running", attempts=Job.attempts + 1)
        )
        db.commit()
        db.refresh(job)
        return job


def mark_job(job_id: int, status: str, error: str | None = None) -> None:
    with get_session() as db:
        job = db.scalar(select(Job).where(Job.id == job_id))
        if job:
            job.status = status
            job.error = error
            db.commit()


def main() -> None:
    Settings.from_env()  # fail fast if env missing
    dk_b64 = os.environ.get("PHOTOINDEX_DK_B64")
    if not dk_b64:
        raise RuntimeError("PHOTOINDEX_DK_B64 required: operator unlocks once and supplies the DK (base64)")
    dk = base64.b64decode(dk_b64)
    try:
        while True:
            job = claim_next_job()
            if job is None:
                time.sleep(POLL_INTERVAL_SECONDS)
                continue
            try:
                analyze_photo(job.fileid, dk, **job.args)
            except Exception as exc:  # noqa: BLE001
                mark_job(job.id, "failed", str(exc))
            else:
                mark_job(job.id, "done")
    finally:
        del dk  # dropped from memory on exit


if __name__ == "__main__":
    main()
