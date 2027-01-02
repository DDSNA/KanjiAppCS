# Phase 1 Review — four specialized reviewers

Scope: commit 23d8164 (Phase 1 skeleton + security core). Reviewers run as
focused passes: Security/Crypto, Privacy, Architecture, Spec-compliance.

## Reviewer 1 — Security / Crypto

**Critical (fixed):**
- `main.py` derived K3 by truncating/padding the typed string (`[:32].ljust(32, b"\0")`)
  — low-entropy, silently accepts anything. Now K3 must be base64 decoding to
  exactly 32 bytes (`decode_k3`).
- `unlock` accepted the wrapped key chain from the client. Now the chain is
  loaded server-side (`load_key_chain`), client sends only password + K3.
- Broken `__import__("src.photoindex.crypto.keys", ...)` replaced with a real import.
- Missing `Dockerfile` while compose used `build: ..` — added.
- Hardcoded DB password in compose — now `${POSTGRES_PASSWORD}` env.

**Important (noted):**
- No rate limiting on `/unlock` — add before any non-localhost exposure.
- Ticket store is per-process; run a single uvicorn worker until Redis-backed.
- Ticket token returned in JSON body; move to HttpOnly cookie when UI lands.

**OK:** AES-256-GCM with fresh 12-byte nonce per call; wrong-key → ValueError;
Argon2id 64MB/t=3/p=1; no key material on disk.

## Reviewer 2 — Privacy

**Fixed:** docs/PRIVACY.md and docs/THIRD_PARTY_NOTICES.md added (spec requires
them shipped in repo).

**OK:** plaintext columns limited to fileid/etag/timestamps/state; etag is an
opaque hash per spec; no filenames or person names in any log path yet;
compose binds all services to 127.0.0.1.

**Watch:** encrypted scratch cache for photo bytes + systemd/tmpfiles wipe rule
must land with phase 2 workers.

## Reviewer 3 — Architecture / Correctness

**Critical (fixed):**
- Missing `__init__.py` in all packages — added.
- `ui/templates/index.html` missing; `/` would 500 — added minimal unlock page.
- `worker` service referenced nonexistent `photoindex.workers.runner` — expected
  in phase 2, noted in README.

**Important (noted):**
- `scan()` loads all Photo rows into memory; fine at 10k+, paginate beyond ~100k.
- Cascade delete relies on DB-level `ON DELETE CASCADE` — correct, keep FK
  constraints as the enforcement point (not ORM cascade).

## Reviewer 4 — Spec compliance

**Critical (fixed):**
- Tickets were reusable within TTL; spec 4.3 says single-use → `consume()`
  now revokes on first use.
- Setup ceremony (generate DK/K1/K3, set password, store W1/W2/W3) was absent →
  `app/setup.py::run_setup` added, K1 written 0600.

**OK:** triple-layer hierarchy, per-access unlock, etag incremental sync,
right-to-erasure cascade, localhost-only binding, zero write-back to Nextcloud.

**Deferred by design:** face/NSFW/CLIP workers (phase 2), people clusters (3),
groups (4), encrypted backups Makefile (5).

## Reviewer pass 2 — phases 2-5 code

**Critical (fixed):**
- Circular import: `main.py` imported `pages` at line 30 while `pages` imports
  `get_dk` from `main` (defined line 60) → ImportError at app startup. Router
  include moved to end of `main.py`; verified via AST ordering check.

**Important (fixed):**
- `Face` rows all stored the whole faces-list blob; clustering would break.
  Now each `Face` row carries its own encrypted `face_enc` (bbox + embedding).
- `dk=None` guards added to `/people/{id}/name` and `/groups/suggest`.

**Noted:** rate-limit dict grows per-IP (bounded in practice for single-user);
`init_db` runs at import time (requires env vars — fine for the container).
