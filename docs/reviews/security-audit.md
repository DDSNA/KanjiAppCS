# Security audit — data leak investigation

Scope: full `src/` + `deploy/` on master. Question: can indexed data (filenames,
paths, links, EXIF/GPS, person names, NSFW labels, face/CLIP embeddings, key
material) leak?

## Finding 1 — FIXED: plaintext job args in the `jobs` table
`Job.args` stored path/name/link/mime as **plaintext JSONB** and rows persisted
after completion — a real leak of filenames/paths into the DB, violating the
spec's plaintext-column rule.
**Fix:** unlocked scans encrypt args (`args_enc` under DK); the worker decrypts
in memory; args are wiped (`{}`) on done/failed in all cases.

## Finding 2 — FIXED: batch DK exposed via environment
`PHOTOINDEX_DK_B64` was readable from `/proc/<pid>/environ` and `docker inspect`.
**Fix:** worker now reads the DK from **stdin** (preferred, never on disk/env);
env remains only as a documented fallback.

## Finding 3 — mitigated: error strings persisted
Worker error text is now truncated to 500 chars before storing, so an exception
message can't carry plaintext payload into the DB.

## Checked — no leak found
- **Logging**: no logging/print anywhere in `src/` → nothing to leak via logs.
  (Spec wants PII-free access logging — TODO, add deliberately.)
- **Error responses**: FastAPI debug off; `/unlock` returns a generic message and
  is rate-limited per IP (5/min); no traceback or plaintext echoed to clients.
- **Plaintext columns**: only IDs, Nextcloud fileid, etag (opaque hash — spec-
  approved), timestamps, state flags, join-table FK ids/confidence. All
  user-derived fields are `*_enc` AES-256-GCM blobs.
- **Key material**: DK/K1/K2/K3/tickets never written to disk; ticket cookie is
  HttpOnly + SameSite=Lax, 30 s TTL, revoked on logout/expiry; single-use.
  `secure=False` is accepted (localhost/Tailscale only — Tailscale provides the
  outer TLS).
- **Scratch cache**: photo bytes held encrypted in memory, wiped per job;
  tmpfiles rule cleans crash residue (docs/DEPLOY.md).
- **Transport**: Nextcloud client enforces HTTPS (`verify=True`); app binds
  127.0.0.1 only; no public ingress, no external CDN assets.
- **Injection**: SQLAlchemy ORM (parameterized), Jinja autoescaping on, no CORS.
- **Repo hygiene**: `.env` gitignored, no secrets or backups tracked, DB
  password from env, backups are `pg_dump | gpg --symmetric`.
- **Brute force**: Argon2id (64 MB, t=3) + rate limit on unlock; wrong-layer
  unlock fails with a generic error.

## Residual risks (accepted, documented)
- Ticket token grants DK access for ≤30 s if the cookie leaks (XSS surface is
  minimal: zero external assets).
- Env-fallback DK path still visible in `/proc` if used — prefer stdin.
- DB volume must be encrypted at rest (LUKS) per spec; host snapshots caveat in
  DEPLOY.md.
