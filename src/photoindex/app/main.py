"""FastAPI application entrypoint (Phase 1: unlock + encrypted file index)."""
from __future__ import annotations

import base64
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from ..crypto.keys import KdfParams, KeyChain, derive_k2, unwrap_dk
from ..crypto.tickets import TicketStore

APP_KEY_PATH = Path(os.environ.get("PHOTOINDEX_APP_KEY_PATH", "/run/photoindex/app.key"))

app = FastAPI(title="PhotoIndex")
templates = Jinja2Templates(directory=str(Path(__file__).parent.parent / "ui" / "templates"))
tickets = TicketStore()


class UnlockRequest(BaseModel):
    password: str
    vaultwarden_key_b64: str  # K3: base64-encoded 32-byte Vaultwarden secret


def load_k1() -> bytes:
    return APP_KEY_PATH.read_bytes()


def load_key_chain() -> KeyChain:
    """Load the stored wrapped-key chain from the DB (never from the client)."""
    raise NotImplementedError("DB-backed key_chain load wired with SQLAlchemy session")


def decode_k3(vaultwarden_key_b64: str) -> bytes:
    """K3 must be exactly the 32-byte secret stored in Vaultwarden (base64)."""
    try:
        k3 = base64.b64decode(vaultwarden_key_b64, validate=True)
    except Exception as exc:
        raise ValueError("Vaultwarden key must be base64") from exc
    if len(k3) != 32:
        raise ValueError("Vaultwarden key must decode to exactly 32 bytes")
    return k3


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/unlock")
def unlock(req: UnlockRequest):
    """Compose DK from all three layers and issue a single-use ticket."""
    chain = load_key_chain()
    k1 = load_k1()
    params = KdfParams.from_dict(chain.kdf_params)
    k2 = derive_k2(req.password, params)
    try:
        k3 = decode_k3(req.vaultwarden_key_b64)
        dk = unwrap_dk(chain, k1, k2, k3)
    except ValueError:
        return {"ok": False, "error": "unlock failed: wrong password or Vaultwarden key"}
    ticket = tickets.issue(dk)
    return {"ok": True, "expires_in": tickets.ttl_seconds}
