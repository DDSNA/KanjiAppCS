"""Read-only Nextcloud access: WebDAV PROPFIND for listing, GET for bytes.

Dedicated read-only app password, strict HTTPS verification, zero write-back.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import unquote, urlparse

import httpx

DAV = "{DAV:}"
NC = "{http://nextcloud.org/ns}"

IMAGE_MIMES = {
    "image/jpeg", "image/png", "image/heic", "image/heif",
    "image/tiff", "image/webp", "image/gif", "image/bmp",
}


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
        self.user = user
        self.dav_root = f"{self.base_url}/remote.php/dav/files/{user}"
        self.client = httpx.Client(auth=(user, app_password), verify=verify, timeout=60.0)

    def _propfind(self, path: str, depth: int = 1) -> ET.Element:
        url = f"{self.dav_root}{path}"
        body = """<?xml version="1.0"?>
<d:propfind xmlns:d="DAV:" xmlns:nc="http://nextcloud.org/ns">
  <d:prop>
    <d:getetag/><d:getcontenttype/><d:getcontentlength/>
    <nc:fileid/>
  </d:prop>
</d:propfind>"""
        resp = self.client.request(
            "PROPFIND", url, content=body,
            headers={"Depth": str(depth), "Content-Type": "application/xml"},
        )
        resp.raise_for_status()
        return ET.fromstring(resp.text)

    def list_files(self, path: str = "/") -> list[NCFile]:
        """Recursively walk the DAV tree, returning image files only."""
        files: list[NCFile] = []
        self._walk(path, files)
        return files

    def _walk(self, path: str, out: list[NCFile]) -> None:
        root = self._propfind(path, depth=1)
        for resp in root.findall(f"{DAV}response"):
            href = resp.findtext(f"{DAV}href", "")
            rel = unquote(urlparse(href).path)
            prefix = urlparse(self.dav_root).path
            rel = rel[len(prefix):] if rel.startswith(prefix) else rel
            if not rel or rel == path:
                continue
            props = resp.find(f"{DAV}propstat/{DAV}prop")
            if props is None:
                continue
            is_collection = resp.find(f"{DAV}propstat/{DAV}prop/{DAV}resourcetype/{DAV}collection") is not None
            if is_collection:
                self._walk(rel if rel.startswith("/") else "/" + rel, out)
                continue
            mime = props.findtext(f"{DAV}getcontenttype", "") or ""
            if mime not in IMAGE_MIMES:
                continue
            fileid = props.findtext(f"{NC}fileid", "")
            etag = (props.findtext(f"{DAV}getetag", "") or "").strip('"')
            size = int(props.findtext(f"{DAV}getcontentlength", "0") or 0)
            out.append(NCFile(
                fileid=int(fileid), etag=etag,
                path=rel, name=rel.rsplit("/", 1)[-1],
                mime=mime, size=size,
            ))

    def download(self, path: str) -> bytes:
        """WebDAV byte download for analysis workers."""
        resp = self.client.get(f"{self.dav_root}{path}")
        resp.raise_for_status()
        return resp.content

    def web_link(self, path: str) -> str:
        """Direct Nextcloud link for a photo (opened in the user's browser)."""
        return f"{self.base_url}/index.php/apps/files/?dir={path.rsplit('/', 1)[0] or '/'}"
