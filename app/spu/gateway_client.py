"""How the MCP servers reach the web app's API gateway (/api/v1/gateway/*).

GATEWAY_URL set: an HTTPS call to the web service (the deployed setup). Empty: the web app is called inside this
process through Starlette's in-memory transport, with the same routes and checks (tests, one-container setups).
"""
from __future__ import annotations

import logging
import threading
from typing import Any

import httpx

from . import config

log = logging.getLogger("spu.gateway")
PREFIX = "/api/v1/gateway"
_local = threading.local()


class GatewayError(Exception):
    """The gateway refused the call; the message is safe to show to the user."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _client() -> Any:
    if config.GATEWAY_URL:
        c = getattr(_local, "http", None)
        if c is None:
            c = _local.http = httpx.Client(base_url=config.GATEWAY_URL, timeout=config.GATEWAY_TIMEOUT_S)
        return c
    c = getattr(_local, "inproc", None)
    if c is None:
        from fastapi.testclient import TestClient

        from .web.main import app

        c = _local.inproc = TestClient(app, raise_server_exceptions=False)  # no lifespan: no sync, no worker
    return c


# POSTs that only calculate and write nothing, so sending them twice is harmless
SAFE_POSTS = frozenset({"/match", "/recommend"})


def _retryable(method: str, path: str) -> bool:
    return method == "GET" or (method == "POST" and path in SAFE_POSTS)


def call(method: str, path: str, *, subject: str = "", token: str | None = None, json: Any = None,
         params: dict | None = None) -> dict:
    headers = {"X-Gateway-Key": config.GATEWAY_KEY, "X-Client-Subject": subject[:80] or "anonymous",
               "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    # A sleeping web service (free hosting) can take longer than one timeout to start: try a safe call once more.
    tries = 2 if _retryable(method, path) else 1
    r = None
    for attempt in range(1, tries + 1):
        try:
            r = _client().request(method, PREFIX + path, headers=headers, json=json,
                                  params={k: v for k, v in (params or {}).items() if v is not None})
            break
        except (httpx.TimeoutException, httpx.ConnectError) as e:
            log.warning("gateway %s %s attempt %d failed: %s", method, path, attempt, type(e).__name__)
        except httpx.HTTPError as e:
            log.warning("gateway %s %s failed: %s", method, path, type(e).__name__)
            break
    if r is None:
        raise GatewayError(503, "ระบบหลังบ้านไม่ตอบ กรุณาลองใหม่อีกครั้งในอีกครู่")
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 400:
        msg = (body.get("error") or {}).get("message") if isinstance(body, dict) else None
        if r.status_code == 422:
            msg = "ค่าที่ส่งมาไม่ครบหรือไม่ถูกต้อง ตรวจชื่อช่องและตัวเลือกอีกครั้ง"
        elif r.status_code >= 500 or not msg:
            msg = "ระบบขัดข้อง กรุณาลองใหม่อีกครั้ง"
        raise GatewayError(r.status_code, msg)
    return body
