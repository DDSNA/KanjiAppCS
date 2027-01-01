"""Persist/load the wrapped key chain (key_chain table). Server-side only."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..crypto.keys import KeyChain
from .models import KeyChainRow


def store_key_chain(db: Session, chain: KeyChain) -> None:
    row = db.scalar(select(KeyChainRow))
    if row is None:
        row = KeyChainRow(w1=chain.w1, w2=chain.w2, w3=chain.w3, kdf_params=chain.kdf_params)
        db.add(row)
    else:
        row.w1, row.w2, row.w3, row.kdf_params = chain.w1, chain.w2, chain.w3, chain.kdf_params
    db.commit()


def load_key_chain(db: Session) -> KeyChain:
    row = db.scalar(select(KeyChainRow))
    if row is None:
        raise RuntimeError("key chain not initialized; run setup first")
    return KeyChain(w1=row.w1, w2=row.w2, w3=row.w3, kdf_params=row.kdf_params)
