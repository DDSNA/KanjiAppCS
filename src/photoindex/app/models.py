"""SQLAlchemy models (spec section 5).

Plaintext columns are limited to: internal ID, Nextcloud fileid, etag,
timestamps, processing state flags. Everything user-derived is stored as an
encrypted JSONB blob (see crypto.encryption).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Photo(Base):
    __tablename__ = "photos"

    fileid: Mapped[int] = mapped_column(Integer, primary_key=True)
    etag: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # encrypted blob
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    faces: Mapped[list["Face"]] = relationship(back_populates="photo")


class Face(Base):
    __tablename__ = "faces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    photo_fileid: Mapped[int] = mapped_column(ForeignKey("photos.fileid", ondelete="CASCADE"), index=True)
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # encrypted bbox + embedding

    photo: Mapped[Photo] = relationship(back_populates="faces")


class Person(Base):
    __tablename__ = "people"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    name_enc: Mapped[str | None] = mapped_column(Text, nullable=True)  # encrypted
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PhotoPerson(Base):
    __tablename__ = "photo_people"

    photo_fileid: Mapped[int] = mapped_column(ForeignKey("photos.fileid", ondelete="CASCADE"), primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"), primary_key=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    user_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (UniqueConstraint("photo_fileid", "person_id"),)


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    title_suggestion_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    accepted_state: Mapped[str] = mapped_column(String(32), default="suggested", nullable=False)


class GroupMember(Base):
    __tablename__ = "group_members"

    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True)
    photo_fileid: Mapped[int] = mapped_column(ForeignKey("photos.fileid", ondelete="CASCADE"), primary_key=True)
    signal: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # encrypted


class KeyChainRow(Base):
    __tablename__ = "key_chain"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    w1: Mapped[str] = mapped_column(Text, nullable=False)
    w2: Mapped[str] = mapped_column(Text, nullable=False)
    w3: Mapped[str] = mapped_column(Text, nullable=False)
    kdf_params: Mapped[dict] = mapped_column(JSONB, nullable=False)


class Job(Base):
    """Postgres-backed job queue (replaces RQ/Redis). Crash-safe: pending rows
    survive worker restarts; etag re-scan skips already-indexed photos."""
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fileid: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    args: Mapped[dict] = mapped_column(JSONB, nullable=False)  # path/name/link/mime
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
