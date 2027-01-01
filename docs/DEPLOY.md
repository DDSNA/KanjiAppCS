# DEPLOY.md — PhotoIndex

## Key ceremony (first run)

1. `docker compose up` (deploy/) — app expects `PHOTOINDEX_APP_KEY_PATH` on the
   private `app-config` volume.
2. Run setup once: generates DK, writes K1 (0600) to the config volume, prints
   K3 **once** — store it as a Vaultwarden item (self-hosted, `BW_URL` + `bw unlock`
   → `BW_SESSION`), sets your password → K2 (Argon2id), stores W1/W2/W3 in `key_chain`.
3. **Losing any of K1/K2/K3 = permanent data loss.** Keep the Vaultwarden item
   backed up; keep the config volume on an encrypted disk.

## Key rotation

Rotating any Ki re-wraps only the chain (W1/W2/W3); DK and data are untouched.
Use `make` targets / `app/setup.py` helpers; never re-encrypt payloads.

## Crash residue

`deploy/photoindex-tmpfiles.conf` (systemd tmpfiles) wipes the scratch dir on boot:

```
w /run/photoindex/scratch 0700 root root -
```

The scratch cache is in-memory per job; this rule only cleans crash residue.

## Backups

`make backup` → `pg_dump | gpg --symmetric` into `backups/` (DB volume itself
should be on LUKS/encrypted volume). `make restore FILE=...` reverses it.

## Exposure

All services bind 127.0.0.1; expose only via Tailscale/VPN. No public ingress.
