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


def resolve_args(job: Job, dk: bytes) -> dict:
    """Decrypt job args in memory if stored encrypted; plaintext otherwise."""
    import json
    from ..crypto.encryption import decrypt_str
    if "args_enc" in job.args:
        return json.loads(decrypt_str(job.args["args_enc"], dk))
    return dict(job.args)


def mark_job(job_id: int, status: str, error: str | None = None) -> None:
    """Wipe args on completion; requeue failures while attempts remain."""
    with get_session() as db:
        job = db.scalar(select(Job).where(Job.id == job_id))
        if job:
            if status == "failed" and job.attempts < MAX_ATTEMPTS:
                job.status = "pending"  # retry later
            else:
                job.status = status
            job.error = error
            if job.status in ("done", "failed"):
                job.args = {}
            db.commit()


def read_dk() -> bytes:
    """Batch DK from stdin (preferred — never in env or /proc), env as fallback."""
    import sys
    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
    if not raw:
        raw = os.environ.get("PHOTOINDEX_DK_B64", "")
    if not raw:
        raise RuntimeError("supply the base64 DK via stdin (or PHOTOINDEX_DK_B64 env)")
    return base64.b64decode(raw)


def main() -> None:
    Settings.from_env()  # fail fast if env missing
    dk = read_dk()
    try:
        while True:
            job = claim_next_job()
            if job is None:
                time.sleep(POLL_INTERVAL_SECONDS)
                continue
            try:
                analyze_photo(job.fileid, dk, **resolve_args(job, dk))
            except Exception as exc:  # noqa: BLE001
                mark_job(job.id, "failed", str(exc)[:500])
            else:
                mark_job(job.id, "done")
    finally:
        del dk  # dropped from memory on exit


if __name__ == "__main__":
    main()
