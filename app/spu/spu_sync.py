"""Keep programs, tuition, admission rounds and info pages in step with the university website.

Source: the public WordPress REST API of www.spu.ac.th (the same pages people read, as JSON):
  /bachelor/  faculties and programs open for 2570, and who each one admits
  /term/      tuition per program for 2570
  /tcas/      TCAS rounds and their dates
  /scholarships/, /bachelorlearn70/  text for the info pages and the chatbot
  optional (EXTRA_SOURCES): /studentloan/, /map/ and scholarship posts outside /scholarships/ (Hello SPU, WIM);
  a failure there is logged and skipped, the rest of the sync goes on

Run once: python -m spu.manage spu-sync. The web app also runs it every SPU_SYNC_HOURS (see start_in_thread).
The URLs are fixed here, never taken from a request, so this is not an open fetcher. If the university changes
its page layout, the parsers find nothing and the sync stops before touching the database.
"""
from __future__ import annotations

import hashlib
import html as htmllib
import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, selectinload

from . import aeo, answers, config, provenance
from .ingest import html_to_text
from .knowledge import sync_program, upsert_document
from .models import ICT, AdmissionRound, AeoFile, Application, Faculty, KbDocument, Program, ProgramSkill, utcnow
from .spu_catalog import CATALOG, FACULTY_EN

log = logging.getLogger("spu.sync")

SOURCE = "https://www.spu.ac.th"
API = f"{SOURCE}/wp-json/wp/v2/pages"
MAX_BYTES = 6_000_000
LOCK_ID = 42017  # Postgres advisory lock: one sync at a time across all processes
MONTHS = {"ม.ค.": 1, "ก.พ.": 2, "มี.ค.": 3, "เม.ย.": 4, "พ.ค.": 5, "มิ.ย.": 6, "ก.ค.": 7, "ส.ค.": 8,
          "ก.ย.": 9, "ต.ค.": 10, "พ.ย.": 11, "ธ.ค.": 12}
ROUND_KEYS = {1: ("Portfolio",), 2: ("Quota", "โควตา"), 3: ("Admission",), 4: ("Direct", "รับตรง")}


class SyncError(Exception):
    pass


# --- fetching ---------------------------------------------------------------------
@dataclass
class SourcePage:
    slug: str
    link: str
    modified: str
    html: str


# Optional sources. "post:" means a WordPress post (scholarship announcements), not a page.
EXTRA_SOURCES = ("studentloan", "map", "post:hello-spu-40000", "post:hello-spu-30000", "post:scholarship-port-sewim")


def fetch(slug: str, client: httpx.Client | None = None) -> SourcePage:
    kind, _, slug = slug.rpartition(":")
    api = f"{SOURCE}/wp-json/wp/v2/posts" if kind == "post" else API
    own = client is None
    c = client or httpx.Client(timeout=25, follow_redirects=False, headers={"User-Agent": "SPU-AI-Ready-Sync/1.0"})
    try:
        r = c.get(api, params={"slug": slug, "_fields": "content,modified,link"})
        if r.status_code != 200 or len(r.content) > MAX_BYTES:
            raise SyncError(f"{slug}: HTTP {r.status_code}, {len(r.content)} bytes")
        data = r.json()
        if not data:
            raise SyncError(f"{slug}: page not found")
        d = data[0]
        link = str(d.get("link", ""))
        if not link.startswith(SOURCE + "/"):
            raise SyncError(f"{slug}: unexpected link {link[:80]}")
        return SourcePage(slug, link, str(d.get("modified", "")), str(d["content"]["rendered"]))
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
        raise SyncError(f"{slug}: {e}") from e
    finally:
        if own:
            c.close()


# --- parsing (pure functions, tested with saved snippets) -------------------------
def _text(fragment: str) -> str:
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


@dataclass
class SrcProgram:
    name: str
    faculty_slug: str
    faculty_name: str
    is_open: bool


def parse_programs(page: str) -> list[SrcProgram]:
    """Program table on /bachelor/: one tbody per faculty, one row per program."""
    out = []
    for fac_id, body in re.findall(r'<tbody id="ma-([a-z0-9-]+)"[^>]*>(.*?)</tbody>', page, re.S):
        head = re.search(r'<tr class="lt-fac">(.*?)</tr>', body, re.S)
        fac_name = _text(head.group(1)) if head else fac_id
        for row in re.findall(r'<tr class="lt-row">(.*?)</tr>', body, re.S):
            name = re.search(r'class="lt-name">(.*?)</th>', row, re.S)
            cells = [_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if not name or len(cells) < 2:
                continue
            school_leavers = cells[1]  # column "ผู้จบ ม.6 / ปวช. / GED / กศน."
            out.append(SrcProgram(_text(name.group(1)), fac_id, fac_name,
                                  "เปิดรับ" in school_leavers and "ไม่เปิดรับ" not in school_leavers))
    return out


@dataclass
class SrcFee:
    term1: int
    term2: int
    total: int
    term1_before: int = 0  # price before the 5,000 baht discount, when shown
    term2_before: int = 0
    summer: int = 0


def _baht(s: str) -> int:
    m = re.search(r"\d[\d,]*", s)
    return int(m.group(0).replace(",", "")) if m else 0


def _json_fees(page: str) -> dict[str, SrcFee]:
    """Rows of "D": [name, faculty, tags, [term 1, regular price, term 2, regular price, summer, whole course], ...]."""
    m = re.search(r'<script[^>]*id="spu-term-data"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        return {}
    try:
        data = json.loads(m[1])
        if str(data["year"]) != provenance.ACADEMIC_YEAR:
            raise SyncError(f"/term/ now shows academic year {data['year']}: tuition left as it was")
        out = {}
        for name, _fac, _tags, pay, *_ in data["D"]:
            t1, t1_before, t2, t2_before, summer, total = (int(v or 0) for v in pay)
            if t1:
                out.setdefault(_text(name), SrcFee(t1, t2, total, t1_before, t2_before, summer))
        return out
    except (ValueError, KeyError, TypeError) as e:
        raise SyncError(f"/term/ data has a new shape: {type(e).__name__}") from e


def graduate_fee_lines(page: str) -> list[str]:
    """Master's and doctoral tuition from the same JSON ("GR"). Extra facts: a changed shape gives none, not an error."""
    m = re.search(r'<script[^>]*id="spu-term-data"[^>]*>(.*?)</script>', page, re.S)
    try:
        return [f"{_text(level)} {_text(name)}" + (f" ({_text(majors)})" if majors else "")
                + f": ตลอดหลักสูตร {int(total):,} บาท, {int(credits)} หน่วยกิต, เรียน{_text(days)}"
                for level, _fac, name, majors, days, credits, total in json.loads(m[1])["GR"]] if m else []
    except (ValueError, KeyError, TypeError):
        log.warning("graduate tuition skipped: new data shape")
        return []


def parse_fees(page: str) -> tuple[dict[str, SrcFee], dict[str, tuple[str, str]]]:
    """Tuition on /term/ for a self-paying bachelor student. Since 22 Dec 2569 the page carries its numbers as JSON; the
    fee cards used before that are still read, with each faculty's English name and tag line."""
    fees = _json_fees(page)
    for art in re.findall(r'<article class="tu-major">(.*?)</article>', page, re.S):
        name = re.search(r'class="tu-mname">(.*?)</h4>', art, re.S)
        full = re.search(r'tu-row tu-full(.*?)(?=tu-row tu-loan|$)', art, re.S)
        if not name or not full:
            continue
        cells = {k: v for k, v in re.findall(r'data-col="([^"]+)">(.*?)</div>', full.group(1), re.S)}
        t1, t2 = cells.get("เทอม 1", ""), cells.get("เทอม 2", "")
        price = re.search(r'tu-price">(.*?)</b>', t1, re.S)
        before = lambda cell: _baht(m.group(1)) if (m := re.search(r"<s>(.*?)</s>", cell, re.S)) else 0  # noqa: E731
        fee = SrcFee(_baht(_text(price.group(1)) if price else _text(t1)), _baht(_text(t2)),
                     _baht(_text(cells.get("ตลอดหลักสูตร", ""))), before(t1), before(t2),
                     _baht(_text(cells.get("Summer", ""))))
        if fee.term1:
            fees.setdefault(_text(name.group(1)), fee)
    faculties = {}
    for th, en, tag in re.findall(r'tu-card-txt"><strong>(.*?)</strong>\s*<span class="tu-card-en">(.*?)</span>'
                                  r'(?:\s*<span class="tu-card-tag">(.*?)</span>)?', page, re.S):
        faculties[_text(th)] = (_text(en), _text(tag))
    return fees, faculties


def fee_for(name: str, fees: dict[str, SrcFee]) -> SrcFee | None:
    """Fee rows are sometimes named a little differently ("วิศวกรรมระบบราง" for the exchange program)."""
    if name in fees:
        return fees[name]
    base = re.sub(r"\s*\(.*?\)\s*", " ", name).strip()
    for key in (base, name):
        hits = [k for k in fees if k.startswith(key) or key.startswith(k)]
        hits.sort(key=lambda k: ("วันอาทิตย์" in k, abs(len(k) - len(key))))
        if hits:
            return fees[hits[0]]
    return None


@dataclass
class SrcRound:
    no: int
    name: str
    channel: str
    open_at: datetime | None  # None = "วันนี้" (already open)
    close_at: datetime
    announce: str = ""
    confirm: str = ""
    open_ended: bool = False  # "13 มี.ค. 70 เป็นต้นไป": no closing date given


_DATE = re.compile(r"(\d{1,2})\s*(?:([ก-๙]{1,3}\.[ก-๙]{1,2}\.)\s*(\d{2,4})?)?")


def _ad_year(y: str) -> int:
    n = int(y)
    return n - 543 if n > 2400 else (n + 2500 - 543 if n < 100 else n)


def parse_period(s: str, today: datetime | None = None) -> tuple[datetime | None, datetime] | None:
    """'1 ก.พ. 70 – 30 เม.ย. 70', 'วันนี้ – 15 ม.ค. 70', '7 – 8 พ.ค. 70' (several ranges: first start, last end)."""
    s = s.replace("&#8211;", "–").replace("-", "–")
    ranges = re.findall(r"(วันนี้|\d{1,2}(?:\s*[ก-๙]{1,3}\.[ก-๙]{1,2}\.)?(?:\s*\d{2,4})?)\s*–\s*"
                        r"(\d{1,2}\s*[ก-๙]{1,3}\.[ก-๙]{1,2}\.\s*\d{2,4})", s)
    if not ranges:
        return None
    parsed = []
    for start, end in ranges:
        d, mon, y = _DATE.match(end.strip()).groups()
        if mon not in MONTHS or not y:
            continue
        end_dt = datetime(_ad_year(y), MONTHS[mon], int(d), 23, 59, 59, tzinfo=ICT)
        if start == "วันนี้":
            start_dt = None
        else:
            sd, smon, sy = _DATE.match(start.strip()).groups()
            month = MONTHS.get(smon or "", end_dt.month)
            year = _ad_year(sy) if sy else (end_dt.year if month <= end_dt.month else end_dt.year - 1)
            start_dt = datetime(year, month, int(sd), tzinfo=ICT)
        parsed.append((start_dt, end_dt))
    if not parsed:
        return None
    starts = [p[0] for p in parsed]
    return (None if None in starts else min(starts)), max(p[1] for p in parsed)


def _numbered(cell: str) -> str:
    """Cells list several dates as '<b>1</b>22 พ.ค. 70<br><b>2</b>27 พ.ค. 70' or '1) 7 มิ.ย. 70'."""
    parts = [_text(x) for x in re.split(r"<br[^>]*>|(?=<span class=\"ln\")", cell) if _text(x)]
    return ", ".join(re.sub(r"^([1-9])\)?\s+(?=\d)", r"(\1) ", x) for x in parts)


def _open_ended(s: str, announce: str) -> tuple[datetime, datetime] | None:
    """'13 มี.ค. 70 เป็นต้นไป' has no last day. The round is kept until the day before its results are announced."""
    day = r"(\d{1,2}\s*[ก-๙]{1,3}\.[ก-๙]{1,2}\.\s*\d{2,4})"
    start, end = re.search(day + r"\s*เป็นต้นไป", s), re.search(day, announce)
    if not start or not end:
        return None
    a, b = parse_period(f"{start[1]} – {start[1]}"), parse_period(f"{end[1]} – {end[1]}")
    return (a[0], b[1] - timedelta(days=1)) if a and b and a[0] < b[1] else None


def parse_rounds(page: str) -> list[SrcRound]:
    """TCAS calendar table on /tcas/: rows whose first cell is the round number 1-4."""
    out, seen = [], set()
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        row = re.sub(r"<sup\b.*?</sup>", "", row, flags=re.S)  # footnote numbers
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < 5:
            continue
        no = _text(cells[0])
        if not re.fullmatch(r"[1-4]", no) or int(no) in seen:
            continue
        lines = [_text(x) for x in re.split(r"<br[^>]*>", cells[2]) if _text(x)]
        period = parse_period(" ".join(lines))
        open_ended = not period
        if open_ended:
            period = _open_ended(" ".join(lines), _text(cells[3]))
        if not period:
            continue
        seen.add(int(no))
        channel = lines[0] if lines and not re.search(r"\d", lines[0]) else ""
        name = _text(re.sub(r'<span class="sm">.*?</span>', "", cells[1], flags=re.S))  # without the "open now" badge
        out.append(SrcRound(int(no), name, channel, period[0], period[1], _numbered(cells[3]), _numbered(cells[4]),
                            open_ended))
    return sorted(out, key=lambda r: r.no)


# --- applying to the database -----------------------------------------------------
def _slug_for(name: str) -> str:
    entry = CATALOG.get(name)
    return entry[0] if entry else "spu-" + hashlib.sha1(name.encode()).hexdigest()[:10]


def _fee_text(name: str, fee: SrcFee | None) -> str:
    if not fee:
        return ""
    t1 = f"{fee.term1:,} บาท" + (f" (จากราคาปกติ {fee.term1_before:,} บาท)" if fee.term1_before else "")
    t2 = f"{fee.term2:,} บาท" + (f" (จากราคาปกติ {fee.term2_before:,} บาท)" if fee.term2_before else "")
    return (f"ค่าเทอมปีการศึกษา {provenance.ACADEMIC_YEAR} ยอดชำระเมื่อไม่กู้ กยศ.: ปี 1 เทอม 1 {t1}, เทอม 2 {t2}"
            + (f", Summer {fee.summer:,} บาท" if fee.summer else "")
            + (f", ตลอดหลักสูตรประมาณ {fee.total:,} บาท" if fee.total else ""))


@dataclass
class Report:
    faculties: int = 0
    programs: int = 0
    with_fee: int = 0
    rounds: int = 0
    removed: list[str] = field(default_factory=list)
    pages: int = 0
    changed: bool = False  # public content differs from before the sync


def _used(s: Session, column, value: int) -> bool:
    return bool(s.scalar(select(func.count(Application.id)).where(column == value)))


def apply_catalog(s: Session, programs: list[SrcProgram], fees: dict[str, SrcFee],
                  fac_info: dict[str, tuple[str, str]], report: Report) -> None:
    if len(programs) < 10:
        raise SyncError(f"only {len(programs)} programs found: page layout changed? database left as it was")
    by_slug = {f.slug: f for f in s.scalars(select(Faculty))}
    keep_fac, keep_prog = set(), set()
    for i, sp in enumerate(programs):
        fac = by_slug.get(sp.faculty_slug)
        if fac is None:
            fac = Faculty(slug=sp.faculty_slug)
            s.add(fac)
            by_slug[fac.slug] = fac
        en, tag = fac_info.get(sp.faculty_name, (FACULTY_EN.get(sp.faculty_slug, ""), ""))
        fac.name_th, fac.name_en = sp.faculty_name[:200], (en or FACULTY_EN.get(sp.faculty_slug, ""))[:200]
        fac.summary = tag or fac.summary or ""
        keep_fac.add(fac.slug)

        slug = _slug_for(sp.name)
        entry = CATALOG.get(sp.name)
        fee = fee_for(sp.name, fees)
        p = s.scalar(select(Program).where(Program.slug == slug).options(selectinload(Program.skills)))
        if p is None:
            p = Program(slug=slug)
            s.add(p)
        p.faculty = fac
        p.name_th = sp.name[:200]
        if entry:
            _, p.name_en, p.degree, p.years, summary, p.careers, skills = entry
        else:
            p.name_en, p.degree, p.years, summary, p.careers, skills = p.name_en or "", p.degree or "ปริญญาตรี", 4, "", "", []
        p.summary = "\n".join(x for x in (summary, _fee_text(sp.name, fee)) if x)
        if fee:
            terms = max(p.years * 2, 1)
            per_term = round((fee.total or (fee.term1 + fee.term2) * p.years / 2) / terms, -2)
            p.tuition_per_term = Decimal(int(per_term))
            report.with_fee += 1
        elif p.tuition_per_term is None:
            p.tuition_per_term = Decimal(0)
        p.is_open = sp.is_open
        if [k.skill for k in p.skills] != skills:
            p.skills = [ProgramSkill(skill=k[:80]) for k in skills]
        keep_prog.add(slug)
        s.flush()
        sync_program(s, p)
        report.programs += 1
    # programs and faculties that are no longer on the website: removed, or closed when an application uses them
    for p in s.scalars(select(Program).where(Program.slug.not_in(keep_prog))):
        if _used(s, Application.program_id, p.id):
            p.is_open = False
        else:
            doc = s.scalar(select(KbDocument).where(KbDocument.url == f"/programs/{p.slug}"))
            if doc:
                s.delete(doc)
            report.removed.append(p.slug)
            s.delete(p)
    s.flush()
    for f in s.scalars(select(Faculty).where(Faculty.slug.not_in(keep_fac))):
        if not s.scalar(select(func.count(Program.id)).where(Program.faculty_id == f.id)):
            s.delete(f)
    report.faculties = len(keep_fac)


def apply_rounds(s: Session, rounds: list[SrcRound], report: Report) -> None:
    if not rounds:
        raise SyncError("no TCAS rounds found: page layout changed? rounds left as they were")
    existing = list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.id)))
    taken = set()
    now = utcnow()
    for r in rounds:
        name = f"รอบ {r.no} {r.name}" + (" (ไม่ระบุวันปิดรับ)" if r.open_ended else "")
        keys = ROUND_KEYS.get(r.no, (r.name,))
        row = next((x for x in existing if x.id not in taken and any(k.lower() in x.name.lower() for k in keys)), None)
        if row is None:
            row = AdmissionRound(name=name, year=r.close_at.year, open_at=now, close_at=now)
            s.add(row)
        taken.add(row.id)
        opened = r.open_at or (row.open_at if row.open_at and row.open_at <= now and row.name == name else now)
        row.name, row.year = name[:120], r.close_at.year
        row.open_at, row.close_at = opened.astimezone(timezone.utc), r.close_at.astimezone(timezone.utc)
        parts = [f"สมัครผ่าน {r.channel}" if r.channel else "", f"ประกาศผล {r.announce}" if r.announce else "",
                 f"ยืนยันสิทธิ์ {r.confirm}" if r.confirm else "",
                 "มหาวิทยาลัยไม่ได้ระบุวันปิดรับ วันสิ้นสุดที่แสดงคือวันก่อนประกาศผล" if r.open_ended else ""]
        row.requirements = " · ".join(x for x in parts if x)
        s.flush()
        taken.add(row.id)
        report.rounds += 1
    for x in existing:
        if x.id not in taken and not _used(s, Application.round_id, x.id):
            s.delete(x)


# --- optional pages: short fact lines an AI can quote, then the page text ---------
_AMOUNT = re.compile(r"(?:สนับสนุนทุน|ส่วนลดค่าบำรุงการศึกษา)\s*([\d,]+)\s*บาท")
_TH_DAY = r"\d{1,2} \S+ 25\d\d"


def scholarship_line(body: str) -> str | None:
    """'ทุน Hello SPU 40,000: 40,000 บาท · ทุกคณะ/สาขาวิชา ... · GPA 3.00 ขึ้นไป · สมัครถึง 31 มกราคม 2570'."""
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    name = next((ln for ln in lines if ln.startswith("ทุน") and len(ln) < 60), None)
    amount = _AMOUNT.search(body)
    if not name or not amount:
        return None
    parts = [f"{name}: {amount[1]} บาท"]
    for i, ln in enumerate(lines[:-1]):
        if ln in ("คณะและสาขาวิชาที่ให้ทุน", "คณะที่ให้ทุน"):
            parts.append(lines[i + 1][:120])
            break
    if "ไม่ต้องการกู้ยืม" in body:
        parts.append("เฉพาะผู้ไม่กู้ กยศ.")
    if gpa := re.search(r"GPA สะสม ([\d.]+) ขึ้นไป", body):
        parts.append(f"GPA {gpa[1]} ขึ้นไป")
    if until := re.search(rf"วันนี้\s*[–-]\s*({_TH_DAY})", body):
        parts.append(f"สมัครถึง {until[1]}")
    return " · ".join(parts)


def loan_line(body: str) -> str | None:
    most = re.search(r"วงเงินกู้ยืมสูงสุด ([\d,]+) บาท/ปี", body)
    count = re.search(r"(\d+) สาขาวิชา ใน (\d+) คณะ", body)
    if not most:
        return None
    return (f"กยศ. วงเงินกู้สูงสุด {most[1]} บาท/ปี"
            + (f" กู้ได้ {count[1]} สาขาวิชา ใน {count[2]} คณะ/วิทยาลัย" if count else "") + " ตามประกาศของกองทุน")


def contact_lines(body: str, phone: str | None) -> list[str]:
    out = []
    if addr := re.search(r"ตั้งอยู่เลขที่ (.+?กรุงเทพฯ \d{5})", body):
        out.append(f"ที่ตั้ง: {addr[1]}")
    if bts := re.search(r"ลงสถานี(\S+ \(N\d+\))", body):
        out.append(f"รถไฟฟ้า BTS สายสุขุมวิท ลงสถานี{bts[1]} หน้ามหาวิทยาลัย")
    if bus := re.search(r"สาย ([\d, ]+(?:และ \d+)?) (?:ที่)?จอดหน้ามหาวิทยาลัย", body):
        out.append(f"รถเมล์สาย {bus[1]}")
    if phone:
        out.append(f"โทรฝ่ายรับสมัคร {phone}")
    return out


def apply_extras(s: Session, extras: dict[str, SourcePage], report: Report) -> None:
    """Each optional page becomes an info page whose first lines ("- ...") are the facts, then the page text."""
    texts = {slug: html_to_text(sp.html)[1] for slug, sp in extras.items()}
    for slug, sp in extras.items():
        if len(texts[slug]) > 200:
            upsert_document(s, url=sp.link, title=f"มหาวิทยาลัยศรีปทุม: {sp.slug}", content=texts[slug][:60000],
                            source_type="web", is_public=True)
    phone = next((m[0] for b in texts.values() if (m := re.search(r"0\d-\d{3}-\d{4}", b))), None)
    grants = [(sp, line) for slug, sp in extras.items() if slug.startswith("post:")
              and (line := scholarship_line(texts[slug]))]
    if grants:
        _page_doc(s, "/pages/other-scholarships", f"ทุนอื่น ๆ ปีการศึกษา {provenance.ACADEMIC_YEAR}",
                  "\n".join(f"- {line}" for _, line in grants) + "\n\n"
                  + "\n\n".join(f"{texts[f'post:{sp.slug}'][:2500]}\nที่มา: {sp.link}" for sp, _ in grants), report)
    if "studentloan" in extras and (line := loan_line(texts["studentloan"])):
        _page_doc(s, "/pages/student-loan", f"กองทุนกู้ยืมเพื่อการศึกษา (กยศ.) {provenance.ACADEMIC_YEAR}",
                  f"- {line}\n\n{texts['studentloan'][:8000]}\nที่มา: {extras['studentloan'].link}", report)
    if "map" in extras and (lines := contact_lines(texts["map"], phone)):
        start = max(texts["map"].find("แผนที่และการเดินทาง"), 0)
        _page_doc(s, "/pages/contact", "ติดต่อและการเดินทาง",
                  "\n".join(f"- {x}" for x in lines) + f"\n\n{texts['map'][start:][:4000]}\n"
                  f"ที่มา: {extras['map'].link}", report)


def fetch_extras(fetcher) -> dict[str, SourcePage]:
    out = {}
    for slug in EXTRA_SOURCES:
        try:
            out[slug] = fetcher(slug)
        except Exception as e:  # noqa: BLE001 - optional page: skip it, keep the sync going
            log.warning("optional page %s skipped: %s", slug, e)
    return out


def _page_doc(s: Session, url: str, title: str, content: str, report: Report) -> None:
    upsert_document(s, url=url, title=title, content=content[:20000], source_type="page", is_public=True)
    report.pages += 1


def apply_pages(s: Session, pages: dict[str, SourcePage], programs: list[SrcProgram],
                fees: dict[str, SrcFee], report: Report) -> None:
    # every source page in full for the chatbot, under its real address
    for sp in pages.values():
        _title, body = html_to_text(sp.html)
        if len(body) > 200:
            upsert_document(s, url=sp.link, title=f"มหาวิทยาลัยศรีปทุม: {sp.slug}", content=body[:60000],
                            source_type="web", is_public=True)
    rows = []
    for p in programs:
        fee = fee_for(p.name, fees)
        if fee:
            normal = ", ".join(x for x in (f"เทอม 1 {fee.term1_before:,} บาท" if fee.term1_before else "",
                                           f"เทอม 2 {fee.term2_before:,} บาท" if fee.term2_before else "") if x)
            rows.append(f"{p.name}: เทอม 1 {fee.term1:,} บาท, เทอม 2 {fee.term2:,} บาท"
                        + (f", ตลอดหลักสูตรประมาณ {fee.total:,} บาท" if fee.total else "")
                        + (f" (ราคาปกติ {normal})" if normal else "")
                        + (f" Summer {fee.summer:,} บาท" if fee.summer else ""))
    if rows:
        _page_doc(s, "/pages/fees", f"ค่าเทอมปีการศึกษา {provenance.ACADEMIC_YEAR}",
                  "ยอดชำระต่อเทอมของผู้ไม่กู้ กยศ. ปี 1 (ส่วนใหญ่ลดจากราคาปกติเทอมละ 5,000 บาทแล้ว ตามตารางของมหาวิทยาลัย) "
                  "(เลือกกู้ กยศ. ชำระขั้นต่ำ 4,000 หรือ 7,000 บาทตามสาขา หรือชำระบางส่วน 15,000 บาทได้)\n"
                  + "\n".join(rows + graduate_fee_lines(pages["term"].html)) + f"\nที่มา: {SOURCE}/term/", report)
    if "scholarships" in pages:
        _t, body = html_to_text(pages["scholarships"].html)
        start = body.find("ทุนการศึกษา มหาวิทยาลัยศรีปทุม ปีการศึกษา")
        _page_doc(s, "/pages/scholarships", "ทุนการศึกษา DEK70",
                  body[start if start > 0 else 0:][:8000] + f"\nที่มา: {SOURCE}/scholarships/", report)
    if "tcas" in pages:
        _t, body = html_to_text(pages["tcas"].html)
        start = body.find("ขั้นตอนการสมัคร")
        if start > 0:
            _page_doc(s, "/pages/how-to-apply", "ขั้นตอนการสมัครเรียน",
                      body[start:][:8000] + f"\nที่มา: {SOURCE}/tcas/", report)


def sync(s: Session, fetcher=fetch) -> Report:
    """Fetch, parse, and only then write; any error before the writes leaves the database unchanged."""
    pages = {slug: fetcher(slug) for slug in ("bachelor", "term", "tcas", "scholarships")}
    programs = parse_programs(pages["bachelor"].html)
    fees, fac_info = parse_fees(pages["term"].html)
    rounds = parse_rounds(pages["tcas"].html)
    if sum(fee_for(p.name, fees) is not None for p in programs) < len(programs) / 2:
        raise SyncError(f"only {len(fees)} tuition rows found: page layout changed? database left as it was")
    extras = fetch_extras(fetcher)
    report = Report()
    before = _public_fingerprint(s)
    apply_catalog(s, programs, fees, fac_info, report)
    apply_rounds(s, rounds, report)
    apply_pages(s, pages, programs, fees, report)
    apply_extras(s, extras, report)
    answers.write_faq(s)
    report.pages += 1
    provenance.record_sync(s)
    aeo.rebuild_all(s)
    report.changed = _public_fingerprint(s) != before
    return report


def _public_fingerprint(s: Session) -> str:
    """llms.txt + llms-full.txt hold every public program, round and page but no build time, so they change
    only when the content does."""
    return "".join((row.content if row else "") for row in (s.get(AeoFile, n) for n in ("llms.txt", "llms-full.txt")))


def last_synced(s: Session) -> datetime | None:
    return s.scalar(select(func.max(KbDocument.fetched_at)).where(KbDocument.url.like(f"{SOURCE}/%")))


def run_once() -> Report | None:
    """With the advisory lock, so two processes never sync at the same time."""
    from .db import session_scope

    with session_scope() as s:
        if not s.scalar(text(f"SELECT pg_try_advisory_xact_lock({LOCK_ID})")):
            log.info("sync already running elsewhere")
            return None
        report = sync(s)
    log.info("synced from %s: %s faculties, %s programs (%s with tuition), %s rounds, %s pages, removed %s",
             SOURCE, report.faculties, report.programs, report.with_fee, report.rounds, report.pages,
             report.removed or "none")
    if report.changed:  # ask Bing and other IndexNow engines to crawl the updated pages again
        from . import indexnow
        with session_scope() as s:
            indexnow.submit_sitemap(s)
    return report


def start_in_thread(hours: float, first_delay_s: float = 45) -> threading.Thread:
    def loop():
        time.sleep(first_delay_s)  # let the web app answer its first requests first
        while True:
            try:
                run_once()
            except Exception:
                log.exception("sync from %s failed; the site keeps the last good data", SOURCE)
            time.sleep(max(hours, 0.5) * 3600)

    t = threading.Thread(target=loop, name="spu-sync", daemon=True)
    t.start()
    return t
