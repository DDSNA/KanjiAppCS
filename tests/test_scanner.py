"""Scanner upsert/tombstone logic with a fake client and in-memory SQLite."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from photoindex.app.models import Base, Photo
from photoindex.scanner.nextcloud import NCFile
from photoindex.scanner.sync import scan


class FakeClient:
    def __init__(self, files):
        self.files = files

    def list_files(self, path="/"):
        return self.files

    def web_link(self, path):
        return f"https://nc.local/f{path}"


def make_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def f(fid, etag):
    return NCFile(fileid=fid, etag=etag, path=f"/p{fid}.jpg", name=f"p{fid}.jpg", mime="image/jpeg", size=1)


def test_upsert_and_tombstone():
    db = make_db()
    res = scan(FakeClient([f(1, "a"), f(2, "b")]), db)
    assert res == {"added": 2, "updated": 0, "tombstoned": 0}

    res = scan(FakeClient([f(1, "a"), f(2, "b2"), f(3, "c")]), db)
    assert res["updated"] == 1 and res["added"] == 1

    res = scan(FakeClient([f(3, "c")]), db)
    assert res["tombstoned"] == 2
    remaining = db.scalars(select(Photo)).all()
    assert [p.fileid for p in remaining] == [3]


def test_scan_enqueues_job_rows():
    from photoindex.app.models import Job
    db = make_db()
    scan(FakeClient([f(9, "z")]), db)
    jobs = db.scalars(select(Job)).all()
    assert len(jobs) == 1
    assert jobs[0].fileid == 9 and jobs[0].status == "pending"
    assert jobs[0].args["name"] == "p9.jpg"
