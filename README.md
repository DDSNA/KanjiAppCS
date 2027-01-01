# PhotoIndex

Single-user, self-hosted service that indexes a large (10,000+) photo library on
a **Nextcloud** server and maintains a **fully encrypted** database of files,
people in photos, NSFW classifications, and suggested photo groups.

It is a metadata + tagging layer over Nextcloud — **not a gallery**. Photos are
viewed on Nextcloud; PhotoIndex provides only a searchable index with direct
links. It never writes anything back to Nextcloud.

## Features

- **Encrypted everything**: filenames, paths, links, EXIF (incl. GPS), person
  names, NSFW labels, face/CLIP embeddings — all AES-256-GCM ciphertext under a
  Data Key. Only opaque IDs, etags, timestamps, and state flags are plaintext.
- **Triple-layer unlock**: all three of app key (private volume), your password
  (Argon2id), and a Vaultwarden-stored secret are required per access. Losing
  any one is unrecoverable **by design**. No key material ever touches disk.
- **Read-only Nextcloud sync**: incremental by etag, zero write-back; deleted
  files cascade-purge all derived rows (right to erasure).
- **Local-only AI**: face detection/embeddings (InsightFace), NSFW (NudeNet),
  image embeddings (OpenCLIP), EXIF — all on CPU, nothing leaves your
  infrastructure.
- **People & groups**: cosine face matching + DBSCAN clusters with naming UI;
  group suggestions from CLIP similarity + EXIF time/GPS + face co-occurrence.
- **Search**: filter by person, group, date range; NSFW hidden by default with
  per-photo override.
- **Crash-safe job queue** in Postgres (no Redis needed); localhost/Tailscale
  only, no public ingress.

## Quickstart

```bash
cp .env.example .env          # fill in POSTGRES_PASSWORD + Nextcloud creds
docker compose -f deploy/docker-compose.yml up --build -d
# first run: create K1/K3 + set password (see docs/DEPLOY.md key ceremony)
# open http://127.0.0.1:8000 and unlock with password + Vaultwarden key
```

Full walkthrough: **[docs/GUIDE.md](docs/GUIDE.md)** · Deployment & key
ceremony: **[docs/DEPLOY.md](docs/DEPLOY.md)** · Privacy:
**[docs/PRIVACY.md](docs/PRIVACY.md)**

## Stack

Python · FastAPI · HTMX/Jinja · Postgres (+pgvector, reserved) · SQLAlchemy ·
Postgres-backed job queue · Docker Compose

## Layout

```
src/photoindex/
  app/        FastAPI app, DB models, unlock flow, pages
  crypto/     AES-256-GCM encryption, key hierarchy, tickets
  scanner/    Nextcloud WebDAV read-only sync (etag upsert, tombstones, job enqueue)
  workers/    analysis pipeline + Postgres-queue runner
  matching/   cosine face matching, DBSCAN people/groups
  ui/         Jinja templates
deploy/       docker-compose.yml
tests/        crypto, scanner, matching tests
docs/         GUIDE.md, DEPLOY.md, PRIVACY.md, THIRD_PARTY_NOTICES.md
```

## Development

```bash
python3 -m compileall src tests
python3 -m pytest tests/ -q     # after: pip install -r requirements.txt
```

CI runs compile + tests on every PR.
