"""RQ job: analyze one photo end-to-end. Holds DK in memory for the batch."""
from __future__ import annotations

import json

from sqlalchemy import delete, select

from ..app.db import get_session
from ..app.models import Face, Photo
from ..config.settings import Settings
from ..scanner.nextcloud import NextcloudClient
from . import analyze
from .cache import ScratchCache


def analyze_photo(fileid: int, dk: bytes, path: str, name: str, link: str, mime: str) -> dict:
    settings = Settings.from_env()
    client = NextcloudClient(settings.nextcloud_url, settings.nextcloud_user,
                             settings.nextcloud_app_password)
    cache = ScratchCache(dk)
    try:
        with get_session() as db:
            photo = db.scalar(select(Photo).where(Photo.fileid == fileid))
            if photo is None:
                return {"fileid": fileid, "skipped": "no row"}

        data = client.download(path)
        cache.put(str(fileid), data)
        blob = cache.get(str(fileid))

        exif = analyze.extract_exif(blob)
        faces = analyze.detect_faces(blob)
        nsfw = analyze.classify_nsfw(blob)
        clip = analyze.clip_embedding(blob)

        payload = analyze.build_payload(
            dk, path=path, name=name, link=link, mime=mime,
            exif=exif, faces=faces, nsfw=nsfw, clip=clip,
        )
        from ..crypto.encryption import encrypt_str
        with get_session() as db:
            photo = db.scalar(select(Photo).where(Photo.fileid == fileid))
            photo.payload = payload
            photo.state = "indexed"
            db.execute(delete(Face).where(Face.photo_fileid == fileid))  # re-analysis: no dupes
            for f in faces:
                db.add(Face(photo_fileid=fileid, payload={
                    "face_enc": encrypt_str(json.dumps(f), dk),  # per-face bbox + embedding
                }))
            db.commit()
        return {"fileid": fileid, "faces": len(faces), "nsfw": nsfw["label"]}
    finally:
        cache.wipe()
