"""Group suggestions (spec 6.4): combine face co-occurrence, CLIP similarity,
and EXIF time/GPS proximity into a DBSCAN pass over photos."""
from __future__ import annotations

import math
from datetime import datetime

from .people import cosine


def time_gap_score(exif_a: dict, exif_b: dict, max_gap_hours: float = 4.0) -> float:
    """1.0 if both captured within max_gap_hours, decaying to 0."""
    try:
        ta = datetime.fromisoformat(exif_a.get("EXIF DateTimeOriginal", ""))
        tb = datetime.fromisoformat(exif_b.get("EXIF DateTimeOriginal", ""))
    except ValueError:
        return 0.0
    gap_h = abs((ta - tb).total_seconds()) / 3600.0
    if gap_h >= max_gap_hours:
        return 0.0
    return 1.0 - gap_h / max_gap_hours


def gps_score(gps_a: str, gps_b: str, max_km: float = 50.0) -> float:
    """Coarse haversine on parsed 'lat, lon' strings; 1.0 if within max_km."""
    try:
        la1, lo1 = map(float, gps_a.split(","))
        la2, lo2 = map(float, gps_b.split(","))
    except (ValueError, AttributeError):
        return 0.0
    p = math.pi / 180
    h = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    km = 2 * 6371 * math.asin(math.sqrt(h))
    if km >= max_km:
        return 0.0
    return 1.0 - km / max_km


def pair_signal(clip_a: list[float], clip_b: list[float],
                exif_a: dict, exif_b: dict, shared_people: int) -> float:
    """Combined 0..1 signal: CLIP similarity + time/GPS + face co-occurrence."""
    clip_sim = max(0.0, cosine(clip_a, clip_b))
    t = time_gap_score(exif_a, exif_b)
    g = gps_score(exif_a.get("GPS GPSLatitude", ""), exif_b.get("GPS GPSLatitude", ""))
    people = min(shared_people / 2.0, 1.0)
    return 0.5 * clip_sim + 0.2 * t + 0.2 * g + 0.1 * people


def suggest_groups(photos: list[dict], eps: float = 0.35, min_samples: int = 2) -> list[list[int]]:
    """photos: [{fileid, clip, exif, people:set}] -> list of suggested groups (fileid lists)."""
    from sklearn.cluster import DBSCAN  # lazy
    import numpy as np
    n = len(photos)
    if n == 0:
        return []
    dist = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            s = pair_signal(photos[i]["clip"], photos[j]["clip"],
                            photos[i]["exif"], photos[j]["exif"],
                            len(photos[i]["people"] & photos[j]["people"]))
            dist[i, j] = dist[j, i] = 1.0 - s
    labels = DBSCAN(metric="precomputed", eps=eps, min_samples=min_samples).fit_predict(dist)
    groups: dict[int, list[int]] = {}
    for idx, lab in enumerate(labels):
        if lab == -1:
            continue
        groups.setdefault(int(lab), []).append(photos[idx]["fileid"])
    return list(groups.values())
