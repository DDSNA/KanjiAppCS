"""People matching: cosine similarity against named people, DBSCAN clusters
for unmatched faces (spec 6.3). Default cosine threshold 0.45, tunable."""
from __future__ import annotations

import json
import math

DEFAULT_THRESHOLD = 0.45


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def match_named(embedding: list[float], named: dict[int, list[float]],
                threshold: float = DEFAULT_THRESHOLD) -> tuple[int | None, float]:
    """Return (person_id, confidence) of the best match above threshold."""
    best_id, best_score = None, 0.0
    for pid, emb in named.items():
        score = cosine(embedding, emb)
        if score > best_score:
            best_id, best_score = pid, score
    if best_score >= threshold:
        return best_id, best_score
    return None, best_score


def cluster_faces(embeddings: list[list[float]], eps: float = 0.55, min_samples: int = 2) -> list[int]:
    """DBSCAN over face embeddings. Returns a cluster label per embedding (-1 = noise)."""
    from sklearn.cluster import DBSCAN  # lazy: heavy dep
    labels = DBSCAN(metric="cosine", eps=eps, min_samples=min_samples).fit_predict(embeddings)
    return [int(x) for x in labels]


def parse_faces(payload_faces_enc: str, dk: bytes) -> list[dict]:
    from ..crypto.encryption import decrypt_str
    return json.loads(decrypt_str(payload_faces_enc, dk))
