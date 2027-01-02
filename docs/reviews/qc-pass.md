# QC pass — overlooked-bug hunt (multiple review lenses)

Lenses: API contract vs. templates, state/concurrency, job lifecycle, correctness/edge cases, test coverage.

## Bugs found & fixed (commit 959c109)

1. **`/unlock` 422** — HTML form posts form-encoded, endpoint expected a JSON
   body. Now takes `Form(...)` fields; errors redirect to `/?error=...`.
2. **`TicketStore.get` missing** — the single-use refactor removed `get()`, but
   `main.py:get_dk` calls it → every unlocked request would 500. Restored `get()`
   for request-scoped reads within the TTL; `consume()` kept for one-shot ops.
3. **Date filters leaked undated photos** — photos without EXIF date passed
   `date_from`/`date_to` filters; now excluded when a date filter is set.
4. **Tombstoned photos left queued jobs** — worker would analyze deleted files.
   Tombstone now deletes `jobs` rows for the fileid.
5. **Failed jobs never retried** — claim only picked `pending`. Failed jobs now
   requeue while `attempts < MAX_ATTEMPTS`; args wiped only on final failure/done.
6. **Re-analysis duplicated Face rows** — etag change re-added faces without
   deleting old ones. Now deletes existing faces first.
7. **`/people/cluster` created Persons but never linked faces** — auto-match
   was dead. Now writes `PhotoPerson` rows with cosine-to-centroid confidence.
8. **Unlock before setup 500'd** — now returns a friendly "run setup" redirect.

## Test coverage added
`tests/test_qc.py`: ticket single-use/expiry, `mark_job` wipe+requeue lifecycle,
`resolve_args` plaintext+encrypted, tombstone-removes-jobs. All run in CI;
ticket tests verified locally.

## Reviewed, no bug found
- `claim_next_job` detached-instance risk is avoided by `expire_on_commit=False`.
- Rate limiter counts failed attempts (intended); unbounded per-IP dict is
  acceptable for single-user localhost.
- `nextcloud._walk` recursion is safe (DAV has no symlink cycles).
