# PhotoIndex

Single-user, self-hosted Python service that indexes a large (10,000+) photo
library on a Nextcloud server and maintains a fully encrypted database of files,
people, NSFW classifications, and suggested photo groups. It is a metadata +
tagging layer over Nextcloud — not a gallery. Files are viewed on Nextcloud;
PhotoIndex provides only a searchable index with direct links.

## Status

Phase 1 (skeleton + security core) in progress on `vibe/` branch.

## Stack

Python · FastAPI · HTMX/Jinja · Postgres + pgvector · Postgres job queue · SQLAlchemy · Docker Compose

## Security model (summary)

Triple-layer key hierarchy — all three required, none sufficient alone:

- **DK** (Data Key, random 256-bit) encrypts all payload data (AES-256-GCM).
- **K1** app key on the private config volume wraps DK → `W1`
- **K2** = Argon2id(user password) wraps DK → `W2` (password never stored)
- **K3** Vaultwarden-stored secret wraps DK → `W3`

Per-access unlock composes DK in memory and issues a single-use, 30-second
in-memory ticket. No key material, ticket, or DK ever touches disk.
Zero write-back to Nextcloud (read-only app password). Binds to localhost only.

## Layout

```
src/photoindex/
  app/        FastAPI app, DB models, unlock flow
  crypto/     AES-256-GCM encryption, key hierarchy, tickets
  scanner/    Nextcloud OCS/WebDAV read-only sync (upsert by etag, tombstones)
  workers/    analysis jobs polled from the Postgres jobs table (face / NSFW / CLIP / EXIF) — phase 2+
  ui/         HTMX/Jinja templates
deploy/       docker-compose.yml
tests/        crypto + scanner tests
```

## Run (phase 1)

```bash
cd deploy && docker compose up --build
```

App on http://127.0.0.1:8000 — unlock page first, then encrypted file index.

## Docs

See `docs/` for PRIVACY.md, THIRD_PARTY_NOTICES.md, key ceremony, and backup/rotation.
