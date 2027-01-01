"""HTMX pages: people clusters, group suggestions, photo detail (phases 3-4)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from ..crypto.encryption import decrypt_str
from ..matching.groups import suggest_groups
from ..matching.people import cluster_faces, match_named, parse_faces
from .db import get_session
from .main import get_dk
from .models import Face, Group, GroupMember, Person, Photo, PhotoPerson

router = APIRouter()


@router.get("/people")
def people_page(request: Request, dk: bytes | None = Depends(get_dk)):
    if dk is None:
        return {"detail": "locked"}
    with get_session() as db:
        people = []
        for p in db.scalars(select(Person)).all():
            name = decrypt_str(p.name_enc, dk) if p.name_enc else f"cluster-{p.id}"
            count = len(db.scalars(select(PhotoPerson).where(PhotoPerson.person_id == p.id)).all())
            people.append({"id": p.id, "name": name, "confirmed": p.confirmed, "count": count})
    return {"people": people}


@router.post("/people/{person_id}/name")
def name_person(person_id: int, name: str, dk: bytes | None = Depends(get_dk)):
    if dk is None:
        return {"ok": False, "error": "locked"}
    from ..crypto.encryption import encrypt_str
    with get_session() as db:
        p = db.scalar(select(Person).where(Person.id == person_id))
        p.name_enc = encrypt_str(name, dk)
        p.confirmed = True
        db.commit()
    return {"ok": True}


@router.post("/people/cluster")
def cluster(dk: bytes | None = Depends(get_dk)):
    """Cluster unmatched face embeddings with DBSCAN; create Person rows."""
    if dk is None:
        return {"ok": False, "error": "locked"}
    with get_session() as db:
        faces = db.scalars(select(Face)).all()
        embs = [json.loads(decrypt_str(f.payload["face_enc"], dk))["embedding"]
                for f in faces if f.payload]
        labels = cluster_faces(embs)
        for lab in set(labels):
            if lab == -1:
                continue
            db.add(Person(confirmed=False))
        db.commit()
    return {"clusters": len(set(l for l in labels if l != -1))}


@router.get("/groups")
def groups_page(request: Request, dk: bytes | None = Depends(get_dk)):
    if dk is None:
        return {"detail": "locked"}
    with get_session() as db:
        groups = []
        for g in db.scalars(select(Group)).all():
            members = db.scalars(select(GroupMember).where(GroupMember.group_id == g.id)).all()
            groups.append({"id": g.id, "state": g.accepted_state, "members": len(members)})
    return {"groups": groups}


@router.post("/groups/suggest")
def suggest(dk: bytes | None = Depends(get_dk)):
    """Run group suggestion over all indexed photos and store proposals."""
    if dk is None:
        return {"ok": False, "error": "locked"}
    with get_session() as db:
        photos = []
        for p in db.scalars(select(Photo).where(Photo.state == "indexed")).all():
            pl = p.payload
            photos.append({
                "fileid": p.fileid,
                "clip": json.loads(decrypt_str(pl["clip_enc"], dk)),
                "exif": json.loads(decrypt_str(pl["exif_enc"], dk)),
                "people": {pp.person_id for pp in db.scalars(
                    select(PhotoPerson).where(PhotoPerson.photo_fileid == p.fileid)).all()},
            })
        for members in suggest_groups(photos):
            g = Group(accepted_state="suggested")
            db.add(g)
            db.flush()
            for fid in members:
                db.add(GroupMember(group_id=g.id, photo_fileid=fid, signal=None))
        db.commit()
    return {"ok": True}


@router.get("/photo/{fileid}")
def photo_detail(fileid: int, request: Request, dk: bytes | None = Depends(get_dk)):
    if dk is None:
        return {"detail": "locked"}
    with get_session() as db:
        p = db.scalar(select(Photo).where(Photo.fileid == fileid))
        pl = p.payload or {}
        faces = parse_faces(pl.get("faces_enc", ""), dk) if pl.get("faces_enc") else []
        nsfw = json.loads(decrypt_str(pl["nsfw_enc"], dk)) if pl.get("nsfw_enc") else {}
        people = db.scalars(select(PhotoPerson).where(PhotoPerson.photo_fileid == fileid)).all()
        return {
            "fileid": fileid, "name": decrypt_str(pl.get("name_enc", ""), dk),
            "nsfw": nsfw, "faces": len(faces),
            "people": [{"person_id": pp.person_id, "confidence": pp.confidence,
                        "confirmed": pp.user_confirmed} for pp in people],
        }
