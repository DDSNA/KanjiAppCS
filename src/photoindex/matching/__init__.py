"""In-memory matching: people (faces) and groups. pgvector is unusable on
ciphertext, so similarity runs in memory (~50 MB of vectors at 10k+ photos)."""
