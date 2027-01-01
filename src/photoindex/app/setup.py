"""First-run setup ceremony (spec section 4.1).

Generates DK, K1 (stored 0600 on the private config volume), K3 (with
instructions to store it in Vaultwarden), derives K2 from the user password
via Argon2id, and stores W1/W2/W3 + KDF params in the key_chain table.

Losing any of K1/K2/K3 is permanent data loss by design.
"""
from __future__ import annotations

import os
from pathlib import Path

from ..crypto.encryption import generate_key
from ..crypto.keys import (
    KdfParams,
    KeyChain,
    derive_k2,
    new_kdf_params,
    wrap_chain,
)


def run_setup(password: str, app_key_path: Path) -> tuple[KeyChain, bytes, bytes]:
    """Returns (key_chain_to_store, k1, k3).

    k1 is written 0600 to app_key_path; k3 must be stored by the user in
    Vaultwarden (printed once, never persisted by the app).
    """
    dk = generate_key()
    k1 = generate_key()
    k3 = generate_key()
    params: KdfParams = new_kdf_params()
    k2 = derive_k2(password, params)

    app_key_path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(app_key_path.parent, 0o700)
    app_key_path.write_bytes(k1)
    os.chmod(app_key_path, 0o600)

    chain = wrap_chain(dk, k1, k2, k3)
    chain.kdf_params = params.to_dict()
    return chain, k1, k3
