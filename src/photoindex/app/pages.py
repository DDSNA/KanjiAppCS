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
    """Cluster face embeddings with DBSCAN; create a Person per cluster and
    link faces via PhotoPerson so auto-match works for subsequent photos."""
    if dk is None:
        return {"ok": False, "error": "locked"}
    from ..matching.people import cosine
    with get_session() as db:
        faces = db.scalars(select(Face)).all()
        faces = [f for f in faces if f.payload]
        parsed = [json.loads(decrypt_str(f.payload["face_enc"], dk)) for f in faces]
        embs = [p["embedding"] for p in parsed]
        labels = cluster_faces(embs)
        clusters = 0
        for lab in set(labels):
            if lab == -1:
                continue
            clusters += 1
            person = Person(confirmed=False)
            db.add(person)
            db.flush()
            members = [(faces[i], parsed[i]) for i, l in enumerate(labels) if l == lab]
            centroid = [sum(e[d] for _, e in [(f, p["embedding"]) for f, p in members]) / len(members)
                        for d in range(len(embs[0]))]
            for face, parsed_face in members:
                conf = cosine(parsed_face["embedding"], centroid)
                db.add(PhotoPerson(photo_fileid=face.photo_fileid, person_id=person.id,
                                   confidence=round(conf, 4), user_confirmed=False))
        db.commit()
    return {"ok": True, "clusters": clusters}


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
        from ..crypto.encryption import encrypt_str
        for members in suggest_groups(photos):
            g = Group(accepted_state="suggested")
            db.add(g)
            db.flush()
            by_id = {ph["fileid"]: ph for ph in photos}
            for fid in members:
                # provenance: mean pair signal of this photo vs the rest of the group
                others = [m for m in members if m != fid]
                sig = 0.0
                if others:
                    from ..matching.groups import pair_signal
                    sig = sum(pair_signal(by_id[fid]["clip"], by_id[o]["clip"],
                                          by_id[fid]["exif"], by_id[o]["exif"],
                                          len(by_id[fid]["people"] & by_id[o]["people"]))
                              for o in others) / len(others)
                db.add(GroupMember(group_id=g.id, photo_fileid=fid,
                                   signal={"signal_enc": encrypt_str(json.dumps({"pair_signal": round(sig, 4)}), dk)}))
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
        groups = db.scalars(select(GroupMember).where(GroupMember.photo_fileid == fileid)).all()
        return {
            "fileid": fileid, "name": decrypt_str(pl.get("name_enc", ""), dk),
            "nsfw": nsfw, "faces": len(faces),
            "people": [{"person_id": pp.person_id, "confidence": pp.confidence,
                        "confirmed": pp.user_confirmed} for pp in people],
            "groups": [{"group_id": gm.group_id} for gm in groups],
        }


@router.post("/photo/{fileid}/nsfw")
def override_nsfw(fileid: int, label: str, dk: bytes | None = Depends(get_dk)):
    """User override of the NSFW label (spec 6.5). Stored encrypted in payload."""
    if dk is None:
        return {"ok": False, "error": "locked"}
    from ..crypto.encryption import encrypt_str
    with get_session() as db:
        p = db.scalar(select(Photo).where(Photo.fileid == fileid))
        pl = dict(p.payload or {})
        pl["nsfw_enc"] = encrypt_str(json.dumps({"label": label, "score": 1.0, "override": True}), dk)
        p.payload = pl
        db.commit()
    return {"ok": True, "label": label}
