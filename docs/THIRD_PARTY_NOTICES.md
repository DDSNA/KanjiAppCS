# THIRD_PARTY_NOTICES.md — PhotoIndex

## Libraries

| Component | License |
|---|---|
| nc_py_api (Nextcloud API client) | BSD-3 |
| FastAPI / Uvicorn | MIT |
| SQLAlchemy / psycopg | MIT |
| Redis / RQ | BSD / MIT |
| cryptography | Apache-2.0 / BSD-3 |
| argon2-cffi | Apache-2.0 / BSD-3 |
| httpx | BSD-3 |

## AI models (phase 2+, all local CPU inference)

| Model | License | Note |
|---|---|---|
| InsightFace buffalo_l | MIT code; models non-commercial | Personal use only; dlib/OpenCV-Zoo is the swap path if scope changes |
| NudeNet (bundled ONNX) | AGPL-3.0 | Fine for private deployment |
| OpenCLIP ViT-B/32 | MIT | Image embeddings |
| scikit-learn DBSCAN | BSD-3 | Face clustering / grouping |
| EXIFTool / exif | GPL-2+ / Artistic | EXIF extraction |

All models run locally; no data is sent to any external service.
