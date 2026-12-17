"""Where each fact comes from, for which academic year, and how much to trust it.

One place for the web pages, the JSON API, MCP, llms files and the AI index, so every channel says the same thing.

data_status (spec values):
  sample                - never synced from www.spu.ac.th: seed data for development, not official
  pending_verification  - copied by the sync from the university's public pages, not reviewed by a person
  expired               - an admission round whose closing date has passed
Facts are "fresh" when the last successful sync is younger than FRESH_HOURS; older data is still shown but flagged.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from . import config
from .models import AdmissionRound, AeoFile, Program, utcnow

ACADEMIC_YEAR = "2570"
# Grade rule for scholarships, as the official scholarships page states it (FAQ on /scholarships/ for DEK70).
SCHOLARSHIP_GPAX_RULE = ("ทุน SPU โควตาไม่จำกัดเกรดขั้นต่ำ ส่วนทุน SPU ตัวจริง ทุน SPU Portfolio และทุนเรียนดี "
                         "กำหนดเกรดเฉลี่ยสะสม (GPAX) ตั้งแต่ 2.75–3.50 ขึ้นไป ขึ้นอยู่กับประเภททุน")  # Thai year (2027) of the programs, tuition and TCAS rounds read from www.spu.ac.th
OFFICIAL_SITE = "https://www.spu.ac.th"
OFFICIAL_PAGES = {
    "programs": f"{OFFICIAL_SITE}/bachelor/",
    "tuition": f"{OFFICIAL_SITE}/term/",
    "admissions": f"{OFFICIAL_SITE}/tcas/",
    "scholarships": f"{OFFICIAL_SITE}/scholarships/",
}
FRESH_HOURS = 72
SYNC_STATE = "sync-state"  # AeoFile row: when the last sync finished (not served on its own)


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


iso = _iso


def record_sync(s: Session, when: datetime | None = None) -> None:
    """Called by the sync after every successful run, also when nothing changed."""
    content = json.dumps({"synced_at": _iso(when or utcnow()), "source": OFFICIAL_SITE, "academic_year": ACADEMIC_YEAR})
    row = s.get(AeoFile, SYNC_STATE)
    if row is None:
        s.add(AeoFile(name=SYNC_STATE, content=content, content_type="application/json"))
    else:
        row.content, row.built_at = content, utcnow()
    s.flush()


def last_sync(s: Session) -> datetime | None:
    row = s.get(AeoFile, SYNC_STATE)
    if not row:
        return None
    try:
        value = json.loads(row.content).get("synced_at")
        return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None
    except (ValueError, AttributeError):
        return None


def state(synced_at: datetime | None, now: datetime | None = None) -> dict:
    """The part every answer shares: source, academic year, status and freshness."""
    now = now or utcnow()
    if synced_at is not None and synced_at.tzinfo is None:
        synced_at = synced_at.replace(tzinfo=timezone.utc)
    fresh = synced_at is not None and now - synced_at <= timedelta(hours=FRESH_HOURS)
    return {
        "academic_year": ACADEMIC_YEAR,
        "language": "th",
        "data_status": "pending_verification" if synced_at else "sample",
        "synced_at": _iso(synced_at),
        "fresh": fresh,
        "official_site": OFFICIAL_SITE,
    }


def current(s: Session) -> dict:
    return state(last_sync(s))


def note(st: dict) -> str:
    """One line people and AI apps read next to the data."""
    if st["data_status"] == "sample":
        return config.SAMPLE_DATA_NOTE
    when = (st["synced_at"] or "")[:10]
    text = (f"ข้อมูลปีการศึกษา {st['academic_year']} คัดลอกจากเว็บไซต์ทางการ {OFFICIAL_SITE} เมื่อ {when} "
            "ยังไม่ได้ตรวจทานโดยเจ้าหน้าที่ ตรวจสอบกับหน้าทางการก่อนตัดสินใจ")
    if not st["fresh"]:
        text += f" (ข้อมูลเก่ากว่า {FRESH_HOURS} ชั่วโมง)"
    return text


def stable_note(st: dict) -> str:
    """The same without the date, for files that should change only when the content does (llms.txt)."""
    if st["data_status"] == "sample":
        return config.SAMPLE_DATA_NOTE
    return (f"ข้อมูลปีการศึกษา {st['academic_year']} คัดลอกอัตโนมัติจากเว็บไซต์ทางการ {OFFICIAL_SITE} "
            "ยังไม่ได้ตรวจทานโดยเจ้าหน้าที่ ตรวจสอบกับหน้าทางการก่อนตัดสินใจ")


def for_program(p: Program, st: dict) -> dict:
    return {**st, "entity_type": "program", "entity_id": p.slug,
            "updated_at": _iso(p.updated_at),
            "source_urls": [f"{config.SITE_URL}/programs/{p.slug}", OFFICIAL_PAGES["programs"], OFFICIAL_PAGES["tuition"]]}


def for_round(r: AdmissionRound, st: dict, now: datetime | None = None) -> dict:
    close_at = r.close_at if r.close_at.tzinfo else r.close_at.replace(tzinfo=timezone.utc)
    expired = close_at < (now or utcnow())
    return {**st, "entity_type": "admission_round", "entity_id": str(r.id),
            "data_status": "expired" if expired else st["data_status"],
            "updated_at": _iso(r.updated_at),
            "source_urls": [f"{config.SITE_URL}/admissions", OFFICIAL_PAGES["admissions"]]}


def for_list(st: dict, *kinds: str) -> dict:
    return {**st, "source_urls": [OFFICIAL_PAGES[k] for k in kinds if k in OFFICIAL_PAGES]}
