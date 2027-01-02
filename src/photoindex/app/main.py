"""FastAPI app: per-access unlock, rate-limited, cookie ticket, search UI."""
from __future__ import annotations

import base64
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, Form, Request, Response

app = FastAPI(title="PhotoIndex")
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select

from ..config.settings import Settings
from ..crypto.encryption import decrypt_str
from ..crypto.keys import KdfParams, derive_k2, unwrap_dk
from ..crypto.tickets import TicketStore
from .db import get_session, init_db
from .keychain_store import load_key_chain
from .models import Photo

settings = Settings.from_env()


@app.on_event("startup")
def _startup() -> None:
    """Init DB with retry — compose depends_on doesn't wait for Postgres readiness."""
    import time
    last_exc: Exception | None = None
    for _ in range(30):
        try:
            init_db(settings.database_url)
            return
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(2)
    raise RuntimeError(f"database not reachable after 60s: {last_exc}")

templates = Jinja2Templates(directory=str(Path(__file__).parent.parent / "ui" / "templates"))
tickets = TicketStore(ttl_seconds=settings.ticket_ttl_seconds)

_unlock_attempts: dict[str, deque[float]] = defaultdict(deque)


def _unlock_error(msg: str) -> RedirectResponse:
    import urllib.parse
    resp = RedirectResponse(url=f"/?error={urllib.parse.quote(msg)}", status_code=303)
    return resp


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
def index(request: Request, dk: bytes | None = Depends(get_dk),
          person: int | None = None, group: int | None = None,
          nsfw: str = "hide", date_from: str | None = None, date_to: str | None = None):
    """Search index. NSFW hidden by default (spec 6.5). Filters are applied
    in memory after decryption — fine at 10k+ scale."""
    if dk is None:
        return templates.TemplateResponse("index.html", {"request": request, "unlocked": False})
    import json as _json
    from .models import GroupMember, PhotoPerson
    rows = []
    with get_session() as db:
        photos = db.scalars(select(Photo).where(Photo.state == "indexed")).all()
        person_filter = set()
        if person is not None:
            person_filter = {pp.photo_fileid for pp in db.scalars(
                select(PhotoPerson).where(PhotoPerson.person_id == person)).all()}
        group_filter = set()
        if group is not None:
            group_filter = {gm.photo_fileid for gm in db.scalars(
                select(GroupMember).where(GroupMember.group_id == group)).all()}
        for p in photos:
            if person is not None and p.fileid not in person_filter:
                continue
            if group is not None and p.fileid not in group_filter:
                continue
            pl = p.payload or {}
            name = decrypt_str(pl.get("name_enc", ""), dk) if pl.get("name_enc") else ""
            link = decrypt_str(pl.get("link_enc", ""), dk) if pl.get("link_enc") else ""
            nsfw_label = "safe"
            if pl.get("nsfw_enc"):
                nsfw_label = _json.loads(decrypt_str(pl["nsfw_enc"], dk)).get("label", "safe")
            if nsfw == "hide" and nsfw_label != "safe":
                continue
            exif_date = ""
            if pl.get("exif_enc"):
                exif_date = _json.loads(decrypt_str(pl["exif_enc"], dk)).get("EXIF DateTimeOriginal", "")[:10]
            if date_from and (not exif_date or exif_date < date_from):
                continue
            if date_to and (not exif_date or exif_date > date_to):
                continue
            rows.append({"fileid": p.fileid, "name": name, "link": link,
                         "nsfw": nsfw_label, "date": exif_date})
    return templates.TemplateResponse(
        "index.html", {"request": request, "unlocked": True, "photos": rows}
    )


@app.post("/unlock")
def unlock(request: Request, password: str = Form(...), vaultwarden_key_b64: str = Form(...)):
    """Form-posted unlock (the HTML form sends form-encoded, not JSON)."""
    client_ip = request.client.host if request.client else "unknown"
    if _rate_limited(client_ip):
        return _unlock_error("too many unlock attempts; wait a minute")
    try:
        with get_session() as db:
            chain = load_key_chain(db)
    except RuntimeError:
        return _unlock_error("not initialized: run the first-run setup ceremony first")
    try:
        k1 = load_k1()
        k2 = derive_k2(password, KdfParams.from_dict(chain.kdf_params))
        dk = unwrap_dk(chain, k1, k2, decode_k3(vaultwarden_key_b64))
    except (ValueError, OSError):
        return _unlock_error("unlock failed: wrong password or Vaultwarden key")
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
