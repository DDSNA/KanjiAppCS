# PRIVACY.md — PhotoIndex

PhotoIndex is a single-user, self-hosted metadata index over a personal
Nextcloud photo library. Privacy is a core design constraint, not a feature.

## Data handling

- **Nothing leaves your infrastructure.** All inference (face detection,
  NSFW classification, embeddings) runs locally on CPU. No external AI APIs.
- **Zero write-back to Nextcloud.** The app uses a dedicated read-only app
  password; all tags/labels live exclusively in PhotoIndex's encrypted DB.
- **Full payload encryption.** Filenames, paths, links, EXIF (incl. GPS),
  person names, NSFW labels, face/CLIP embeddings are stored as AES-256-GCM
  ciphertext under a Data Key. Only opaque IDs, Nextcloud fileids, etags,
  timestamps, and processing flags are plaintext.
- **Triple-layer unlock.** The Data Key is wrapped by three independent keys
  (app key on private volume, Argon2id password, Vaultwarden secret). All
  three are required per access; losing any one is unrecoverable by design.
- **No key material on disk.** Passwords, Vaultwarden keys, tickets, and the
  Data Key exist only in memory during an unlocked session.

## Biometric & sensitive data

Face embeddings are biometric data and NSFW labels are sensitive inferences.
They are encrypted at rest and never exported. Deleting a photo from
Nextcloud cascade-purges all derived rows (right to erasure).

## Logging

Access logs exclude filenames and person names. Auth failures are logged
without credentials.

## Exposure

The app binds to localhost / Tailscale only. There is no public ingress.
Database and backups are encrypted at rest (see deployment docs).
