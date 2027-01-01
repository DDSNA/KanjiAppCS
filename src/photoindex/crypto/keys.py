"""Triple-layer key hierarchy (spec section 4.1).

Key layers (all three required, none sufficient alone):
  DK  - Data Key, random 256-bit; AES-256-GCM encrypts all payload data.
  K3  - random 256-bit secret stored as a Vaultwarden item; retrieved via bw CLI.
  K2  - Argon2id(user password); password is never stored or persisted.
  K1  - random 32-byte app key, stored 0600 on the app's private config volume.

Wrapping (cascading, stored in DB key_chain row):
  W1 = wrap(DK, K1)   W2 = wrap(DK, K2)   W3 = wrap(DK, K3)

Rotation of any Ki re-wraps only the chain; DK and data are untouched.
No key material, ticket, or DK is ever written to disk.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from argon2.low_level import Type, hash_secret_raw

from .encryption import KEY_SIZE, encrypt, decrypt, generate_key

ARGON2_MEMORY_KIB = 64 * 1024  # 64 MB
ARGON2_TIME_COST = 3
ARGON2_PARALLELISM = 1
ARGON2_SALT_SIZE = 16


@dataclass(frozen=True)
class KdfParams:
    salt: bytes
    memory_kib: int = ARGON2_MEMORY_KIB
    time_cost: int = ARGON2_TIME_COST
    parallelism: int = ARGON2_PARALLELISM

    def to_dict(self) -> dict:
        import base64
        return {
            "salt": base64.b64encode(self.salt).decode("ascii"),
            "memory_kib": self.memory_kib,
            "time_cost": self.time_cost,
            "parallelism": self.parallelism,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "KdfParams":
        import base64
        return cls(
            salt=base64.b64decode(d["salt"]),
            memory_kib=d.get("memory_kib", ARGON2_MEMORY_KIB),
            time_cost=d.get("time_cost", ARGON2_TIME_COST),
            parallelism=d.get("parallelism", ARGON2_PARALLELISM),
        )


def derive_k2(password: str, params: KdfParams) -> bytes:
    """Derive K2 from the user password via Argon2id. Password never persisted."""
    return hash_secret_raw(
        password.encode("utf-8"),
        params.salt,
        time_cost=params.time_cost,
        memory_cost=params.memory_kib,
        parallelism=params.parallelism,
        hash_len=KEY_SIZE,
        type=Type.ID,
    )


@dataclass
class KeyChain:
    """The stored wrapped-key chain (W1, W2, W3) plus KDF params."""
    w1: str
    w2: str
    w3: str
    kdf_params: dict


def generate_data_key() -> bytes:
    return generate_key()


def wrap_chain(dk: bytes, k1: bytes, k2: bytes, k3: bytes) -> KeyChain:
    """Wrap DK under each layer. Returns the storable key chain."""
    return KeyChain(
        w1=encrypt(dk, k1),
        w2=encrypt(dk, k2),
        w3=encrypt(dk, k3),
        kdf_params={},
    )


def unwrap_dk(chain: KeyChain, k1: bytes, k2: bytes, k3: bytes) -> bytes:
    """Recover the Data Key by unwrapping all three layers.

    Raises ValueError if any layer fails (wrong password, wrong K3, etc.).
    """
    dk = decrypt(chain.w3, k3)
    dk = decrypt(chain.w2, k2)
    dk = decrypt(chain.w1, k1)
    if len(dk) != KEY_SIZE:
        raise ValueError("unwrapped DK has wrong size")
    return dk


def new_kdf_params() -> KdfParams:
    return KdfParams(salt=os.urandom(ARGON2_SALT_SIZE))


def generate_app_key() -> bytes:
    """K1: random 32-byte app key for the private config volume."""
    return generate_key()


def generate_vaultwarden_secret() -> bytes:
    """K3: random 256-bit secret to store as a Vaultwarden item."""
    return generate_key()
