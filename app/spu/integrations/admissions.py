"""Admissions system adapters.

`local`: applications stay in this platform and staff review them here.
`http`: submitted applications are sent to the university's admissions system and their status is read back.
The HTTP contract is described in docs/integration.md; spu.mock_admissions implements it for testing.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol
from urllib.parse import quote

import httpx

from .. import config

# statuses the external system may report, mapped to this platform's statuses
EXTERNAL_STATUS = {"received": "received", "in_review": "under_review", "under_review": "under_review",
                   "accepted": "accepted", "admitted": "accepted", "rejected": "rejected", "waitlisted": "waitlisted",
                   "cancelled": "cancelled"}


class TransientError(Exception):
    """Try again later (timeout, 5xx, 429)."""


class PermanentError(Exception):
    """Do not retry (4xx other than 429): the payload or configuration is wrong."""


@dataclass
class ExternalStatus:
    status: str
    note: str = ""


class AdmissionsBackend(Protocol):
    name: str
    reviews_here: bool  # True when staff review applications in this platform

    def submit(self, payload: dict) -> str: ...

    def fetch_status(self, external_ref: str) -> ExternalStatus | None: ...


class LocalBackend:
    name = "local"
    reviews_here = True

    def submit(self, payload: dict) -> str:
        return f"LOCAL-{payload['application_id']}"

    def fetch_status(self, external_ref: str) -> ExternalStatus | None:
        return None  # staff set statuses directly


class HttpBackend:
    name = "http"
    reviews_here = False

    def __init__(self, base_url: str, api_key: str, timeout: float):
        if not base_url:
            raise ValueError("ADMISSIONS_API_URL is not set")
        self.base_url = base_url
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.timeout = timeout

    def _call(self, method: str, path: str, extra_headers: dict | None = None, **kw) -> dict:
        try:
            r = httpx.request(method, self.base_url + path, headers={**self.headers, **(extra_headers or {})},
                              timeout=self.timeout, **kw)
        except httpx.HTTPError as e:
            raise TransientError(type(e).__name__) from None
        if r.status_code == 429 or r.status_code >= 500:
            raise TransientError(f"HTTP {r.status_code}")
        if r.status_code >= 400:
            raise PermanentError(f"HTTP {r.status_code}: {r.text[:200]}")
        try:
            return r.json()
        except ValueError:
            raise PermanentError("response is not JSON") from None

    def submit(self, payload: dict) -> str:
        # Idempotency-Key lets the admissions system ignore a resend of the same application
        data = self._call("POST", "/applications", json=payload,
                          extra_headers={"Idempotency-Key": f"spu-app-{payload['application_id']}"})
        ref = str(data.get("reference") or "")
        if not ref:
            raise PermanentError("response has no reference")
        return ref[:80]

    def fetch_status(self, external_ref: str) -> ExternalStatus | None:
        data = self._call("GET", f"/applications/{quote(external_ref, safe='')}")
        status = EXTERNAL_STATUS.get(str(data.get("status", "")).lower())
        return ExternalStatus(status, str(data.get("note") or "")[:500]) if status else None


@lru_cache(maxsize=1)
def get_backend() -> AdmissionsBackend:
    if config.ADMISSIONS_BACKEND == "http":
        return HttpBackend(config.ADMISSIONS_API_URL, config.ADMISSIONS_API_KEY, config.ADMISSIONS_TIMEOUT_S)
    return LocalBackend()
