"""Roundtrip tests for the encryption + key hierarchy."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from photoindex.crypto.encryption import decrypt, decrypt_str, encrypt, encrypt_str, generate_key
from photoindex.crypto.keys import (
    KeyChain,
    derive_k2,
    generate_app_key,
    generate_data_key,
    generate_vaultwarden_secret,
    new_kdf_params,
    unwrap_dk,
    wrap_chain,
)


def test_encrypt_decrypt_roundtrip():
    key = generate_key()
    blob = encrypt(b"hello photo", key)
    assert decrypt(blob, key) == b"hello photo"
    assert decrypt_str(encrypt_str("héllo wörld", key), key) == "héllo wörld"


def test_wrong_key_fails():
    key = generate_key()
    blob = encrypt(b"secret", key)
    try:
        decrypt(blob, generate_key())
    except ValueError:
        return
    raise AssertionError("decryption with wrong key should fail")


def test_key_chain_roundtrip():
    dk = generate_data_key()
    k1 = generate_app_key()
    k3 = generate_vaultwarden_secret()
    params = new_kdf_params()
    k2 = derive_k2("correct horse battery staple", params)
    chain = wrap_chain(dk, k1, k2, k3)
    chain.kdf_params = params.to_dict()
    recovered = unwrap_dk(chain, k1, k2, k3)
    assert recovered == dk


def test_key_chain_wrong_password_fails():
    dk = generate_data_key()
    k1 = generate_app_key()
    k3 = generate_vaultwarden_secret()
    params = new_kdf_params()
    k2 = derive_k2("right", params)
    chain = wrap_chain(dk, k1, k2, k3)
    wrong_k2 = derive_k2("wrong", params)
    try:
        unwrap_dk(chain, k1, wrong_k2, k3)
    except ValueError:
        return
    raise AssertionError("unlock with wrong password should fail")
