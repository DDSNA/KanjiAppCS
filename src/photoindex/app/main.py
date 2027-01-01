"""FastAPI application entrypoint (Phase 1: unlock + encrypted file index)."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates

from ..crypto.keys import (
    KeyChain,
    derive_k2,
    generate_app_key,
    new_kdf_params,
    unwrap_dk,
)
from ..crypto.tickets import TicketStore

APP_KEY_PATH = Path(os.environ.get("PHOTOINDEX_APP_KEY_PATH", "/run/photoindex/app.key"))

app = FastAPI(title="PhotoIndex")
templates = Jinja2Templates(directory=str(Path(__file__).parent.parent / "ui" / "templates"))
tickets = TicketStore()


def load_k1() -> bytes:
    return APP_KEY_PATH.read_bytes()


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/unlock")
def unlock(password: str, vaultwarden_key: str, chain: KeyChain):
    """Compose DK from all three layers and issue a single-use ticket."""
    k1 = load_k1()
    params = __import__("src.photoindex.crypto.keys", fromlist=["KdfParams"]).KdfParams.from_dict(chain.kdf_params)
    k2 = derive_k2(password, params)
    k3 = vaultwarden_key.encode("utf-8")[:32].ljust(32, b"\0")
    try:
        dk = unwrap_dk(chain, k1, k2, k3)
    except ValueError:
        return {"ok": False, "error": "unlock failed: wrong password or Vaultwarden key"}
    ticket = tickets.issue(dk)
    return {"ok": True, "ticket": ticket.token, "expires_in": 30}
