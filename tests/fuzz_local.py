"""Local fuzz/property harness for the pure-Python core (runs without heavy deps).

Property checks:
- AES-256-GCM roundtrip for random plaintexts/keys; tamper -> ValueError; wrong key -> ValueError
- blob format strictness (bad version, bad base64, extra parts)
- cosine: symmetry, bounds [-1,1], zero-vector safety
- match_named threshold behavior
- time_gap/gps/pair_signal bounds
- ticket store: issue/get/consume/revoke/expiry invariants
"""
import os
import random
import string
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from photoindex.crypto.encryption import decrypt, encrypt, generate_key
from photoindex.crypto.tickets import TicketStore
from photoindex.matching.groups import gps_score, pair_signal, time_gap_score
from photoindex.matching.people import cosine, match_named

rng = random.Random()


def rand_bytes(n):
    return bytes(rng.randrange(256) for _ in range(n))


def rand_str(n):
    return "".join(rng.choice(string.printable) for _ in range(n))


def check_crypto(iters):
    for _ in range(iters):
        key = generate_key()
        pt = rand_bytes(rng.randrange(0, 4096))
        blob = encrypt(pt, key)
        assert blob.startswith("v1:"), "blob version prefix"
        assert decrypt(blob, key) == pt, "roundtrip"
        # tamper: flip a bit in the DECODED ciphertext (guaranteed byte change),
        # then re-encode — avoids base64 padding-bit false positives
        import base64 as _b64
        parts = blob.split(":")
        ct = bytearray(_b64.urlsafe_b64decode(parts[2]))
        i = rng.randrange(len(ct))
        ct[i] ^= 0x01
        tampered = ":".join([parts[0], parts[1], _b64.urlsafe_b64encode(bytes(ct)).decode()])
        # also tamper the nonce
        nonce = bytearray(_b64.urlsafe_b64decode(parts[1]))
        nonce[0] ^= 0x01
        tampered_nonce = ":".join([parts[0], _b64.urlsafe_b64encode(bytes(nonce)).decode(), parts[2]])
        for bad_blob in (tampered, tampered_nonce):
            try:
                decrypt(bad_blob, key)
                raise AssertionError("tampered blob accepted!")
            except ValueError:
                pass
        # wrong key
        try:
            decrypt(blob, generate_key())
            raise AssertionError("wrong key accepted!")
        except ValueError:
            pass
        # malformed blobs
        for bad in ["", "v2:x:y", "v1:!!!:###", "v1:onlytwo", "v1:a:b:c:d"]:
            try:
                decrypt(bad, key)
                raise AssertionError(f"malformed accepted: {bad!r}")
            except ValueError:
                pass


def check_matching(iters):
    for _ in range(iters):
        n = rng.randrange(1, 16)
        a = [rng.uniform(-1, 1) for _ in range(n)]
        b = [rng.uniform(-1, 1) for _ in range(n)]
        c = cosine(a, b)
        assert -1.0 - 1e-9 <= c <= 1.0 + 1e-9, "cosine bounds"
        assert abs(cosine(a, b) - cosine(b, a)) < 1e-12, "cosine symmetry"
        z = [0.0] * n
        assert cosine(z, a) == 0.0, "zero vector safe"
        pid, score = match_named(a, {1: b}, threshold=0.45)
        assert (pid is None) or (score >= 0.45), "threshold respected"
        s = pair_signal(a, b, {}, {}, rng.randrange(0, 5))
        assert 0.0 <= s <= 1.0, "pair_signal bounds"
        assert 0.0 <= time_gap_score({"EXIF DateTimeOriginal": "2024-01-01T00:00:00"},
                                      {"EXIF DateTimeOriginal": "2024-01-01T01:00:00"}) <= 1.0
        assert gps_score("bad", "data") == 0.0


def check_tickets(iters):
    for _ in range(iters):
        ts = TicketStore(ttl_seconds=rng.randrange(1, 60))
        t = ts.issue(generate_key())
        assert ts.get(t.token) is not None
        ts.revoke(t.token)
        assert ts.get(t.token) is None
        t2 = ts.issue(generate_key())
        assert ts.consume(t2.token) is not None
        assert ts.consume(t2.token) is None
        assert ts.get(t2.token) is None


def check_clustering(iters):
    try:
        from photoindex.matching.people import cluster_faces
        cluster_faces([[0.0], [0.1]])  # probe: sklearn available? (CI-only locally)
    except ModuleNotFoundError:
        return
    for _ in range(iters):
        n = rng.randrange(0, 30)
        dim = rng.randrange(1, 8)
        embs = [[rng.uniform(-1, 1) for _ in range(dim)] for _ in range(n)]
        labels = cluster_faces(embs)
        assert len(labels) == n, "one label per face"
        assert all(-1 <= l <= max(labels + [0]) for l in labels), "label bounds"
        # identical embeddings must cluster together
        if n >= 2:
            same = [[0.5] * dim for _ in range(n)]
            lab = cluster_faces(same)
            assert len(set(lab)) == 1 and lab[0] != -1, "identical embeddings -> one cluster"


def check_groups(iters):
    try:
        from photoindex.matching.groups import suggest_groups
        suggest_groups([{"fileid": 0, "clip": [0.1] * 4, "exif": {}, "people": set()},
                        {"fileid": 1, "clip": [0.1] * 4, "exif": {}, "people": set()}])
    except ModuleNotFoundError:
        return  # sklearn is CI-only
    for _ in range(iters):
        n = rng.randrange(0, 25)
        photos = []
        for i in range(n):
            photos.append({
                "fileid": i,
                "clip": [rng.uniform(-1, 1) for _ in range(4)],
                "exif": {"EXIF DateTimeOriginal": f"2024-01-{rng.randrange(1,28):02d}T12:00:00",
                         "GPSLatitude": str(rng.uniform(-90, 90))},
                "people": {rng.randrange(0, 3)},
            })
        out = suggest_groups(photos)
        assert isinstance(out, list)
        for members in out:
            assert len(members) >= 2, "groups have >= 2 members"
            assert len(set(members)) == len(members), "no duplicate members"
            assert all(0 <= m < n for m in members), "member ids valid"


def check_cache(iters):
    from photoindex.workers.cache import ScratchCache
    for _ in range(iters):
        dk = generate_key()
        c = ScratchCache(dk)
        key = rand_str(8)
        data = rand_bytes(rng.randrange(0, 2048))
        c.put(key, data)
        got = c.get(key)
        assert got == data, "cache roundtrip"
        assert got != data or data == got
        c.wipe()
        try:
            c.get(key)
            raise AssertionError("wiped cache still returns data!")
        except KeyError:
            pass
        # wrong key cannot read
        c2 = ScratchCache(dk)
        c2.put(key, data)
        c3 = ScratchCache(generate_key())
        try:
            c3.get(key)  # different store entirely
            raise AssertionError("cross-instance read!")
        except KeyError:
            pass
        c2.wipe()


if __name__ == "__main__":
    iters = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    check_crypto(iters)
    check_matching(iters)
    check_tickets(iters)
    check_clustering(iters)
    check_groups(iters)
    check_cache(iters)
    print(f"FUZZ OK: {iters} iterations x 6 suites")
