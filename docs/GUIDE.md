# GUIDE.md — PhotoIndex setup, usage, operations

## 1. Prerequisites

- Docker + Compose
- A Nextcloud instance with a **dedicated read-only app password**
  (Nextcloud → Settings → Security → App passwords; grant only read access)
- A self-hosted **Vaultwarden** (Bitwarden-compatible) instance for the K3 key
- 4+ CPU cores recommended for the initial index (~0.5–2 s/photo, ~1 day for 10k)

## 2. Configure

```bash
cp .env.example .env
```

Fill in: `POSTGRES_PASSWORD`, `NEXTCLOUD_URL`, `NEXTCLOUD_USER`,
`NEXTCLOUD_APP_PASSWORD`. Never commit `.env`.

## 3. First run & key ceremony

```bash
docker compose -f deploy/docker-compose.yml up --build -d
```

Run the one-time setup (generates DK, writes K1 `0600` to the private
`app-config` volume, prints **K3 once**, sets your password → K2, stores
W1/W2/W3 in the `key_chain` table):

- Store the printed K3 as a Vaultwarden item immediately. **Losing K1, K2, or
  K3 = permanent data loss.**

## 4. Use

Open http://127.0.0.1:8000 (or via Tailscale). Each access requires:

1. **Password** (→ K2)
2. **Vaultwarden key** (base64 of the 32-byte K3)

→ a single-use, 30-second in-memory ticket unlocks the index.

- **Index**: search/filter by person, group, date range; NSFW hidden by
  default (`?nsfw=show` to include). Every row links straight to Nextcloud.
- **People** (`/people`): DBSCAN clusters of unmatched faces — name them;
  new photos auto-match above cosine 0.45.
- **Groups** (`/groups`): run suggestions; each member carries an encrypted
  provenance signal (mean pair similarity vs the group).
- **Photo detail** (`/photo/{fileid}`): faces, person assignments with
  confidence, NSFW label + override, group memberships.
- **Lock** (`POST /logout`) revokes the ticket immediately.

The scanner runs incrementally by etag; new/changed photos are enqueued as
rows in the `jobs` table and processed by the worker. Deleting a photo in
Nextcloud cascade-purges everything derived from it.

## 5. Operate

```bash
make backup                 # pg_dump | gpg --symmetric -> backups/
make restore FILE=...       # decrypt + restore
make up / make down         # compose shortcuts
```

- **Batch worker** (not started by default — it needs the DK):
  ```bash
  echo <DK_base64> | docker compose -f deploy/docker-compose.yml run --rm -T worker
  ```
  The worker reads the DK from **stdin** (never env/files; env `PHOTOINDEX_DK_B64`
  is a fallback), holds it in memory for the batch, and drops it on exit.
- Key rotation: re-wrap only the chain (W1/W2/W3); DK and data untouched —
  see `docs/DEPLOY.md`.
- Crash residue: `docs/DEPLOY.md` systemd tmpfiles rule wipes scratch on boot.

## 6. Develop

```bash
pip install -r requirements.txt
python3 -m compileall src tests
python3 -m pytest tests/ -q
```

CI (`.github/workflows/ci.yml`) runs compile + tests on every push/PR.
Review history: `docs/reviews/phase1-review.md`.
