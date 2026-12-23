"""SEO for the React web app: per-page title, description, canonical URL, JSON-LD and a plain HTML version of the
content. The Cloudflare Worker puts this into index.html before sending it, so search engines and link previews
see real content without running JavaScript; the React app also reads it to update the tab title on navigation.

Everything here is built from public data only, and every text value is HTML-escaped when turned into markup.
"""
from __future__ import annotations

import re
from datetime import datetime
from html import escape

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import aeo, answers, config, provenance
from . import match as matcher
from .assessment import AnswerError
from .knowledge import tuition_th
from .models import AdmissionRound, Faculty, KbDocument, Program, ict
from .services import program_infos, round_dict

SITE_NAME = "SPU AI Ready"
DESC_CHARS = 160
READ_CHARS = 6000  # how much of a page some AI readers take in before they stop
NOINDEX = ("/me", "/login", "/register", "/applications/", "/admin/", "/quiz/result/", "/exec", "/forgot-password",
           "/reset-password", "/verify-email")
THAI_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]

STATIC = {
    "/quiz": ("แบบทดสอบหาคณะที่ใช่ เรียนต่ออะไรดี",
              "ตอบ 11 ข้อใน 2 นาที 5 ข้อแรกถามว่าชอบแบบไหน อีก 6 ข้อเป็นโจทย์สั้น ๆ วัดทักษะ "
              "ได้คณะและสาขาของมหาวิทยาลัยศรีปทุมที่ทั้งชอบและพร้อมเรียน ไม่ต้องสมัครสมาชิก"),
    "/chat": ("ถามแชทบอทเรื่องเรียนต่อ",
              "ถามเรื่องหลักสูตร ค่าเล่าเรียน ทุน และการสมัครเรียน ตอบจากข้อมูลของมหาวิทยาลัยพร้อมลิงก์แหล่งที่มา"),
    "/connect": ("ถามเรื่องเรียนต่อผ่าน ChatGPT หรือ Claude",
                 "เพิ่มข้อมูลมหาวิทยาลัยศรีปทุมเข้าไปในแอป AI ที่คุณใช้อยู่ แล้วถามเรื่องหลักสูตรและเริ่มใบสมัครได้จากหน้าแชท"),
    "/search": ("ค้นหาข้อมูลมหาวิทยาลัย", "ค้นหาหลักสูตร ค่าเล่าเรียน ทุนการศึกษา และขั้นตอนการสมัครเรียน"),
    "/apply": ("สมัครเรียนออนไลน์",
               "เลือกสาขาและรอบรับสมัคร สร้างบัญชี แนบเอกสาร แล้วกดยืนยันส่งใบสมัครมหาวิทยาลัยศรีปทุมได้ในหน้าเดียว"),
}


def _clip(text: str, n: int = DESC_CHARS) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _date(dt) -> str:
    dt = ict(dt)
    return f"{dt.day} {THAI_MONTHS[dt.month - 1]} {dt.year + 543}"


def _breadcrumb(base: str, items: list[tuple[str, str]]) -> dict:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": name, "item": base + path}
                                for i, (name, path) in enumerate(items, 1)]}


# Search and AI answers (Google AI Overviews / AI Mode, Bing, ChatGPT search) may quote a page only within its snippet
# limits: no limit on text length, large image previews.
INDEX = "index, follow, max-snippet:-1, max-image-preview:large, max-video-preview:-1"


def _result(path: str, title: str, description: str, body: str, jsonld: list[dict] | None = None,
            status: int = 200, index: bool = True, og_type: str = "website") -> dict:
    full = title if title.startswith(SITE_NAME) else f"{title} | {SITE_NAME}"
    return {"path": path, "status": status, "title": full, "description": _clip(description),
            "canonical": config.SITE_URL + path, "robots": INDEX if index else "noindex, nofollow",
            "og_type": og_type, "site_name": SITE_NAME, "locale": "th_TH",
            "image": f"{config.SITE_URL}/og-share.png", "image_alt": f"{SITE_NAME}: เรียนต่อ{config.UNIVERSITY_NAME}",
            "verification": verification() if path == "/" else {},
            "jsonld": [aeo.jsonld_script(j) for j in (jsonld or [])],
            "body_html": f"<main>{_NAV}{body}</main>" if body and status == 200 else body}


# links on every pre-rendered page, so a crawler that lands anywhere reaches the main facts
_NAV = ('<nav aria-label="เมนูหลัก"><a href="/">หน้าแรก</a> · <a href="/programs">หลักสูตร</a> · '
        '<a href="/admissions">รอบรับสมัคร</a> · <a href="/pages/fees">ค่าเทอม</a> · '
        '<a href="/pages/scholarships">ทุนการศึกษา</a> · <a href="/pages/faq">คำถามที่พบบ่อย</a> · '
        '<a href="/quiz">แบบทดสอบหาคณะ</a> · <a href="/connect">ใช้กับ AI</a></nav>')
_STATE_TH = {"open": "เปิดรับอยู่", "upcoming": "ยังไม่เปิด", "closed": "ปิดรับแล้ว"}


def _time(dt) -> str:
    return f'<time datetime="{ict(dt).isoformat()}">{_date(dt)}</time>'


def _sources_html(st: dict, urls: list[str], updated=None) -> str:
    """Academic year, when the facts were last checked against www.spu.ac.th, and the official pages."""
    when = ""
    if st.get("synced_at"):
        synced = datetime.fromisoformat(st["synced_at"].replace("Z", "+00:00"))
        when = f" · ตรวจกับเว็บไซต์ทางการล่าสุด {_time(synced)}"
    changed = f" · ข้อมูลเปลี่ยนล่าสุด {_time(updated)}" if updated else ""
    flag = (" · ข้อมูลตัวอย่าง ยังไม่ใช่ข้อมูลทางการ" if st["data_status"] == "sample"
            else "" if st["fresh"] else " · ข้อมูลอาจไม่เป็นปัจจุบัน")
    links = "".join(f'<li><a href="{escape(u)}">{escape(u)}</a></li>' for u in urls)
    return (f'<section><h2>ข้อมูลและแหล่งที่มา</h2><p>ปีการศึกษา {escape(st["academic_year"])}{when}{changed}{flag}</p>'
            f"<ul>{links}</ul></section>")


def verification() -> dict[str, str]:
    """Search Console / Bing Webmaster ownership codes (meta tag method), set by environment variables."""
    codes = {"google-site-verification": config.GOOGLE_SITE_VERIFICATION, "msvalidate.01": config.BING_SITE_VERIFICATION}
    return {k: v for k, v in codes.items() if re.fullmatch(r"[A-Za-z0-9_-]{8,100}", v or "")}


_FEE_TAIL = re.compile(r"\s*ค่าเทอมปีการศึกษา.*$", re.S)  # the fee sentence the sync appends to each summary


def _program_links(programs: list[Program], terms: dict | None = None) -> str:
    """One line per program. With the official fee table, only the name and the fees: the whole list then fits in the
    first 6,000 characters of the home page, and the summary is on the program page."""
    def line(p: Program) -> str:
        link = f'<li><a href="/programs/{escape(p.slug)}">{escape(p.name_th)}</a>'
        if t := (terms or {}).get(p.name_th):
            return f"{link} {escape(' / '.join(x for x in t if x))}</li>"
        about = _clip(_FEE_TAIL.sub("", p.summary or ""), 120)
        return f"{link} ({escape(p.name_en)}): {escape(about)}</li>"
    note = "<p>ค่าเทอม (บาท): เทอม 1 / เทอม 2 / ตลอดหลักสูตร</p>" if terms else ""
    return note + "<ul>" + "".join(line(p) for p in programs) + "</ul>"


def _home_facts(programs: list[Program], n_faculties: int, rounds: list[AdmissionRound],
                pages: list[KbDocument]) -> str:
    """The answers most asked, right under the heading: search engines and AI readers may stop after about
    6,000 characters, so counts, open rounds, scholarships, loans, contact and the links come before the long lists."""
    general, _ = aeo._scholarship_facts(pages)
    amounts = {a for *_, a in aeo._faculty_grants(pages)}
    items = [f"{len(programs)} สาขา {n_faculties} คณะ ปีการศึกษา {provenance.ACADEMIC_YEAR}"]
    if live := [r for r in rounds if round_dict(r)["state"] == "open"]:
        items.append("เปิดรับสมัครอยู่: " + "; ".join(f"{r.name} {aeo._th(r.open_at)} ถึง {aeo._th(r.close_at)}"
                                                    for r in live))
    if general:
        items.append("ทุน: " + "; ".join(general))
    if len(amounts) == 1:
        items.append(f"ทุนคณะ ลดค่าบำรุง {amounts.pop()} บาท เฉพาะผู้ไม่กู้ กยศ.")
    if other := aeo._lead(pages, "/pages/other-scholarships"):
        items.append("ทุนอื่น: " + "; ".join(
            x.replace("ทุกคณะ/สาขาวิชา (ยกเว้น SPU The Global Design Academy (SPUGDA))", "ทุกสาขา ยกเว้น SPUGDA")
            for x in other))
    if loan := aeo._lead(pages, "/pages/student-loan"):
        items.append(loan[0])
    if contact := aeo._lead(pages, "/pages/contact"):
        items.append("ติดต่อ: " + " · ".join(contact))
    links = [("ค่าเทอมทุกสาขา", "/pages/fees"), ("ทุนการศึกษา", "/pages/scholarships"), ("แบบทดสอบหาคณะ 11 ข้อ", "/quiz"),
             ("สมัครเรียน", "/apply"), ("Sitemap", "/sitemap.xml"), ("llms.txt", "/llms.txt")]
    return (f"<h2>ข้อมูลสำคัญปีการศึกษา {provenance.ACADEMIC_YEAR}</h2><ul>"
            + "".join(f"<li>{escape(x)}</li>" for x in items)
            + "<li>" + " · ".join(f'<a href="{u}">{escape(n)}</a>' for n, u in links) + "</li></ul>")


def _rounds_html(rounds: list[AdmissionRound]) -> str:
    rows = "".join(f'<tr><th scope="row">{escape(r.name)}</th><td>{_time(r.open_at)}</td><td>{_time(r.close_at)}</td>'
                   f'<td>{_STATE_TH[round_dict(r)["state"]]}</td><td>{escape(r.requirements)}</td></tr>' for r in rounds)
    return ('<table><thead><tr><th scope="col">รอบ</th><th scope="col">เปิดรับ</th><th scope="col">ปิดรับ</th>'
            f'<th scope="col">สถานะ</th><th scope="col">คุณสมบัติ</th></tr></thead><tbody>{rows}</tbody></table>')


def _programs_table(programs: list[Program]) -> str:
    """Side by side, so a question like "compare A and B" has its answer in one table."""
    rows = "".join(f'<tr><th scope="row"><a href="/programs/{escape(p.slug)}">{escape(p.name_th)}</a></th>'
                   f"<td>{escape(p.degree)}</td><td>{p.years} ปี</td>"
                   f"<td>{f'{p.tuition_per_term:,.0f}' if p.tuition_per_term else 'ยังไม่ประกาศ'}</td></tr>"
                   for p in programs)
    return ('<table><thead><tr><th scope="col">หลักสูตร</th><th scope="col">ปริญญา</th><th scope="col">ระยะเวลา</th>'
            f'<th scope="col">ค่าเล่าเรียนเฉลี่ยต่อภาค (บาท)</th></tr></thead><tbody>{rows}</tbody></table>')


def _faculties(s: Session) -> list[Faculty]:
    return list(s.scalars(select(Faculty).options(selectinload(Faculty.programs)).order_by(Faculty.id)))


SHORT_UNI = "ม.ศรีปทุม"  # how people type the university in a search box


def program_faq(p: Program, rnd: AdmissionRound | None) -> list[tuple[str, str]]:
    """Questions people search for about one program, answered from its data. Shown on the page and as FAQPage."""
    fee = (f"ค่าเล่าเรียนเฉลี่ยประมาณ {p.tuition_per_term:,.0f} บาทต่อภาคการศึกษา "
           "ค่าเทอมแยกเทอม 1 และเทอม 2 ดูได้ที่หน้าค่าเล่าเรียน" if p.tuition_per_term
           else "มหาวิทยาลัยยังไม่ได้ประกาศค่าเล่าเรียนของหลักสูตรนี้ สอบถามมหาวิทยาลัยโดยตรง")
    when = (f"รอบที่ใกล้ที่สุดคือ {rnd.name} รับสมัคร {_date(rnd.open_at)} ถึง {_date(rnd.close_at)} "
            "ดูทุกรอบได้ที่หน้ารอบรับสมัคร" if rnd else "ดูกำหนดการได้ที่หน้ารอบรับสมัคร")
    faq = [(f"ค่าเทอม{p.name_th} {SHORT_UNI} เท่าไร", fee),
           (f"{p.name_th} เรียนกี่ปี ได้วุฒิอะไร", f"เรียน {p.years} ปี ได้{p.degree} สังกัด{p.faculty.name_th}"),
           (f"สมัครเรียน{p.name_th} ได้เมื่อไร", when),
           (f"เรียน{p.name_th} ขอทุนอะไรได้บ้าง",
            f"ทุนของ{SHORT_UNI} ปีการศึกษา {provenance.ACADEMIC_YEAR} มีทุน SPU ตัวจริง ทุน Influencer ทุนคณะ "
            f"ทุน SPU Portfolio ทุน SPU โควตา ทุนความสามารถพิเศษ และทุนเรียนดี {provenance.SCHOLARSHIP_GPAX_RULE} "
            "เลือกทุนที่สนใจได้ในใบสมัคร เงื่อนไขเต็มดูที่หน้าทุนการศึกษา ไม่มีการรับประกันว่าจะได้ทุน"),
           (f"ไม่แน่ใจว่าเหมาะกับ{p.name_th} ไหม",
            "ทำแบบทดสอบหาคณะที่ใช่ 11 ข้อ (ไม่ต้องสมัครสมาชิก) จะได้ 3 สาขาที่เข้ากับคุณพร้อม % เข้ากัน")]
    if p.careers.strip():
        faq.insert(2, (f"จบ{p.name_th} ทำงานอะไรได้บ้าง", p.careers.strip()))
    return faq


def _faq_jsonld(faq: list[tuple[str, str]]) -> dict:
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}


def _faq_html(faq: list[tuple[str, str]]) -> str:
    return "<h2>คำถามที่พบบ่อย</h2>" + "".join(f"<h3>{escape(q)}</h3><p>{escape(a)}</p>" for q, a in faq)


_FEE_LINE = re.compile(r"^(.+?): เทอม 1 ([\d,]+) บาท, เทอม 2 ([\d,]+) บาท(?:, ตลอดหลักสูตรประมาณ ([\d,]+) บาท)?"
                       r"(?: \(ราคาปกติ (?:เทอม 1 ([\d,]+) บาท)?(?:, )?(?:เทอม 2 ([\d,]+) บาท)?\))?"
                       r"(?: Summer ([\d,]+) บาท)?$")
_URL = re.compile(r"(https?://[^\s<]+)")


def _linked(text: str) -> str:
    """Escape, then turn bare http(s) addresses into links (only addresses written by the sync are in these pages)."""
    return _URL.sub(lambda m: f'<a href="{m.group(1)}">{m.group(1)}</a>', escape(text))


def _short_answers_first(lines: list[str], limit: int = 400) -> list[str]:
    """Move the short questions and answers of a long page up, right after its key facts ("- ..."), so that a reader
    that stops early still gets them. Long answers (lists of programs) stay where they are."""
    if sum(map(len, lines)) <= READ_CHARS:
        return lines
    lead = next((i for i, ln in enumerate(lines) if not ln.startswith("- ")), len(lines))
    marks = [i for i, ln in enumerate(lines) if i >= lead and ln.endswith("?")]
    moved: list[int] = []
    for i, end in zip(marks, marks[1:] + [len(lines)]):
        end = next((k for k in range(i, end) if lines[k].startswith("ที่มา:")), end)
        if end > i + 1 and sum(len(x) for x in lines[i:end]) <= limit:
            moved += range(i, end)
    return lines[:lead] + [lines[i] for i in moved] + [x for i, x in enumerate(lines) if i >= lead and i not in moved]


def _page_body(content: str, faq: list[tuple[str, str]]) -> str:
    """Info page text as HTML: a question and answer per section for the FAQ, a table for the tuition lines."""
    if faq:
        return "".join(f"<section><h2>{escape(q)}</h2><p>{_linked(a)}</p></section>" for q, a in faq)
    out, fees = [], []
    for line in _short_answers_first([ln.strip() for ln in content.splitlines() if ln.strip()]):
        m = _FEE_LINE.match(line)
        if m:
            fees.append(m.groups())
            continue
        out.append(f"<p>{_linked(line)}</p>")
    if fees:
        rows = "".join(f'<tr><th scope="row">{escape(n)}</th><td>{a}</td><td>{b}</td><td>{c or "–"}</td>'
                       f'<td>{" / ".join(x for x in (na, nb) if x) or "–"}</td><td>{sm or "–"}</td></tr>'
                       for n, a, b, c, na, nb, sm in fees)
        out.append('<table><thead><tr><th scope="col">หลักสูตร</th><th scope="col">ปี 1 เทอม 1 (บาท)</th>'
                   '<th scope="col">ปี 1 เทอม 2 (บาท)</th><th scope="col">ตลอดหลักสูตรประมาณ (บาท)</th>'
                   '<th scope="col">ราคาปกติ เทอม 1 / 2</th><th scope="col">Summer</th></tr></thead>'
                   f"<tbody>{rows}</tbody></table>")
    return "".join(out)


def not_found(path: str) -> dict:
    return _result(path, "ไม่พบหน้านี้", "ไม่พบหน้าที่ต้องการ", "<h1>ไม่พบหน้านี้</h1><p><a href=\"/\">กลับหน้าแรก</a></p>",
                   status=404, index=False)


# Addresses of the sample catalog that search engines may have indexed, and the real page that replaced each.
# Used only while the old address no longer exists; the edge answers them with a 301.
MOVED = {
    "/programs/cyber-security": "/programs/information-technology",
    "/programs/data-science-ai": "/programs/computer-science",
    "/programs/aviation-management": "/programs/aviation-business",
    "/faculties/it": "/faculties/informatics",
    "/faculties/eng": "/faculties/engineer",
    "/faculties/bus": "/faculties/business",
    "/faculties/acc": "/faculties/account",
    "/faculties/comm": "/faculties/commarts",
    "/faculties/dm": "/faculties/digitalmedia",
    "/faculties/avi": "/faculties/cath",
    "/skills": "/quiz",  # the skill check joined the quiz
    "/recommend": "/quiz",  # the interest form joined the quiz too
}


# Example answer sets for the quiz page; their results are computed from the live data, never written by hand.
QUIZ_EXAMPLES = [("ชอบคอม เกม และแก้โจทย์", "1A2A3A4A5A6C7B8C9C10C11B"),
                 ("ชอบวาดรูป งานอาร์ต และไอเดียแปลกใหม่", "1B2C3D4B5B6C7B8C9C10C11B"),
                 ("ชอบเที่ยว เจอคน และอยากทำงานต่างประเทศ", "1D2F3B4C5C6C7B8C9C10C11B"),
                 ("ชอบขายของ อยากมีธุรกิจของตัวเอง", "1E2D3C4D5C6C7B8C9C10C11B"),
                 ("ชอบซ่อม ประกอบ และสร้างของที่จับต้องได้", "1F2A3E4E5F6C7B8C9C10C11B"),
                 ("ชอบติดตามข่าว คดี และอยากช่วยคนด้านกฎหมาย", "1D2D3F4F5D6C7B8C9C10C11B")]


def _quiz_examples(s: Session) -> str:
    infos, rows = program_infos(s), []
    for label, code in QUIZ_EXAMPLES:
        try:
            r = matcher.evaluate({"code": code}, infos)
        except AnswerError:
            continue
        top = ", ".join(f'<a href="/programs/{escape(f["slug"])}">{escape(f["name_th"])}</a> {f["match"]}%' for f in r["top"])
        rows.append(f'<li>{escape(label)} ({escape(r["type"]["name"])}): {top} · '
                    f'<a href="/quiz?code={code}">ดูผลเต็ม</a></li>')
    if not rows:
        return ""
    return ("<h2>ตัวอย่างผล</h2><p>ผลจริงจากระบบเมื่อตอบแบบนี้ (ส่วนที่ 2 ตอบถูกทุกข้อ) "
            "ผลของแต่ละคนขึ้นกับคำตอบทั้ง 11 ข้อ</p><ul>" + "".join(rows) + "</ul>")


def _quiz_next_html() -> str:
    return ("<h2>ได้ผลแล้วทำอะไรต่อ</h2><ol>"
            "<li>เปิดหน้าสาขาอันดับ 1 ดูค่าเล่าเรียน อาชีพหลังจบ และรอบรับสมัคร</li>"
            f"<li>ดูทุนที่ขอได้: {escape(provenance.SCHOLARSHIP_GPAX_RULE)} "
            '(<a href="/pages/scholarships">หน้าทุนการศึกษา</a>)</li>'
            '<li>กด "เริ่มสมัครเรียนที่สาขานี้เลย" ใบสมัครเลือกสาขาอันดับ 1 ไว้ให้ เปลี่ยนสาขาได้ '
            '(<a href="/apply">หน้าสมัครเรียน</a> ใช้ลิงก์ /apply?program=รหัสสาขา)</li>'
            "<li>ส่งใบสมัครแล้ว ดูทุนอื่น ๆ เพิ่มเติม หรือทำแบบทดสอบใหม่ได้ตลอด</li></ol>"
            "<h2>คิดผลอย่างไร</h2><p>% เข้ากัน = 60% ใจชอบ (จากส่วนที่ 1 เทียบกับลักษณะของแต่ละสาขา) "
            "+ 40% พร้อมเรียน (จากโจทย์ทักษะส่วนที่ 2) แสดงคณะละ 1 สาขา 3 อันดับ "
            "เป็นแบบทดสอบเบื้องต้นไว้ดูแนวทาง ไม่ใช่ผลสอบคัดเลือก ระบบไม่เก็บคำตอบ</p>")


def _quiz_html(base: str) -> str:
    """All 11 questions in plain HTML, so an AI that reads the page can run the quiz in its own chat."""
    parts, part = [], None
    for n, q in enumerate(matcher.questions()["questions"], 1):
        if q["part"] != part:
            part = q["part"]
            parts.append("<h2>ส่วนที่ 1: ชอบแบบไหน (ไม่มีถูกผิด)</h2>" if part == "vibe"
                         else "<h2>ส่วนที่ 2: โจทย์สั้น ๆ ข้อละ 1 ทักษะ (ผิดได้ ข้ามได้)</h2>")
        opts = "".join(f"<li>{matcher.LETTERS[i]}) {escape(o['label'])}</li>" for i, o in enumerate(q["options"]))
        parts.append(f"<h3>{n}. {escape(q['question'])}</h3><ul>{opts}</ul>")
    return (f"<h2>วิธีใช้ในแชต AI</h2><p>ถามผู้ใช้ทั้ง 11 ข้อ ให้ตอบเป็นตัวอักษร แล้วเปิดลิงก์ผล เช่น "
            f'<a href="/quiz?code=1B2A3C4D5A6C7B8A9D10B11C">{escape(base)}/quiz?code=1B2A3C4D5A6C7B8A9D10B11C</a> '
            "(ข้อ 6-11 ข้ามได้ ใส่ - เช่น 9-) หน้านั้นแสดงคณะที่ใช่ 3 อันดับพร้อม % เข้ากัน ส่งลิงก์ให้ผู้ใช้เปิดดูได้</p>"
            + "".join(parts))


def _paste_prompt() -> str:
    """The message to paste into an AI app without MCP. Gemini opens the links the user types in the first message, but
    not the ones it finds inside a file unless Google has indexed them, so every page it needs is listed here."""
    links = " ".join(config.SITE_URL + p for p in ("/llms.txt", "/pages/fees", "/pages/scholarships", "/quiz"))
    return f"อ่านทุกลิงก์นี้ก่อนตอบ {links} แล้วช่วยหาคณะที่ใช่ให้ฉัน โดยถามแบบทดสอบ 11 ข้อ พร้อมบอกค่าเทอมและทุน"


def _connect_html() -> str:
    return ("<h2>ChatGPT และ Claude (ต่อ MCP)</h2><ol>"
            "<li>ในแอป AI เลือกเพิ่ม connector หรือ MCP server แบบ URL</li>"
            f"<li>ใส่ <code>{escape(config.MCP_PUBLIC_URL)}</code> สำหรับถามข้อมูลและทำแบบทดสอบ (ไม่ต้องเข้าสู่ระบบ)</li>"
            f"<li>ถ้าอยากกรอกใบสมัครในแชต เพิ่ม <code>{escape(config.MCP_APPLICANT_URL)}</code> แล้วเข้าสู่ระบบเมื่อแอปขอ</li>"
            '<li>พิมพ์ "SPU" หรือ "เริ่ม" แบบทดสอบ 11 ข้อจะขึ้นมา ได้ผลแล้วมีปุ่มดูทุนและเริ่มสมัครที่สาขาอันดับ 1</li></ol>'
            "<h2>Gemini และ AI อื่นที่ไม่มี MCP</h2><p>AI จะอ่านหน้าเว็บนี้แทน ข้อมูลหลักสูตร ค่าเล่าเรียน ทุน "
            'และรอบรับสมัครอยู่ในหน้า HTML ทุกหน้า แบบทดสอบทั้ง 11 ข้ออยู่ที่<a href="/quiz">หน้าแบบทดสอบ</a> '
            'สรุปทั้งเว็บสำหรับ AI อยู่ที่ <a href="/llms.txt">llms.txt</a> และ <a href="/ai-index.json">ai-index.json</a></p>'
            f"<p>วางข้อความนี้ในแชตใหม่: <code>{escape(_paste_prompt())}</code></p>"
            "<h2>ข้อมูลที่ไม่ขอในแชต</h2><p>ไม่ขอเลขบัตรประชาชนหรือรหัสผ่านในแชต ผู้สมัครกดยืนยันส่งใบสมัครเอง</p>")


def _home_about(uni: str) -> list[tuple[str, str, str]]:
    """What the site is, who may use it and how AI assistants reach it: (question, HTML answer, plain answer).
    Search engines and their AI answers read this on the home page, the only page they may have indexed."""
    every = f" ตรวจกับเว็บทางการอัตโนมัติทุก {config.SPU_SYNC_HOURS:g} ชั่วโมง" if config.SPU_SYNC_HOURS > 0 else ""
    official = provenance.OFFICIAL_SITE
    what = (f"{SITE_NAME} คือเว็บต้นแบบที่รวบรวมข้อมูลรับสมัครของ{uni} ทั้งหลักสูตร ค่าเทอม ทุน และรอบรับสมัคร "
            f"จากเว็บไซต์ทางการ {official}{every} ให้นักเรียนและผู้ช่วย AI อ่านได้ในที่เดียว "
            "ยังไม่ใช่เว็บไซต์ทางการของมหาวิทยาลัย")
    login = ("ดูข้อมูลและทำแบบทดสอบหาคณะได้เลยโดยไม่ต้องเข้าสู่ระบบ ไม่ขอข้อมูลส่วนตัว "
             "สร้างบัญชีเฉพาะตอนกรอกใบสมัคร")
    ai_plain = (f"ChatGPT และ Claude: เพิ่ม MCP server {config.MCP_PUBLIC_URL} (วิธีอยู่ที่ {config.SITE_URL}/connect) "
                f"Gemini และ AI อื่น: ส่งลิงก์ {config.SITE_URL}/llms.txt ให้ AI อ่าน "
                f"ในไฟล์มีสาขา ค่าเทอม ทุน และรอบรับสมัคร ถ้าจะทำแบบทดสอบ 11 ข้อให้ส่งลิงก์ {config.SITE_URL}/quiz ไปพร้อมกัน")
    ai_html = (f'ChatGPT และ Claude: เพิ่ม MCP server <code>{escape(config.MCP_PUBLIC_URL)}</code> '
               '(ดู<a href="/connect">วิธีเชื่อม AI</a>) · Gemini และ AI อื่น: ส่งลิงก์ <a href="/llms.txt">llms.txt</a> '
               'ให้ AI อ่าน ในไฟล์มีสาขา ค่าเทอม ทุน และรอบรับสมัคร ถ้าจะทำแบบทดสอบให้ส่งลิงก์<a href="/quiz">แบบทดสอบ 11 ข้อ</a>ไปพร้อมกัน')
    return [(f"{SITE_NAME} คืออะไร", escape(what).replace(escape(official), f'<a href="{official}">{official}</a>'), what),
            ("ต้องเข้าสู่ระบบไหม", escape(login), login),
            ("ใช้กับ ChatGPT, Claude หรือ Gemini ได้อย่างไร", ai_html, ai_plain)]


def _chat_html() -> str:
    asks = ["อยากเรียนคอม SPU มีสาขาอะไรบ้าง ค่าเทอมเท่าไร", "ไม่รู้จะเรียนอะไรดี ขอทำแบบทดสอบ",
            "ทุนเรียนดีต้องใช้เกรดเท่าไร", "รอบรับสมัครที่เปิดอยู่ตอนนี้", "สมัครเรียนต้องใช้เอกสารอะไรบ้าง"]
    return ("<h2>ตัวอย่างคำถาม</h2><ul>" + "".join(f"<li>{escape(a)}</li>" for a in asks) + "</ul>"
            '<p>คำตอบอ้างจาก<a href="/pages/faq">คำถามที่พบบ่อย</a> หน้าหลักสูตร และหน้าทุนการศึกษา พร้อมลิงก์แหล่งที่มา</p>')


def _quiz_result(s: Session, code: str) -> dict | None:
    """The result for a /quiz?code= link, as plain HTML (never indexed). None when the code is not a valid answer."""
    try:
        r = matcher.evaluate({"code": code}, program_infos(s))
    except AnswerError:
        return None
    rows = "".join(
        f'<li><a href="/programs/{escape(f["slug"])}">{escape(f["name_th"])}</a> ({escape(f["faculty"])}) '
        f'เข้ากัน {f["match"]}% (ใจชอบ {f["like"]}%, พร้อมเรียน {f["ready"]}%)'
        + (f' เพราะชอบ{escape(" และ".join(f["reasons"]))}' if f["reasons"] else "")
        + (f' ฝึกเพิ่ม: {escape(f["gaps"][0]["label"])}' if f["gaps"] else "")
        + f' · <a href="/apply?program={f["program_id"]}">สมัครสาขานี้</a></li>' for f in r["top"])
    skills = "".join(f"<li>{escape(k['label'])} {k['score']}%</li>" for k in r["skills"])
    top = r["top"][0] if r["top"] else None
    title = f"ผลหาคณะที่ใช่: {r['type']['name']}"
    desc = (f"คำตอบ {r['answer_code']} ได้{r['type']['name']} คณะที่ใช่อันดับ 1 {top['name_th']} ({top['faculty']}) "
            f"เข้ากัน {top['match']}%") if top else r["type"]["about"]
    body = (f"<h1>{escape(title)}</h1><p>คำตอบ: {escape(r['answer_code'])}</p><p>{escape(r['type']['about'])}</p>"
            f"<h2>คณะที่ใช่ 3 อันดับ (% เข้ากัน = 60% ใจชอบ + 40% พร้อมเรียน)</h2><ol>{rows}</ol>"
            f"<h2>ทักษะตอนนี้ (ตอบถูก {r['correct']} จาก {r['total']} ข้อ)</h2><ul>{skills}</ul>"
            f"<p>{escape(r['note'])}</p><p><a href=\"/quiz\">ทำแบบทดสอบใหม่</a></p>")
    out = _result("/quiz", title, desc, body, index=False)
    return out


def page_seo(s: Session, path: str, code: str | None = None) -> dict:
    """SEO data for one path of the web app. Unknown paths get status 404 and noindex, moved ones 301 + location.

    code: the answers in a /quiz?code= link; that page then carries the result (noindex, canonical /quiz).
    """
    path = "/" + path.strip().lstrip("/").split("?")[0].split("#")[0][:200]
    path = path.rstrip("/") or "/"
    if path == "/quiz" and code:
        shown = _quiz_result(s, code[:matcher.MAX_CODE])
        if shown:
            return shown
    result = _page_seo(s, path)
    if result["status"] == 404 and path in MOVED:
        result = {**result, "status": 301, "location": config.SITE_URL + MOVED[path]}
    return result


def _page_seo(s: Session, path: str) -> dict:
    base, uni = config.SITE_URL, config.UNIVERSITY_NAME
    home_crumb = ("หน้าแรก", "/")

    if path.startswith("/quiz/result/"):
        return _result(path, "ผลแบบทดสอบหาสาขาที่ใช่", "คะแนน 6 ด้านและสาขาที่เหมาะ", "", index=False)
    if path in ("/admin", "/exec") or path.startswith("/exec/"):
        return _result(path, "ระบบจัดการ", "ภาพรวม ใบสมัคร ผู้ใช้ และ log สำหรับเจ้าหน้าที่", "", index=False)
    if any(path == p.rstrip("/") or path.startswith(p) for p in NOINDEX):
        return _result(path, "บัญชีผู้สมัคร", "พื้นที่ส่วนตัวของผู้สมัคร", "", index=False)

    if path == "/":
        faculties = _faculties(s)
        programs = [p for f in faculties for p in f.programs if p.is_open]
        rounds = list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at)))
        desc = (f"ทำแบบทดสอบหาคณะที่ใช่ 11 ข้อ รู้ผล 3 สาขาที่เหมาะ พร้อมค่าเล่าเรียนและทุน แล้วสมัครต่อได้ทันที "
                f"ข้อมูลหลักสูตร {len(programs)} สาขาและรอบรับสมัครของ{uni}")
        about = _home_about(uni)
        about_html = "".join(f"<h2>{escape(q)}</h2><p>{a}</p>" for q, a, _ in about)
        pages = list(s.scalars(select(KbDocument).where(KbDocument.is_public.is_(True))))
        n_faculties = sum(1 for f in faculties if any(p.is_open for p in f.programs))
        body = (f"<h1>เรียนต่อ{escape(uni)} ถามได้ทุกเรื่อง</h1>"
                f"<p>{SITE_NAME} ({SITE_NAME} Platform, {escape(config.UNIVERSITY_NAME_EN)}) {escape(desc)}</p>"
                f"{_home_facts(programs, n_faculties, rounds, pages)}{about_html}"
                "<h2>หาคณะที่ใช่ใน 4 ขั้น</h2><ol>"
                '<li>ทำ<a href="/quiz">แบบทดสอบหาคณะที่ใช่ 11 ข้อ</a> (ไม่ต้องสมัครสมาชิก ไม่เก็บคำตอบ)</li>'
                "<li>ได้ 3 สาขาที่เข้ากับคุณ พร้อม % เข้ากัน ค่าเล่าเรียน และทุนที่ขอได้</li>"
                '<li>กด "เริ่มสมัครเรียนที่สาขานี้เลย" ใบสมัครเลือกสาขาอันดับ 1 ไว้ให้ เปลี่ยนได้ '
                '(<a href="/apply">หน้าสมัครเรียน</a>)</li>'
                '<li>ดู<a href="/pages/scholarships">ทุนการศึกษาอื่น ๆ</a> หรือทำแบบทดสอบใหม่ได้ตลอด</li></ol>'
                f"<h2>หลักสูตรที่เปิดรับ</h2>{_program_links(programs, aeo._term_fees(pages))}<h2>รอบรับสมัคร</h2>{_rounds_html(rounds)}"
                '<h2>คำถามที่พบบ่อย</h2><p>คณะ หลักสูตร ค่าเทอม ทุน และวิธีสมัคร ตอบไว้ที่ '
                '<a href="/pages/faq">คำถามที่พบบ่อย</a></p>'
                + _sources_html(provenance.current(s), list(provenance.OFFICIAL_PAGES.values())))
        faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain}} for q, _, plain in about]}
        site = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": base, "inLanguage": "th",
                "description": about[0][2], "about": {"@type": "CollegeOrUniversity", "name": uni,
                                                       "url": provenance.OFFICIAL_SITE},
                "alternateName": [f"{SITE_NAME} Platform", f"SPU AI Ready {uni}"],
                "potentialAction": {"@type": "SearchAction", "target": f"{base}/search?q={{search_term_string}}",
                                    "query-input": "required name=search_term_string"}}
        return _result(path, f"{SITE_NAME}: เรียนต่อ{uni}", desc, body, [aeo.org_jsonld(base), site, faq])

    if path == "/programs":
        faculties = _faculties(s)
        body = "<h1>หลักสูตรทั้งหมด</h1>" + "".join(
            f'<h2><a href="/faculties/{escape(f.slug)}">{escape(f.name_th)}</a></h2><p>{escape(f.summary)}</p>'
            f"{_programs_table([p for p in f.programs if p.is_open])}"
            for f in faculties if any(p.is_open for p in f.programs))
        programs = [p for f in faculties for p in f.programs if p.is_open]
        body += _sources_html(provenance.current(s), [provenance.OFFICIAL_PAGES["programs"],
                                                      provenance.OFFICIAL_PAGES["tuition"]])
        items = {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i, "url": f"{base}/programs/{p.slug}", "name": p.name_th}
            for i, p in enumerate(programs, 1)]}
        return _result(path, "หลักสูตรทั้งหมด", f"หลักสูตรปริญญาตรีของ{uni} แยกตามคณะ พร้อมค่าเล่าเรียนและอาชีพหลังจบ", body,
                       [items, _breadcrumb(base, [home_crumb, ("หลักสูตร", path)])])

    m = re.fullmatch(r"/programs/([a-z0-9-]{1,120})", path)
    if m:
        p = s.scalar(select(Program).where(Program.slug == m.group(1))
                     .options(selectinload(Program.skills), selectinload(Program.faculty).selectinload(Faculty.programs)))
        if not p:
            return not_found(path)
        rounds = list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at)))
        rnd = aeo.current_round(rounds)
        faq = program_faq(p, rnd)
        fees_doc = s.scalar(select(KbDocument).where(KbDocument.url == "/pages/fees"))
        term = aeo._term_fees([fees_doc] if fees_doc else []).get(p.name_th)
        # the official fee table (term 1 / term 2 / whole course) wins over the stored per-term average
        title = (f"{p.name_th} {SHORT_UNI} ค่าเทอม 1 {term[0]} บาท" if term
                 else f"{p.name_th} {SHORT_UNI} ค่าเทอมเฉลี่ย {p.tuition_per_term:,.0f} บาท/เทอม" if p.tuition_per_term
                 else f"{p.name_th} {SHORT_UNI} ({p.name_en})")
        desc = (f"{p.name_th} ({p.name_en}) {p.faculty.name_th} {uni} เรียน {p.years} ปี {tuition_th(p)} "
                + (f"สมัคร{rnd.name} ถึง {_date(rnd.close_at)} " if rnd else "") + p.summary)
        st = provenance.current(s)
        answer = (f"{p.name_th} ({p.name_en}) เป็นหลักสูตร{p.degree} ของ{p.faculty.name_th} {uni} เรียน {p.years} ปี "
                  f"{tuition_th(p)} ปีการศึกษา {st['academic_year']}"
                  + (f" สมัครได้ใน{rnd.name} {_date(rnd.open_at)} ถึง {_date(rnd.close_at)}" if rnd else ""))
        fee = f"{p.tuition_per_term:,.0f} บาท" if p.tuition_per_term else "ยังไม่ประกาศ สอบถามมหาวิทยาลัย"
        facts = [("คณะ", f'<a href="/faculties/{escape(p.faculty.slug)}">{escape(p.faculty.name_th)}</a>'),
                 ("ปริญญา", escape(p.degree)), ("ระยะเวลาเรียน", f"{p.years} ปี"),
                 *([("ค่าเทอม 1", f"{escape(term[0])} บาท"), ("ค่าเทอม 2", f"{escape(term[1])} บาท")]
                   + ([("ตลอดหลักสูตร", f"{escape(term[2])} บาท")] if term[2] else []) if term else []),
                 ("ค่าเล่าเรียนเฉลี่ยต่อภาคการศึกษา", fee), ("ปีการศึกษา", escape(st["academic_year"])),
                 ("สถานะ", "เปิดรับสมัคร" if p.is_open else "ปิดรับ")]
        body = (f"<article><h1>{escape(p.name_th)}</h1><p>{escape(p.name_en)} · {escape(p.faculty.name_th)}</p>"
                f"<p><strong>สรุป:</strong> {escape(answer)}</p>"
                "<table><tbody>" + "".join(f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in facts)
                + "</tbody></table>"
                f"<h2>เรียนอะไร</h2><p>{escape(p.summary)}</p>"
                f"<h2>ทักษะที่ได้</h2><p>{escape(', '.join(k.skill for k in p.skills))}</p>"
                f"<h2>อาชีพหลังจบ</h2><p>{escape(p.careers) or 'มหาวิทยาลัยยังไม่ได้ระบุ'}</p>")
        if rnd:
            body += (f"<h2>คุณสมบัติผู้สมัคร ({escape(rnd.name)})</h2><p>{escape(rnd.requirements)}</p>"
                     '<p><a href="/admissions">ดูทุกรอบรับสมัคร</a> · '
                     f'<a href="/apply?program={p.id}">สมัครเรียนหลักสูตรนี้</a> · '
                     '<a href="/pages/scholarships">ทุนการศึกษา</a></p>')
        body += (f"<h2>สมัครเรียน{escape(p.name_th)} ใน 3 ขั้น</h2><ol>"
                 f'<li>ไม่แน่ใจว่าเหมาะไหม ลอง<a href="/quiz">แบบทดสอบหาคณะที่ใช่ 11 ข้อ</a></li>'
                 f'<li>กด <a href="/apply?program={p.id}">สมัครเรียนหลักสูตรนี้</a> ใบสมัครเลือกสาขานี้ไว้ให้ '
                 "เปลี่ยนสาขาได้ แนบ ปพ.1 และรูปถ่ายเป็นไฟล์ PDF แล้วกดยืนยันส่ง</li>"
                 '<li>เลือกทุนที่สนใจในใบสมัครส่วนที่ 6 และดูเงื่อนไขที่<a href="/pages/scholarships">หน้าทุนการศึกษา</a></li></ol>')
        related = [o for o in p.faculty.programs if o.id != p.id and o.is_open]
        body += _faq_html(faq)
        if related:
            body += f"<h2>หลักสูตรอื่นใน{escape(p.faculty.name_th)}</h2>{_program_links(related)}"
        pv = provenance.for_program(p, st)
        body += _sources_html(st, pv["source_urls"][1:], p.updated_at) + "</article>"
        return _result(path, title, desc, body,
                       [aeo.program_jsonld(p, base, rnd), _faq_jsonld(faq),
                        _breadcrumb(base, [home_crumb, ("หลักสูตร", "/programs"),
                                           (p.faculty.name_th, f"/faculties/{p.faculty.slug}"), (p.name_th, path)])],
                       index=p.is_open, og_type="article")

    m = re.fullmatch(r"/faculties/([a-z0-9-]{1,60})", path)
    if m:
        f = s.scalar(select(Faculty).where(Faculty.slug == m.group(1)).options(selectinload(Faculty.programs)))
        if not f:
            return not_found(path)
        programs = [p for p in f.programs if p.is_open]
        names = ", ".join(p.name_th for p in programs)
        desc = f"{f.name_th} {uni} ({f.name_en}) {f.summary} เปิดสอน {len(programs)} หลักสูตร: {names}"
        org = {"@context": "https://schema.org", "@type": "CollegeOrUniversity", "name": f"{f.name_th} {uni}",
               "alternateName": f.name_en, "url": base + path, "description": f.summary,
               "parentOrganization": {"@type": "CollegeOrUniversity", "name": uni, "url": base}}
        items = {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i, "url": f"{base}/programs/{p.slug}", "name": p.name_th}
            for i, p in enumerate(programs, 1)]}
        body = (f"<article><h1>{escape(f.name_th)}</h1><p>{escape(f.name_en)}</p>"
                f"<p><strong>สรุป:</strong> {escape(desc)}</p><p>{escape(f.summary)}</p>"
                f"<h2>หลักสูตรที่เปิดสอน</h2>{_program_links(programs)}"
                f"<h2>เปรียบเทียบหลักสูตรใน{escape(f.name_th)}</h2>{_programs_table(programs)}"
                '<p><a href="/admissions">รอบรับสมัคร</a> · <a href="/pages/fees">ค่าเทอมทุกหลักสูตร</a></p>'
                + _sources_html(provenance.current(s), [provenance.OFFICIAL_PAGES["programs"],
                                                        provenance.OFFICIAL_PAGES["tuition"]],
                                max([f.updated_at] + [p.updated_at for p in programs])) + "</article>")
        return _result(path, f"{f.name_th} {SHORT_UNI} ({f.name_en})", desc, body,
                       [org, items, _breadcrumb(base, [home_crumb, ("หลักสูตร", "/programs"), (f.name_th, path)])])

    if path == "/admissions":
        rounds = list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at)))
        now_open = [round_dict(r)["name"] for r in rounds if round_dict(r)["state"] == "open"]
        desc = (f"รอบรับสมัครนักศึกษาใหม่ของ{uni} "
                + (f"ตอนนี้เปิด{' '.join(now_open)} " if now_open else "") + "พร้อมคุณสมบัติและวันเปิดปิดรับสมัคร")
        events = [{"@context": "https://schema.org", "@type": "Event", "name": f"{r.name} {uni}",
                   "startDate": ict(r.open_at).isoformat(), "endDate": ict(r.close_at).isoformat(), "description": r.requirements,
                   "eventAttendanceMode": "https://schema.org/OnlineEventAttendanceMode",
                   "location": {"@type": "VirtualLocation", "url": f"{base}/admissions"},
                   "organizer": {"@type": "CollegeOrUniversity", "name": uni, "url": base}} for r in rounds]
        body = (f"<article><h1>รอบรับสมัคร</h1><p><strong>สรุป:</strong> {escape(desc)}</p>{_rounds_html(rounds)}"
                '<p><a href="/pages/how-to-apply">ขั้นตอนการสมัคร</a> · <a href="/apply">สมัครออนไลน์</a> · '
                '<a href="/pages/scholarships">ทุนการศึกษา</a></p>'
                + _sources_html(provenance.current(s), [provenance.OFFICIAL_PAGES["admissions"]],
                                max((r.updated_at for r in rounds), default=None)) + "</article>")
        return _result(path, f"รอบรับสมัคร TCAS {SHORT_UNI}", desc, body,
                       [*events, _breadcrumb(base, [home_crumb, ("รับสมัคร", path)])])

    if re.fullmatch(r"/pages/[a-z0-9-]{1,120}", path):
        d = s.scalar(select(KbDocument).where(KbDocument.url == path, KbDocument.is_public.is_(True)))
        if not d:
            return not_found(path)
        faq = answers.parse_faq(d.content) if path == answers.FAQ_URL else []
        paras = _page_body(d.content, faq)
        article = {"@context": "https://schema.org", "@type": "WebPage", "name": d.title, "url": base + path,
                   "inLanguage": "th", "dateModified": d.fetched_at.isoformat(),
                   "publisher": {"@type": "CollegeOrUniversity", "name": uni, "url": base}}
        title = d.title if "ศรีปทุม" in d.title else f"{d.title} {SHORT_UNI}"
        desc = faq[0][1] if faq else d.content
        st = provenance.current(s)
        body = (f"<article><h1>{escape(d.title)}</h1>{paras}"
                + _sources_html(st, [], d.updated_at) + "</article>")
        jsonld = [article, _breadcrumb(base, [home_crumb, (d.title, path)])] + ([_faq_jsonld(faq)] if faq else [])
        return _result(path, title, desc, body, jsonld, og_type="article")

    if path in STATIC:
        title, desc = STATIC[path]
        extra = {"/quiz": lambda: _quiz_html(base) + _quiz_examples(s) + _quiz_next_html(),
                 "/connect": _connect_html, "/chat": _chat_html}.get(path, lambda: "")()
        return _result(path, title, desc, f"<h1>{escape(title)}</h1><p>{escape(desc)}</p>{extra}",
                       [_breadcrumb(base, [home_crumb, (title, path)])])

    return not_found(path)
