"""Per-access unlock tickets (spec section 4.3).

On unlock the user supplies K2 (password) and K3 (Vaultwarden key); the app
composes the Data Key in memory and issues a single-use, short-lived
in-memory ticket. No key material, ticket, or DK is ever written to disk.
"""
from __future__ import annotations

import secrets
import time
from dataclasses import dataclass

DEFAULT_TTL_SECONDS = 30


@dataclass
class Ticket:
    token: str
    dk: bytes
    expires_at: float
    used: bool = False

    def expired(self, now: float | None = None) -> bool:
        return (now or time.time()) >= self.expires_at


class TicketStore:
    """In-memory only. Tickets are single-use and short-lived.

    Cleared on expiry and on logout. Never written to disk.
    """

    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS):
        self._ttl = ttl_seconds
        self._tickets: dict[str, Ticket] = {}

    @property
    def ttl_seconds(self) -> int:
        return self._ttl

    def issue(self, dk: bytes) -> Ticket:
        token = secrets.token_urlsafe(32)
        ticket = Ticket(token=token, dk=dk, expires_at=time.time() + self._ttl)
        self._tickets[token] = ticket
        return ticket

    def get(self, token: str) -> Ticket | None:
        """Request-scoped read within the TTL. The ticket belongs to a single
        unlock grant: once revoked (logout/expiry) it can never be reused."""
        ticket = self._tickets.get(token)
        if ticket is None:
            return None
        if ticket.expired():
            self.revoke(token)
            return None
        return ticket

    def consume(self, token: str) -> Ticket | None:
        """Return the ticket's DK once, then revoke. For one-shot operations."""
        ticket = self._tickets.get(token)
        if ticket is None:
            return None
        if ticket.expired() or ticket.used:
            self.revoke(token)
            return None
        ticket.used = True
        self.revoke(token)
        return ticket

    def revoke(self, token: str) -> None:
        self._tickets.pop(token, None)

    def clear(self) -> None:
        self._tickets.clear()
