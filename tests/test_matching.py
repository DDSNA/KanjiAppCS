"""Pure-python tests for matching math (no sklearn/numpy needed)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from photoindex.matching.people import cosine, match_named
from photoindex.matching.groups import time_gap_score, gps_score, pair_signal


def test_cosine_identical():
    assert abs(cosine([1.0, 0.0], [1.0, 0.0]) - 1.0) < 1e-9


def test_cosine_orthogonal():
    assert abs(cosine([1.0, 0.0], [0.0, 1.0])) < 1e-9


def test_match_named_threshold():
    named = {7: [1.0, 0.0, 0.0]}
    pid, score = match_named([0.9, 0.1, 0.0], named, threshold=0.45)
    assert pid == 7 and score > 0.45
    pid, _ = match_named([0.0, 1.0, 0.0], named, threshold=0.45)
    assert pid is None


def test_time_gap_score():
    a = {"EXIF DateTimeOriginal": "2024-01-01T10:00:00"}
    b = {"EXIF DateTimeOriginal": "2024-01-01T11:00:00"}
    assert 0.0 < time_gap_score(a, b) < 1.0
    c = {"EXIF DateTimeOriginal": "2024-01-02T10:00:00"}
    assert time_gap_score(a, c) == 0.0


def test_gps_score():
    assert gps_score("52.5, 13.4", "52.5, 13.4") == 1.0
    assert gps_score("52.5, 13.4", "48.1, 11.6") < 1.0  # Berlin vs Munich
    assert gps_score("bad", "data") == 0.0


def test_pair_signal_bounds():
    s = pair_signal([1.0, 0.0], [1.0, 0.0], {}, {}, shared_people=2)
    assert 0.0 <= s <= 1.0
