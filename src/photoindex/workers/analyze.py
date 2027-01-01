"""Per-photo analysis pipeline (spec 6.2).

Download bytes -> EXIF -> InsightFace faces/embeddings -> NudeNet label ->
CLIP embedding -> encrypt everything into the payload -> wipe cache.

Heavy ML imports are lazy so the module loads without the models installed.
Target: ~0.5-2 s/photo on CPU.
"""
from __future__ import annotations

import io
import json
from typing import Any

from ..crypto.encryption import encrypt_str


def extract_exif(data: bytes) -> dict[str, Any]:
    import exifread  # lazy
    tags = exifread.process_file(io.BytesIO(data), details=False)
    out: dict[str, Any] = {}
    for key in ("EXIF DateTimeOriginal", "EXIF DateTimeDigitized", "GPS GPSLatitude", "GPS GPSLongitude"):
        if key in tags:
            out[key] = str(tags[key])
    return out


def detect_faces(data: bytes) -> list[dict[str, Any]]:
    """InsightFace buffalo_l: returns [{bbox, embedding}] (CPU)."""
    import numpy as np  # lazy
    from insightface.app import FaceAnalysis
    app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=0, det_size=(640, 640))
    img = np.frombuffer(data, np.uint8)
    import cv2
    frame = cv2.imdecode(img, cv2.IMREAD_COLOR)
    faces = app.get(frame)
    return [{"bbox": [float(x) for x in f.bbox], "embedding": f.embedding.tolist()} for f in faces]


def classify_nsfw(data: bytes) -> dict[str, Any]:
    """NudeNet bundled ONNX on CPU."""
    import numpy as np
    import cv2
    from nudenet import NudeDetector
    detector = NudeDetector()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    results = detector.detect(img)
    label, score = "safe", 0.0
    for r in results:
        if r["score"] > score:
            label, score = r["class"], float(r["score"])
    return {"label": label, "score": score}


def clip_embedding(data: bytes) -> list[float]:
    """OpenCLIP ViT-B/32 image embedding (CPU)."""
    import numpy as np
    import torch
    import open_clip
    from PIL import Image
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
    model.eval()
    img = Image.open(io.BytesIO(data)).convert("RGB")
    with torch.no_grad():
        feats = model.encode_image(preprocess(img).unsqueeze(0))
    return (feats[0] / feats[0].norm()).tolist()


def build_payload(dk: bytes, *, path: str, name: str, link: str, mime: str,
                  exif: dict, faces: list[dict], nsfw: dict, clip: list[float]) -> dict:
    """Encrypt every user-derived field into the payload blob."""
    return {
        "path_enc": encrypt_str(path, dk),
        "name_enc": encrypt_str(name, dk),
        "link_enc": encrypt_str(link, dk),
        "mime_enc": encrypt_str(mime, dk),
        "exif_enc": encrypt_str(json.dumps(exif), dk),
        "faces_enc": encrypt_str(json.dumps(faces), dk),
        "nsfw_enc": encrypt_str(json.dumps(nsfw), dk),
        "clip_enc": encrypt_str(json.dumps(clip), dk),
    }
