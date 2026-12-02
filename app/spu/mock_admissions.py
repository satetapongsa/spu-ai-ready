"""Stand-in for the university's admissions system, implementing the contract in docs/integration.md.
For development and tests only: data lives in memory. Run: uvicorn spu.mock_admissions:app --port 8310"""
from __future__ import annotations

import hmac
import os
import threading
from datetime import datetime, timezone

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

API_KEY = os.getenv("MOCK_ADMISSIONS_KEY", "")
app = FastAPI(title="Mock admissions system", docs_url=None, redoc_url=None)
_lock = threading.Lock()
_apps: dict[str, dict] = {}
_by_idem: dict[str, str] = {}
STATUSES = {"received", "in_review", "accepted", "rejected", "waitlisted", "cancelled"}


def _auth(authorization: str | None) -> None:
    if not API_KEY or not authorization or not hmac.compare_digest(authorization, f"Bearer {API_KEY}"):
        raise HTTPException(401, "invalid api key")


class Submission(BaseModel):
    application_id: int
    submitted_at: str
    applicant: dict
    program: dict
    round: dict
    consent: dict


class StatusChange(BaseModel):
    status: str = Field(pattern="^(received|in_review|accepted|rejected|waitlisted|cancelled)$")
    note: str = Field("", max_length=500)


@app.post("/applications", status_code=201)
def submit(body: Submission, authorization: str | None = Header(None), idempotency_key: str | None = Header(None)):
    _auth(authorization)
    with _lock:
        if idempotency_key and idempotency_key in _by_idem:
            ref = _by_idem[idempotency_key]
            return {"reference": ref, "status": _apps[ref]["status"]}
        ref = f"ADM-2027-{len(_apps) + 1:06d}"
        _apps[ref] = {"status": "received", "note": "", "program": body.program.get("code"),
                      "received_at": datetime.now(timezone.utc).isoformat()}
        if idempotency_key:
            _by_idem[idempotency_key] = ref
    return {"reference": ref, "status": "received"}


@app.get("/applications/{ref}")
def status(ref: str, authorization: str | None = Header(None)):
    _auth(authorization)
    if ref not in _apps:
        raise HTTPException(404, "not found")
    return {"reference": ref, **_apps[ref]}


@app.post("/applications/{ref}/status")
def set_status(ref: str, body: StatusChange, authorization: str | None = Header(None)):
    """Simulates an admissions officer changing the status in the real system."""
    _auth(authorization)
    if ref not in _apps:
        raise HTTPException(404, "not found")
    _apps[ref].update(status=body.status, note=body.note)
    return {"reference": ref, **_apps[ref]}


@app.get("/healthz")
def healthz():
    return {"status": "ok", "applications": len(_apps)}
