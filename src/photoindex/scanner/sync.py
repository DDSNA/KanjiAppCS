"""Incremental scanner: full OCS listing, upsert by etag, tombstone missing.

Zero write-back to Nextcloud. Missing files get cascade-deleted (right to
erasure is a hard requirement per spec).
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..app.models import Photo
from .nextcloud import NextcloudClient


def scan(client: NextcloudClient, db: Session) -> dict:
    """One scan pass. Returns counts: {added, updated, tombstoned}."""
    remote = client.list_files("/")
    remote_by_id = {f.fileid: f for f in remote}

    existing = {p.fileid: p for p in db.scalars(select(Photo)).all()}

    added = updated = tombstoned = 0
    for f in remote:
        row = existing.get(f.fileid)
        if row is None:
            db.add(Photo(fileid=f.fileid, etag=f.etag, state="pending"))
            added += 1
        elif row.etag != f.etag:
            row.etag = f.etag
            row.state = "pending"
            updated += 1

    for fileid in set(existing) - set(remote_by_id):
        db.execute(delete(Photo).where(Photo.fileid == fileid))  # cascade purges faces/people/groups
        tombstoned += 1

    db.commit()
    return {"added": added, "updated": updated, "tombstoned": tombstoned}
