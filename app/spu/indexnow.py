"""IndexNow: tell Bing (which also feeds ChatGPT search, Copilot and DuckDuckGo), Yandex and others which pages
exist or changed, so they crawl them within hours instead of waiting to find them. Google does not use IndexNow;
for Google the sitemap is submitted once in Search Console.

The key is a public value. The web app serves it at SITE_URL/<key>.txt (Cloudflare Worker, INDEXNOW_KEY) so the
engines can check the site owns it.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from . import config
from .models import AeoFile

log = logging.getLogger("spu")
ENDPOINT = "https://api.indexnow.org/indexnow"
KEY = re.compile(r"[a-f0-9]{32}")


def enabled() -> bool:
    host = urlparse(config.SITE_URL).hostname or ""
    return bool(KEY.fullmatch(config.INDEXNOW_KEY)) and config.SITE_URL.startswith("https://") and \
        host not in ("localhost", "127.0.0.1")


def sitemap_urls(xml: str) -> list[str]:
    return [u for u in re.findall(r"<loc>([^<]+)</loc>", xml or "") if u.startswith(config.SITE_URL + "/")
            or u == config.SITE_URL + "/"]


def payload(urls: list[str]) -> dict:
    return {"host": urlparse(config.SITE_URL).hostname, "key": config.INDEXNOW_KEY,
            "keyLocation": f"{config.SITE_URL}/{config.INDEXNOW_KEY}.txt", "urlList": urls[:10000]}


def submit_sitemap(s: Session) -> int:
    """Send every URL in the current sitemap. Returns how many were sent (0 when disabled or on error)."""
    if not enabled():
        return 0
    row = s.get(AeoFile, "sitemap.xml")
    urls = sitemap_urls(row.content if row else "")
    if not urls:
        return 0
    try:
        r = httpx.post(ENDPOINT, json=payload(urls), timeout=10)
        if r.status_code in (200, 202):
            log.info("IndexNow: sent %s URLs", len(urls))
            return len(urls)
        log.warning("IndexNow answered %s", r.status_code)
    except httpx.HTTPError as e:
        log.warning("IndexNow not reachable (%s)", type(e).__name__)
    return 0
