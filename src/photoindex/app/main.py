"""FastAPI app: per-access unlock, rate-limited, cookie ticket, search UI."""
from __future__ import annotations

import base64
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import select

from ..config.settings import Settings
from ..crypto.encryption import decrypt_str
from ..crypto.keys import KdfParams, derive_k2, unwrap_dk
from ..crypto.tickets import TicketStore
from .db import get_session, init_db
from .keychain_store import load_key_chain
from .models import Photo

settings = Settings.from_env()
init_db(settings.database_url)

app = FastAPI(title="PhotoIndex")
templates = Jinja2Templates(directory=str(Path(__file__).parent.parent / "ui" / "templates"))
tickets = TicketStore(ttl_seconds=settings.ticket_ttl_seconds)

_unlock_attempts: dict[str, deque[float]] = defaultdict(deque)


class UnlockRequest(BaseModel):
    password: str
    vaultwarden_key_b64: str


def load_k1() -> bytes:
    return Path(settings.app_key_path).read_bytes()


def decode_k3(vaultwarden_key_b64: str) -> bytes:
    k3 = base64.b64decode(vaultwarden_key_b64, validate=True)
    if len(k3) != 32:
        raise ValueError("Vaultwarden key must decode to exactly 32 bytes")
    return k3


def _rate_limited(client_ip: str) -> bool:
    now = time.time()
    window = _unlock_attempts[client_ip]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= settings.unlock_rate_limit_per_minute:
        return True
    window.append(now)
    return False


def get_dk(request: Request) -> bytes | None:
    """Resolve the Data Key from the ticket cookie (in-memory only)."""
    token = request.cookies.get("pi_ticket")
    if not token:
        return None
    ticket = tickets.get(token)
    return ticket.dk if ticket else None


@app.get("/")
def index(request: Request, dk: bytes | None = Depends(get_dk)):
    if dk is None:
        return templates.TemplateResponse("index.html", {"request": request, "unlocked": False})
    rows = []
    with get_session() as db:
        for p in db.scalars(select(Photo).where(Photo.state == "indexed")).all():
            name = link = ""
            if p.payload:
                name = decrypt_str(p.payload.get("name_enc", ""), dk)
                link = decrypt_str(p.payload.get("link_enc", ""), dk)
            rows.append({"fileid": p.fileid, "name": name, "link": link, "state": p.state})
    return templates.TemplateResponse(
        "index.html", {"request": request, "unlocked": True, "photos": rows}
    )


@app.post("/unlock")
def unlock(req: UnlockRequest, request: Request, response: Response):
    client_ip = request.client.host if request.client else "unknown"
    if _rate_limited(client_ip):
        return {"ok": False, "error": "too many unlock attempts; wait a minute"}
    with get_session() as db:
        chain = load_key_chain(db)
    k1 = load_k1()
    k2 = derive_k2(req.password, KdfParams.from_dict(chain.kdf_params))
    try:
        dk = unwrap_dk(chain, k1, k2, decode_k3(req.vaultwarden_key_b64))
    except ValueError:
        return {"ok": False, "error": "unlock failed: wrong password or Vaultwarden key"}
    ticket = tickets.issue(dk)
    resp = RedirectResponse(url="/", status_code=303)
    resp.set_cookie("pi_ticket", ticket.token, httponly=True, samesite="lax",
                    max_age=settings.ticket_ttl_seconds, secure=False)  # localhost/tailscale only
    return resp


@app.post("/logout")
def logout(response: Response, request: Request):
    token = request.cookies.get("pi_ticket")
    if token:
        tickets.revoke(token)
    resp = RedirectResponse(url="/", status_code=303)
    resp.delete_cookie("pi_ticket")
    return resp


from .pages import router as pages_router  # noqa: E402  (after all defs: pages imports get_dk)
app.include_router(pages_router)
