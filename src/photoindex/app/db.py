"""SQLAlchemy engine/session and schema init."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .models import Base

_engine = None
SessionLocal: sessionmaker[Session] | None = None


def init_db(database_url: str) -> sessionmaker[Session]:
    global _engine, SessionLocal
    _engine = create_engine(database_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    Base.metadata.create_all(_engine)
    return SessionLocal


def get_session() -> Session:
    if SessionLocal is None:
        raise RuntimeError("init_db() not called")
    return SessionLocal()
