"""Encrypted scratch store for downloaded photo bytes, keyed by DK.

Lives only in memory; wiped after every job. Systemd/tmpfiles cleans any
crash residue on disk (see docs/DEPLOY.md).
"""
from __future__ import annotations

from ..crypto.encryption import decrypt, encrypt


class ScratchCache:
    def __init__(self, dk: bytes):
        self._dk = dk
        self._store: dict[str, str] = {}  # fileid -> encrypted blob

    def put(self, fileid: str, data: bytes) -> None:
        self._store[fileid] = encrypt(data, self._dk)

    def get(self, fileid: str) -> bytes:
        blob = self._store.get(fileid)
        if blob is None:
            raise KeyError(f"no cached bytes for {fileid}")
        return decrypt(blob, self._dk)

    def wipe(self) -> None:
        self._store.clear()
