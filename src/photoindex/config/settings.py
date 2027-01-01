"""Environment-based settings. No secrets in code; all from env."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    redis_url: str
    app_key_path: str
    nextcloud_url: str
    nextcloud_user: str
    nextcloud_app_password: str  # read-only app password; env only, never logged
    ticket_ttl_seconds: int = 30
    unlock_rate_limit_per_minute: int = 5
    image_mimes: tuple = (
        "image/jpeg", "image/png", "image/heic", "image/heif",
        "image/tiff", "image/webp", "image/gif", "image/bmp",
    )

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.environ["DATABASE_URL"],
            redis_url=os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0"),
            app_key_path=os.environ.get("PHOTOINDEX_APP_KEY_PATH", "/run/photoindex/app.key"),
            nextcloud_url=os.environ["NEXTCLOUD_URL"],
            nextcloud_user=os.environ["NEXTCLOUD_USER"],
            nextcloud_app_password=os.environ["NEXTCLOUD_APP_PASSWORD"],
            ticket_ttl_seconds=int(os.environ.get("PHOTOINDEX_TICKET_TTL", "30")),
            unlock_rate_limit_per_minute=int(os.environ.get("PHOTOINDEX_UNLOCK_RPM", "5")),
        )
