"""Import a public web page into the knowledge base.

The URL comes from an admin form, so it is treated as untrusted (SSRF): https only, host on the allowlist,
every resolved address must be public, no redirects, size and time limits.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx

from . import config

MAX_BYTES = 2_000_000


class IngestError(Exception):
    pass


def check_url(url: str, allowed_hosts: set[str] | None = None, resolve=socket.getaddrinfo) -> str:
    allowed = allowed_hosts if allowed_hosts is not None else config.INGEST_ALLOWED_HOSTS
    parts = urlsplit((url or "").strip())
    if parts.scheme != "https":
        raise IngestError("รับเฉพาะลิงก์ https")
    host = (parts.hostname or "").lower()
    if not host or host not in allowed:
        raise IngestError("โดเมนนี้ไม่อยู่ในรายการที่อนุญาต")
    if parts.username or parts.password or (parts.port not in (None, 443)):
        raise IngestError("ลิงก์มีรูปแบบที่ไม่อนุญาต")
    try:
        infos = resolve(host, 443, proto=socket.IPPROTO_TCP)
    except OSError:
        raise IngestError("หาที่อยู่ของโดเมนไม่พบ")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise IngestError("โดเมนชี้ไปยังที่อยู่ภายใน ไม่อนุญาต")
    return parts.geturl()


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form"}
    BLOCK = {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "tr", "section", "article"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.out.append(data)


def html_to_text(html: str) -> tuple[str, str]:
    p = _Text()
    p.feed(html)
    text = unescape("".join(p.out))
    text = "\n".join(re.sub(r"[ \t ]+", " ", ln).strip() for ln in text.splitlines())
    text = re.sub(r"\n{2,}", "\n", text).strip()
    return " ".join(p.title.split())[:300], text


def fetch_page(url: str) -> tuple[str, str]:
    url = check_url(url)
    with httpx.Client(follow_redirects=False, timeout=10, headers={"User-Agent": "SPU-AI-Ready-Ingest/1.0"}) as c:
        with c.stream("GET", url) as r:
            if r.status_code != 200:
                raise IngestError(f"ดึงหน้าไม่สำเร็จ (HTTP {r.status_code})")
            if "text/html" not in r.headers.get("content-type", ""):
                raise IngestError("รับเฉพาะหน้า HTML")
            body = b""
            for part in r.iter_bytes():
                body += part
                if len(body) > MAX_BYTES:
                    raise IngestError("หน้าใหญ่เกินกำหนด")
    title, text = html_to_text(body.decode(r.encoding or "utf-8", errors="replace"))
    if len(text) < 50:
        raise IngestError("หน้านี้มีข้อความน้อยเกินไป")
    return title or url, text
