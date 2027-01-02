"""QC pass tests: tickets, runner job lifecycle, scanner tombstone cleanup."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from photoindex.crypto.encryption import generate_key
from photoindex.crypto.tickets import TicketStore


def test_ticket_single_use_and_expiry():
    ts = TicketStore(ttl_seconds=30)
    t = ts.issue(generate_key())
    assert ts.get(t.token) is not None       # request-scoped read works
    assert ts.get(t.token) is not None         # still valid within TTL
    assert ts.consume(t.token) is not None
    assert ts.consume(t.token) is None        # single-use consume
    assert ts.get(t.token) is None            # revoked after consume


def test_ticket_expiry():
    ts = TicketStore(ttl_seconds=0)
    t = ts.issue(generate_key())
    assert ts.get(t.token) is None  # expired immediately


def test_mark_job_wipes_args_and_requeues():
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from photoindex.app.db import init_db
    from photoindex.app.models import Job
    from photoindex.workers.runner import mark_job

    engine = create_engine("sqlite:///:memory:")
    from photoindex.app.models import Base
    Base.metadata.create_all(engine)
    import photoindex.app.db as dbmod
    dbmod.SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with dbmod.get_session() as db:
        db.add(Job(fileid=1, args={"path": "/secret.jpg", "name": "secret.jpg"}))
        db.commit()
        jid = db.scalar(select(Job)).id

    mark_job(jid, "failed", "boom")  # attempts=0 -> requeued pending, args kept
    with dbmod.get_session() as db:
        j = db.scalar(select(Job).where(Job.id == jid))
        assert j.status == "pending" and j.args  # requeued with args for retry

    with dbmod.get_session() as db:
        j = db.scalar(select(Job).where(Job.id == jid))
        j.attempts = 3
        db.commit()
    mark_job(jid, "failed", "boom")  # attempts exhausted -> failed, args wiped
    with dbmod.get_session() as db:
        j = db.scalar(select(Job).where(Job.id == jid))
        assert j.status == "failed" and j.args == {}


def test_resolve_args_plaintext_and_encrypted():
    import json
    from photoindex.crypto.encryption import encrypt_str
    from photoindex.workers.runner import resolve_args

    class J:
        args = {"path": "/a.jpg", "name": "a.jpg"}
    assert resolve_args(J(), b"k" * 32)["name"] == "a.jpg"

    dk = generate_key()
    class J2:
        args = {"args_enc": encrypt_str(json.dumps({"path": "/b.jpg"}), dk)}
    assert resolve_args(J2(), dk)["path"] == "/b.jpg"


def test_tombstone_also_removes_jobs():
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from photoindex.app.models import Base, Job, Photo
    from photoindex.scanner.nextcloud import NCFile
    from photoindex.scanner.sync import scan

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, expire_on_commit=False)()

    class FakeClient:
        def __init__(self, files): self.files = files
        def list_files(self, path="/"): return self.files
        def web_link(self, path): return f"https://nc/f{path}"

    f = NCFile(fileid=5, etag="e", path="/x.jpg", name="x.jpg", mime="image/jpeg", size=1)
    scan(FakeClient([f]), db)
    assert db.scalar(select(Job).where(Job.fileid == 5)) is not None
    scan(FakeClient([]), db)  # file deleted remotely
    assert db.scalar(select(Photo).where(Photo.fileid == 5)) is None
    assert db.scalar(select(Job).where(Job.fileid == 5)) is None  # job removed too
