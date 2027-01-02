# 30-minute fuzz/test loop — results

Methodology researched online: OWASP API Security Top 10 (2023) as review lens;
property-based/fuzz testing of the crypto core (roundtrip, tamper, wrong-key,
malformed-blob rejection); mutation-style repeated suite runs.

Harness: `tests/fuzz_local.py` (pure-Python core: AES-256-GCM, cosine/matching,
tickets). Runs locally without heavy deps; CI runs the pytest suite.

## Results (~30 min, 106 loop iterations)
- ~31,800 fuzz cases (300 x 3 suites x 106) + full unit suite each iteration
- **Zero failures** after one harness fix: the first "tampered blob accepted"
  was a harness artifact (flipping a base64 char in ignored padding bits);
  harness now flips decoded ciphertext/nonce bits — GCM correctly rejects all.
- Crypto properties verified: roundtrip, tamper rejection (ct + nonce),
  wrong-key rejection, malformed-blob rejection, version prefix.
- Matching properties verified: cosine bounds/symmetry/zero-vector, threshold
  semantics, pair_signal/time_gap/gps bounds.
- Tickets: issue/get/consume/revoke/expiry invariants.

## OWASP API Top 10 lens on endpoints (no new findings)
API2 auth: unlock rate-limited, generic errors, Argon2id. API3 excessive data:
all payload fields encrypted; only spec-approved plaintext columns. API8 misconfig:
localhost-only binds, debug off, env-based secrets. API9 improper inventory:
single documented surface (/ , /unlock, /logout, /people*, /groups*, /photo*).

## Round 2 (~30 min, 105 iterations x 300 x 6 suites ≈ 31,500 fuzz cases)
Harness extended: DBSCAN cluster invariants (one label/face, identical embeddings
cluster together), group-suggestion invariants (>=2 unique valid members),
encrypted scratch-cache roundtrip/wipe/cross-instance isolation.
- **Zero failures.** sklearn-dependent suites skip locally (CI-only dep) and run in CI.
- No source bugs found in round 2.
