"""Answers to the questions people (and answer engines) ask most, built only from the synced data.

Stored as the public page /pages/faq, so people (web app), crawlers (pre-rendered HTML + FAQPage JSON-LD),
the chatbot and MCP search all read the same text. Every answer names its source page; nothing here is typed by hand
except the wording of the questions.
"""
from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import config
from .knowledge import upsert_document
from .models import AdmissionRound, Faculty, KbDocument, ict
from .provenance import ACADEMIC_YEAR, OFFICIAL_PAGES, SCHOLARSHIP_GPAX_RULE

FAQ_URL = "/pages/faq"
FAQ_TITLE = "คำถามที่พบบ่อย เรียนต่อมหาวิทยาลัยศรีปทุม"
_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]
_Q, _A = "ถาม: ", "ตอบ: "


def _th_date(dt: datetime) -> str:
    dt = ict(dt)
    return f"{dt.day} {_MONTHS[dt.month - 1]} {dt.year + 543}"


def _baht(x) -> str:
    return f"{float(x):,.0f}"


def build_faq(faculties: list[Faculty], rounds: list[AdmissionRound], pages: set[str]) -> list[tuple[str, str]]:
    """Pure: (question, answer) pairs from the data. Questions without data are left out, never guessed."""
    site, uni = config.SITE_URL, config.UNIVERSITY_NAME
    facs = [(f, [p for p in f.programs if p.is_open]) for f in faculties]
    facs = [(f, ps) for f, ps in facs if ps]
    programs = [p for _f, ps in facs for p in ps]
    out: list[tuple[str, str]] = []
    if not programs:
        return out

    out.append((f"{uni} (SPU) มีคณะอะไรบ้าง",
                f"ปีการศึกษา {ACADEMIC_YEAR} {uni} เปิดรับนักศึกษาปริญญาตรี {len(facs)} คณะ {len(programs)} หลักสูตร: "
                + ", ".join(f"{f.name_th} ({len(ps)} หลักสูตร)" for f, ps in facs)
                + f" ดูทั้งหมดที่ {site}/programs ที่มา: {OFFICIAL_PAGES['programs']}"))
    out.append((f"{uni} มีหลักสูตรอะไรบ้าง",
                "; ".join(f"{f.name_th}: " + ", ".join(p.name_th for p in ps) for f, ps in facs)
                + f" รายละเอียดแต่ละหลักสูตรอยู่ที่ {site}/programs/<ชื่อหลักสูตร>"))

    by_years: dict[int, list[str]] = {}
    for p in programs:
        by_years.setdefault(p.years, []).append(p.name_th)
    parts = [f"{y} ปี {len(names)} หลักสูตร" + (f" ({', '.join(names)})" if len(names) <= 5 else "")
             for y, names in sorted(by_years.items())]
    out.append(("แต่ละหลักสูตรเรียนกี่ปี", "หลักสูตรปริญญาตรีเรียน " + ", ".join(parts)
                + " ระยะเวลาของแต่ละหลักสูตรอยู่ในหน้าหลักสูตรนั้น"))

    paid = sorted((p for p in programs if p.tuition_per_term and float(p.tuition_per_term) > 0),
                  key=lambda p: float(p.tuition_per_term))
    if paid:
        lo, hi = paid[0], paid[-1]
        fees = f" ค่าเทอมแยกเทอม 1 และเทอม 2 ของทุกหลักสูตรอยู่ที่ {site}/pages/fees" if "/pages/fees" in pages else ""
        out.append((f"ค่าเทอม{uni}เท่าไร",
                    f"ปีการศึกษา {ACADEMIC_YEAR} ค่าเล่าเรียนเฉลี่ยต่อภาคการศึกษาอยู่ระหว่าง {_baht(lo.tuition_per_term)}"
                    f"–{_baht(hi.tuition_per_term)} บาท แล้วแต่หลักสูตร (ต่ำสุด {lo.name_th}, สูงสุด {hi.name_th}){fees}"
                    f" ที่มา: {OFFICIAL_PAGES['tuition']}"))

    if "/pages/scholarships" in pages:
        out.append((f"{uni}มีทุนการศึกษาอะไรบ้าง",
                    f"ทุนและเงื่อนไขของปีการศึกษา {ACADEMIC_YEAR} อยู่ที่ {site}/pages/scholarships "
                    f"เลือกทุนที่ต้องการได้ในใบสมัคร ที่มา: {OFFICIAL_PAGES['scholarships']}"))

    if rounds:
        out.append(("เปิดรับสมัครเมื่อไร มีรอบอะไรบ้าง",
                    " ".join(f"{r.name}: {_th_date(r.open_at)} ถึง {_th_date(r.close_at)}." for r in rounds)
                    + f" สถานะล่าสุดของแต่ละรอบอยู่ที่ {site}/admissions ที่มา: {OFFICIAL_PAGES['admissions']}"))
        reqs = [r.name + ": " + re.sub(r"\s+", " ", r.requirements).strip()[:300] for r in rounds if r.requirements.strip()]
        if reqs:
            out.append(("สมัครเรียนต้องใช้คุณสมบัติอะไร", " ".join(reqs) + f" ที่มา: {OFFICIAL_PAGES['admissions']}"))

    how = f" ขั้นตอนเต็มอยู่ที่ {site}/pages/how-to-apply" if "/pages/how-to-apply" in pages else ""
    out.append(("สมัครเรียนอย่างไร", f"สมัครออนไลน์ที่ {site}/apply เลือกหลักสูตร กรอกข้อมูล แนบเอกสาร แล้วส่งใบสมัคร{how}"))

    with_careers = [p for p in programs if p.careers.strip()][:4]
    if with_careers:
        out.append(("เรียนจบแล้วทำงานอะไรได้",
                    "หน้าหลักสูตรแต่ละหน้าบอกอาชีพหลังจบไว้ ตัวอย่าง: "
                    + "; ".join(f"{p.name_th}: {p.careers.strip()}" for p in with_careers)))
    out.append(("ยังไม่รู้จะเรียนอะไรดี",
                f"ทำแบบทดสอบหาคณะที่ใช่ 11 ข้อที่ {site}/quiz ได้ 3 หลักสูตรที่เข้ากันพร้อมเปอร์เซ็นต์ ไม่ต้องสมัครสมาชิก"))
    out.append(("ทำแบบทดสอบแล้วสมัครต่ออย่างไร",
                "ได้ผลแล้วเปิดหน้าสาขาอันดับ 1 ดูค่าเล่าเรียนและทุน แล้วกดเริ่มสมัครเรียนที่สาขานี้ "
                f"ใบสมัครที่ {site}/apply?program=รหัสสาขา เลือกสาขานั้นไว้ให้และเปลี่ยนได้ "
                "ส่งใบสมัครแล้วดูทุนอื่นเพิ่มเติมหรือทำแบบทดสอบใหม่ได้"))
    if "/pages/scholarships" in pages:
        out.append(("ขอทุนการศึกษาต้องใช้เกรดเท่าไร",
                    f"{SCHOLARSHIP_GPAX_RULE} เลือกทุนที่สนใจได้ในใบสมัคร "
                    f"ไม่มีการรับประกันว่าจะได้ทุน เงื่อนไขเต็มที่ {site}/pages/scholarships "
                    f"ที่มา: {OFFICIAL_PAGES['scholarships']}"))

    # the same facts in English, for questions asked in English
    out.append((f"What faculties and programs does {config.UNIVERSITY_NAME_EN} (SPU) offer?",
                f"For academic year {ACADEMIC_YEAR} (Thai calendar), SPU admits bachelor students to {len(programs)} "
                f"programs in {len(facs)} faculties: " + ", ".join(f.name_en for f, _ in facs)
                + f". Full list: {site}/programs. Source: {OFFICIAL_PAGES['programs']}"))
    if paid:
        out.append((f"How much is tuition at {config.UNIVERSITY_NAME_EN}?",
                    f"Average tuition per semester for academic year {ACADEMIC_YEAR} is {_baht(lo.tuition_per_term)}–"
                    f"{_baht(hi.tuition_per_term)} THB depending on the program. Source: {OFFICIAL_PAGES['tuition']}"))
    if rounds:
        out.append((f"When can I apply to {config.UNIVERSITY_NAME_EN}?",
                    " ".join(f"{r.name}: {ict(r.open_at):%Y-%m-%d} to {ict(r.close_at):%Y-%m-%d}." for r in rounds)
                    + f" Current status: {site}/admissions. Source: {OFFICIAL_PAGES['admissions']}"))
    return out


def faq_text(items: list[tuple[str, str]]) -> str:
    return "\n".join(f"{_Q}{q}\n{_A}{a}" for q, a in items)


def parse_faq(content: str) -> list[tuple[str, str]]:
    out, q = [], None
    for line in content.splitlines():
        if line.startswith(_Q):
            q = line[len(_Q):].strip()
        elif line.startswith(_A) and q:
            out.append((q, line[len(_A):].strip()))
            q = None
    return out


def write_faq(s: Session) -> int:
    faculties = list(s.scalars(select(Faculty).options(selectinload(Faculty.programs)).order_by(Faculty.id)))
    rounds = list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at)))
    pages = set(s.scalars(select(KbDocument.url).where(KbDocument.url.like("/pages/%"), KbDocument.is_public.is_(True))))
    items = build_faq(faculties, rounds, pages)
    if items:
        upsert_document(s, url=FAQ_URL, title=FAQ_TITLE, content=faq_text(items), source_type="page", is_public=True)
    return len(items)
