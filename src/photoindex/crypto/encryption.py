"""AES-256-GCM authenticated encryption helpers.

Every encrypted blob is stored as a URL-safe base64 string of the form:
    v1:<nonce_b64>:<ciphertext_b64>
where nonce is 12 random bytes, unique per encrypt call (never reused).
"""
from __future__ import annotations

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VERSION = "v1"
NONCE_SIZE = 12
KEY_SIZE = 32


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _b64d(data: str) -> bytes:
    return base64.urlsafe_b64decode(data.encode("ascii"))


def generate_key() -> bytes:
    """Return a fresh random 256-bit key."""
    return os.urandom(KEY_SIZE)


def encrypt(plaintext: bytes, key: bytes) -> str:
    """Encrypt plaintext with AES-256-GCM under key. Returns the v1 blob string."""
    if len(key) != KEY_SIZE:
        raise ValueError("key must be 32 bytes")
    nonce = os.urandom(NONCE_SIZE)
    ct = AESGCM(key).encrypt(nonce, plaintext, None)
    return f"{VERSION}:{_b64e(nonce)}:{_b64e(ct)}"


def decrypt(blob: str, key: bytes) -> bytes:
    """Decrypt a v1 blob string. Raises ValueError on tampering or bad format."""
    try:
        version, nonce_b64, ct_b64 = blob.split(":")
        if version != VERSION:
            raise ValueError(f"unsupported blob version: {version}")
        nonce = _b64d(nonce_b64)
        ct = _b64d(ct_b64)
    except Exception as exc:
        raise ValueError(f"malformed blob: {exc}") from exc
    try:
        return AESGCM(key).decrypt(nonce, ct, None)
    except InvalidTag as exc:
        raise ValueError("decryption failed: wrong key or tampered blob") from exc


def encrypt_str(text: str, key: bytes) -> str:
    return encrypt(text.encode("utf-8"), key)


def decrypt_str(blob: str, key: bytes) -> str:
    return decrypt(blob, key).decode("utf-8")
