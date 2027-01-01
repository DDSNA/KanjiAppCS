"""Read-only Nextcloud access via OCS (listing/metadata) and WebDAV (bytes).

Uses a dedicated read-only Nextcloud app password. Strict HTTPS verification.
Never writes back to Nextcloud.
"""
from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass
class NCFile:
    fileid: int
    etag: str
    path: str
    name: str
    mime: str
    size: int


class NextcloudClient:
    def __init__(self, base_url: str, user: str, app_password: str, verify: bool = True):
        self.base_url = base_url.rstrip("/")
        self.auth = (user, app_password)
        self.client = httpx.Client(auth=self.auth, verify=verify, timeout=60.0)

    def list_files(self, path: str = "/") -> list[NCFile]:
        """Full OCS listing of files under path (recursive)."""
        url = f"{self.base_url}/ocs/v2.php/apps/files_sharing/api/v1/shares"
        # Simplified: real impl walks the DAV tree via PROPFIND. Placeholder for phase 1.
        raise NotImplementedError("OCS listing to be wired in phase 1")

    def download(self, path: str) -> bytes:
        """WebDAV byte download for analysis workers."""
        url = f"{self.base_url}/remote.php/dav/files/{self.auth[0]}{path}"
        resp = self.client.get(url)
        resp.raise_for_status()
        return resp.content
