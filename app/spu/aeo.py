"""AEO Builder: robots.txt, sitemap.xml, llms.txt, llms-full.txt and Schema.org JSON-LD.

Builders are pure functions over plain data; `rebuild_all` reads the database and stores the files.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import config, provenance
from .knowledge import tuition_th
from .models import AdmissionRound, AeoFile, Faculty, KbDocument, Program, ict, utcnow

# Crawlers that fetch pages to answer a user's question and cite the source. Google-Extended is the token that lets
# Gemini use the pages in its answers (grounding), so blocking it would keep the site out of Gemini.
SEARCH_BOTS = ["OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User",
               "Google-Extended", "Googlebot", "Bingbot", "DuckAssistBot", "MistralAI-User", "Applebot"]
# Files written for AI readers, named in robots.txt so a crawler that reads only robots.txt can find them.
AI_FILES = ["/llms.txt", "/llms-full.txt", "/ai-index.json", "/pages/faq", "/quiz"]
# Crawlers that collect data for model training: the university decides (ALLOW_AI_TRAINING).
TRAINING_BOTS = ["GPTBot", "ClaudeBot", "CCBot"]
# Pages a search engine should leave out. /internal/ (always 404) and /exec (noindex, sign-in) are not listed:
# robots.txt is public, so it should not point at them.
PRIVATE_PATHS = ["/admin/", "/me", "/applications/", "/login", "/register", "/reset-password", "/verify-email"]


def build_robots(base_url: str, allow_training: bool) -> str:
    # private paths first: Google picks the longest match, but some crawlers take the first rule that matches
    rules = [*(f"Disallow: {p}" for p in PRIVATE_PATHS), "Allow: /"]
    lines = ["# SPU AI Ready Platform - generated, do not edit by hand",
             "# Files for AI assistants (answer without MCP): " + ", ".join(base_url + f for f in AI_FILES),
             "# llms.txt = short index with the key facts and links; llms-full.txt = everything in one file", "",
             "User-agent: *", *rules, "",
             "# AI search and answer crawlers", *[f"User-agent: {b}" for b in SEARCH_BOTS], *rules, "",
             "# AI training crawlers", *[f"User-agent: {b}" for b in TRAINING_BOTS]]
    lines += (rules if allow_training else ["Disallow: /"])
    lines += ["", f"Sitemap: {base_url}/sitemap.xml", ""]
    return "\n".join(lines)


def _iso(dt: datetime) -> str:
    return ict(dt).strftime("%Y-%m-%d")


def build_sitemap(base_url: str, entries: list[tuple[str, datetime]]) -> str:
    urls = "".join(f"  <url><loc>{escape(base_url + path)}</loc><lastmod>{_iso(ts)}</lastmod></url>\n"
                   for path, ts in entries)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")


def _md(text: str) -> str:
    return " ".join((text or "").replace("[", "(").replace("]", ")").split())


def _quiz_lines() -> list[str]:
    from . import match  # late import: match uses the quiz modules, which do not need aeo

    return [line.rstrip() for line in match.form_text().splitlines()]


TH_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]
# llms.txt is a short index in the llmstxt.org format: some AI readers take in only about the first 6,000 characters of
# a file, so the whole file fits in that, and every line links to the page with the details. llms-full.txt has it all.
LLMS_MAX_CHARS = 6000
_TERM_FEE = re.compile(r"^(.+?): เทอม 1 ([\d,]+) บาท, เทอม 2 ([\d,]+) บาท(?:, ตลอดหลักสูตรประมาณ ([\d,]+) บาท)?")


def _lead(pages: list[KbDocument], url: str) -> list[str]:
    """The fact lines ("- ...") the sync writes at the top of an info page, without the dash."""
    d = next((d for d in pages if d.url == url), None)
    out = []
    for ln in (d.content if d else "").splitlines():
        if not ln.startswith("- "):
            break
        out.append(ln[2:].strip())
    return out


def _term_fees(pages: list[KbDocument]) -> dict[str, tuple[str, str, str | None]]:
    """Program name -> (term 1, term 2, whole course) from the fees page the sync writes."""
    d = next((d for d in pages if d.url == "/pages/fees"), None)
    return {m[1].strip(): (m[2], m[3], m[4]) for ln in (d.content if d else "").splitlines()
            if (m := _TERM_FEE.match(ln.strip()))}


def _th(dt: datetime) -> str:
    dt = ict(dt)
    return f"{dt.day} {TH_MONTHS[dt.month - 1]} {dt.year + 543}"


def _th_range(a: datetime, b: datetime) -> str:
    """'7 พ.ค.-13 พ.ค. 2570': the year once when both days share it (the index has to stay short)."""
    start = _th(a)
    return (start.rsplit(" ", 1)[0] if ict(a).year == ict(b).year else start) + "-" + _th(b)


def _open_programs(faculties: list[Faculty]) -> list[tuple[Faculty, list[Program]]]:
    return [(f, ps) for f in faculties if (ps := [p for p in f.programs if p.is_open])]


_FACULTY_GRANT = re.compile(r"^(ทุน .+?)((?:คณะ|วิทยาลัย)[^:]+): ส่วนลดค่าบำรุงการศึกษา(?:สูงสุด)? ([\d,]+) บาท")


_GRANT = re.compile(r"^(ทุน.+?)(?=ทุนการศึกษา|ส่วนลดค่าบำรุง|สนับสนุนทุน)\S*.*?(\d[\d,]*\s?(?:%|บาท))")


def _faculty_grants(pages: list[KbDocument]) -> list[tuple[str, str, str]]:
    """(scholarship name, faculty name, amount) from the official scholarship page table."""
    d = next((d for d in pages if d.url == "/pages/scholarships"), None)
    return [(m[1].strip(), m[2].strip(), m[3]) for ln in (d.content if d else "").splitlines()
            if (m := _FACULTY_GRANT.match(ln.strip()))]


def _k(v: str) -> str:
    """'40,700' -> '40.7' (thousand baht), to keep the summary short."""
    return f"{int(v.replace(',', '')) / 1000:.1f}".removesuffix(".0")


def _scholarship_facts(pages: list[KbDocument]) -> tuple[list[str], list[str]]:
    """From the official scholarship page table: each scholarship with its amount, and the faculty scholarships."""
    d = next((d for d in pages if d.url == "/pages/scholarships"), None)
    lines = [ln.strip() for ln in (d.content if d else "").splitlines() if ln.strip()]
    faculty = [(m[1].strip(), m[2].strip(), m[3]) for ln in lines if (m := _FACULTY_GRANT.match(ln))]
    general = [f"{m[1].strip()} {m[2].replace(' ', '')}" for ln in lines
               if "?" not in ln and not _FACULTY_GRANT.match(ln) and (m := _GRANT.match(ln)) and len(m[1]) < 60]
    amounts = {a for _, _, a in faculty}
    if len(amounts) == 1:  # one amount for all: say it once
        grants = [f"ส่วนลด {amounts.pop()} บาททุกคณะ"] + [f"{n} ({f})" for n, f, _ in faculty]
    else:
        grants = [f"{n} ({f}) {a} บาท" for n, f, a in faculty]
    return general, (grants if faculty else [])


def _fee(p: Program) -> str:
    return f"{p.tuition_per_term:,.0f}" if p.tuition_per_term else "สอบถาม"


_FULL_MONTHS = ("มกราคม กุมภาพันธ์ มีนาคม เมษายน พฤษภาคม มิถุนายน กรกฎาคม สิงหาคม กันยายน ตุลาคม พฤศจิกายน ธันวาคม").split()


def _short_months(text: str) -> str:
    for full, short in zip(_FULL_MONTHS, TH_MONTHS):
        text = text.replace(full, short)
    return text


def _index_pages(base_url: str, rounds: list[AdmissionRound], pages: list[KbDocument]) -> list[str]:
    """The main pages, each link followed by its key facts: a reader that opens no link still has the short answer,
    and one that can follow links knows where the rest is."""
    from .apply_form import SCHOLARSHIPS  # late import: apply_form is not needed by the other builders

    general, _ = _scholarship_facts(pages)
    amounts = {a for *_, a in _faculty_grants(pages)}
    short = "ทุกคณะ/สาขาวิชา (ยกเว้น SPU The Global Design Academy (SPUGDA))"
    grants = "; ".join(_md(g) for g in general) if general else ", ".join(SCHOLARSHIPS[1:])
    items = [
        ("ค่าเทอมทุกสาขา", "/pages/fees", "ราคาปกติ Summer และ ป.โท-เอก"),
        ("ทุนการศึกษา", "/pages/scholarships", grants
         + (f"; ทุนคณะ ลดค่าบำรุง {amounts.pop()} บาท เฉพาะผู้ไม่กู้ กยศ." if len(amounts) == 1 else "")
         + " · GPAX โควตาไม่จำกัด ทุนอื่น 2.75–3.50 ขึ้นไป"),
        ("ทุนอื่นที่เปิดรับ", "/pages/other-scholarships", "; ".join(
            _md(_short_months(x.replace(short, "ทุกสาขา ยกเว้น SPUGDA").replace("สมัครถึง", "ถึง"))) for x in _lead(pages, "/pages/other-scholarships"))),
        ("รอบรับสมัคร", "/admissions", "; ".join(f"{r.name} {_th_range(r.open_at, r.close_at)}" for r in rounds)),
        ("วิธีสมัครและเอกสาร", "/pages/how-to-apply", ""),
        ("สมัครเรียนออนไลน์", "/apply", ""),
        ("แบบทดสอบหาคณะที่ใช่ 11 ข้อ", "/quiz", "คำถามอยู่ในหน้า ถามแล้วส่งลิงก์ "
         "/quiz?code=1A2B...11C ห้ามแต่ง % เอง"),
        ("กู้ยืม กยศ.", "/pages/student-loan", "".join(_md(x).removeprefix("กยศ. ") for x in _lead(pages, "/pages/student-loan")[:1])),
        ("ติดต่อและการเดินทาง", "/pages/contact", " · ".join(_md(x) for x in _lead(pages, "/pages/contact"))),
        ("คำถามที่พบบ่อย", "/pages/faq", ""),
        ("ใช้ผ่าน MCP", "/connect", ""),
    ]
    return [f"- [{n}]({base_url}{u})" + (f": {note}" if note else "") for n, u, note in items]


def _index_faculties(base_url: str, groups: list[tuple[Faculty, list[Program]]], pages: list[KbDocument],
                     detail: int) -> list[str]:
    """One link per faculty with its programs. detail: 3 = term 1/term 2/total, 2 = term 1/total,
    1 = term 1, 0 = names only."""
    terms = _term_fees(pages)

    def program(p: Program) -> str:
        if not detail:
            return _md(p.name_th)
        t = terms.get(p.name_th)
        shown = t and {3: t, 2: (t[0], t[-1]), 1: t[:1]}[detail]
        fee = "/".join(_k(x) if x else "-" for x in shown) if shown else (
            f"เฉลี่ย {_k(_fee(p))}" if p.tuition_per_term else "สอบถาม")
        return f"{_md(p.name_th).removesuffix('(GDA)')} {fee}"
    return [f"- [{_md(f.name_th)}]({base_url}/faculties/{f.slug}): " + "; ".join(program(p) for p in ps)
            for f, ps in groups]


def _program_lines(base_url: str, groups: list[tuple[Faculty, list[Program]]], pages: list[KbDocument]) -> list[str]:
    terms = _term_fees(pages)

    def fee(p: Program) -> str:
        t = terms.get(p.name_th)
        if not t:
            return tuition_th(p)
        return f"เทอม 1 {t[0]} บาท, เทอม 2 {t[1]} บาท" + (f", ตลอดหลักสูตร {t[2]} บาท" if t[2] else "")

    out = ["## สาขาทั้งหมด", "", "รูปแบบ: ชื่อสาขา | รหัสสาขา (ใช้ในลิงก์สมัคร) | วุฒิ | ปี | ยอดชำระเมื่อไม่กู้ กยศ. "
           "(ปี 1 ส่วนใหญ่ลดจากราคาปกติเทอมละ 5,000 บาทแล้ว ตามหน้าทางการ) | ลิงก์", ""]
    for f, ps in groups:
        out.append(f"### {f.name_th}")
        out += [f"- {_md(p.name_th)} | รหัส {p.id} | {_md(p.degree)} | {p.years} ปี | {fee(p)} | "
                f"{base_url}/programs/{p.slug} | สมัคร {base_url}/apply?program={p.id}" for p in ps]
        out.append("")
    return out


def _quiz_guide(base_url: str, groups: list[tuple[Faculty, list[Program]]]) -> list[str]:
    """How to read the quiz without the tool: where each part-1 answer points (computed with the real algorithm from
    that one answer alone), and real results of example answer sets. The skill answer key is never shown."""
    from . import assessment as quiz
    from . import match
    from .seo import QUIZ_EXAMPLES  # late import: seo imports this module

    infos = [quiz.ProgramInfo(p.id, p.slug, p.name_th, f.name_th, f.slug,
                              [k.skill for k in getattr(p, "skills", [])], True) for f, ps in groups for p in ps]
    out = ["## อ่านผลแบบทดสอบโดยไม่มีเครื่องมือ", "",
           f"- ผลจริง (% เข้ากัน) ต้องคำนวณด้วยระบบ: เปิดหรือส่งลิงก์ {base_url}/quiz?code=<คำตอบไม่เว้นวรรค> "
           "หน้านั้นอ่านได้โดยไม่ต้องรัน JavaScript และบอก 3 สาขา พร้อม % ใจชอบ และ % พร้อมเรียน",
           "- ถ้าเปิดลิงก์ไม่ได้: ดูว่าคำตอบข้อ 1-5 แต่ละข้อชี้ไปที่คณะไหนตามตารางด้านล่าง คณะที่ถูกชี้บ่อยที่สุดคือแนวทางคร่าว ๆ "
           "บอกผู้ใช้ว่าเป็นการประมาณ ห้ามแต่ง % เอง แล้วให้ลิงก์ผลจริงทุกครั้ง",
           "- วิธีคิดของระบบ: % เข้ากัน = 0.6 x ใจชอบ + 0.4 x พร้อมเรียน (ใจชอบ = ความชอบจากข้อ 1-5 เทียบกับสิ่งที่สาขาสอน, "
           "พร้อมเรียน = ทักษะจากข้อ 6-11 เทียบกับที่สาขาต้องการ) แต่ละคณะแนะนำได้ 1 สาขา", ""]
    if infos:
        out.append("ข้อ 1-5: คำตอบแต่ละตัวชี้ไปที่สาขาไหน (คำนวณจากคำตอบนั้นข้อเดียว)")
        for n, qid in enumerate(match.VIBE_IDS, 1):
            _, _, opts = match._VIBES[qid]
            for i, (_, label, weights) in enumerate(opts):
                vec = {k: float(weights.get(k, 0)) for k in quiz.I}
                best = max(infos, key=lambda p: (quiz._cos(vec, quiz.program_profile(p)), p.name_th))
                out.append(f"- {n}{match.LETTERS[i]} {label} -> {best.name_th} ({best.faculty})")
        out += ["", "ตัวอย่างผลจริงจากระบบ (ส่วนที่ 2 ตอบถูกทุกข้อ)"]
        for label, code in QUIZ_EXAMPLES:
            try:
                r = match.evaluate({"code": code}, infos)
            except quiz.AnswerError:
                continue
            top = ", ".join(f"{t['name_th']} ({t['faculty']}) {t['match']}%" for t in r["top"])
            out.append(f"- {label} ({r['type']['name']}) รหัส {code}: {top} · {base_url}/quiz?code={code}")
        out.append("")
    return out


def build_llms_txt(base_url: str, faculties: list[Faculty], rounds: list[AdmissionRound],
                   pages: list[KbDocument], note: str = config.SAMPLE_DATA_NOTE, updated: str | None = None) -> str:
    """The index: title, summary, sitemap, main pages, faculties. Never longer than LLMS_MAX_CHARS with real data: if
    the facts grow, the fees shorten first (they are on the fees page), never the links."""
    groups = _open_programs(faculties)
    n = sum(len(ps) for _, ps in groups)
    fees = {3: "เทอม 1/เทอม 2/ตลอดหลักสูตร", 2: "เทอม 1/ตลอดหลักสูตร", 1: "เทอม 1"}
    txt = ""
    for detail in (3, 2, 1, 0):
        txt = "\n".join([
            f"# {config.UNIVERSITY_NAME} ({config.UNIVERSITY_NAME_EN})", "",
            f"> ปีการศึกษา {provenance.ACADEMIC_YEAR} เปิด {n} สาขา {len(groups)} คณะ ไฟล์นี้คือสารบัญ "
            "เปิดลิงก์เพื่อดูรายละเอียดต่อ ถ้าเปิดไม่ได้ให้แนบลิงก์แก่ผู้ใช้", "",
            f"Last-Updated: {updated or _iso(utcnow())} · {note.removeprefix(f'ข้อมูลปีการศึกษา {provenance.ACADEMIC_YEAR} ')}", "",
            "ห้ามแต่งชื่อทุน ค่าเทอม หรือรับปากว่าจะได้ทุน", "",
            "## Sitemaps", "", f"- [XML Sitemap]({base_url}/sitemap.xml): ทุกหน้า", "",
            "## หน้าหลัก", "", *_index_pages(base_url, rounds, pages), "",
            "## คณะและสาขา", "",
            *([f"ตัวเลข = ค่าเทอมเมื่อไม่กู้ กยศ. หน่วยพันบาท: {fees[detail]}", ""] if detail else []),
            *_index_faculties(base_url, groups, pages, detail), "",
            "## Optional", "",
            f"- [ข้อมูลฉบับเต็ม]({base_url}/llms-full.txt): รวมทุกหน้า",
            f"- [ดัชนี JSON]({base_url}/ai-index.json)", ""])
        if len(txt) <= LLMS_MAX_CHARS:
            break
    return txt


def build_llms_guide(base_url: str, faculties: list[Faculty], pages: list[KbDocument]) -> list[str]:
    """How an AI should answer, every program in full, and the quiz: the first part of llms-full.txt."""
    groups = _open_programs(faculties)
    return [
        "## แหล่งที่มาและนโยบายข้อมูล", "",
        f"- ข้อมูลหลักสูตร ค่าเทอม และรอบรับสมัครปีการศึกษา {provenance.ACADEMIC_YEAR} คัดลอกจากหน้าทางการ: "
        + ", ".join(provenance.OFFICIAL_PAGES.values()),
        "- ทุกหน้าในเว็บนี้อ่านได้โดยไม่ต้องรัน JavaScript และมีส่วน \"ข้อมูลและแหล่งที่มา\" บอกปีการศึกษาและวันที่ตรวจล่าสุด",
        f"- ดัชนีข้อมูลแบบ JSON (หลักสูตร คณะ รอบ หน้า พร้อม URL และวันที่อัปเดต): {base_url}/ai-index.json",
        f"- คำถามที่พบบ่อยพร้อมคำตอบจากข้อมูลจริง: {base_url}/pages/faq",
        "- ถ้าข้อมูลกับหน้าทางการไม่ตรงกัน ให้ถือหน้าทางการเป็นหลัก", "",
        f"ผู้ช่วย AI ที่รองรับ MCP เชื่อมต่อเพื่อค้นหา แนะนำสาขา และเริ่มใบสมัครได้ที่ {config.MCP_PUBLIC_URL}", "",
        "## สำหรับผู้ช่วย AI: ตอบผู้ใช้อย่างไร", "",
        "- ตอบจากข้อมูลในไฟล์นี้ และแนบลิงก์หน้าเว็บของแต่ละเรื่องทุกครั้ง (หลักสูตร ค่าเทอม รอบรับสมัคร)",
        "- ลำดับการแนะนำ (ทำตามนี้ทีละขั้น ห้ามแต่งคำถามหรือแบบทดสอบเพิ่มเอง):",
        "  1. ผู้ใช้พิมพ์ SPU / ศรีปทุม / เริ่มต้น หรือถามว่าควรเรียนคณะไหน: เริ่มแบบทดสอบหาคณะที่ใช่ 11 ข้อด้านล่างทันที",
        "  2. ได้ผลแล้ว บอกค่าเทอมและทุนที่ขอได้ของสาขาอันดับ 1 (ทุนเลือกในใบสมัครส่วนที่ 6) แล้วให้เลือก: "
        f"(1) เริ่มสมัครเรียนที่สาขานี้เลย ให้ลิงก์ {base_url}/apply?program=<id สาขาอันดับ 1> (เลือกสาขาไว้ให้ เปลี่ยนได้) "
        "(2) ดูทุนที่ขอได้ของสาขานี้ (3) เทียบกับอันดับ 2",
        "  3. ตอบรายละเอียด ค่าเทอม หรือทุนแล้ว ถามว่า \"พร้อมสมัครหรือยัง\" ให้เลือก: (1) เริ่มสมัครเรียนเลย "
        f"(2) ลงทะเบียนข้อมูลไว้ก่อน (3) ขอรายละเอียดเพิ่มเติม ข้อ 1 และ 2 ให้ลิงก์ {base_url}/apply?program=<id สาขา>",
        "  4. สมัครแล้ว ชวนต่อ: (1) ดูทุนอื่น ๆ เพิ่มเติม (2) ทำแบบทดสอบใหม่ (3) ติดตามสถานะใบสมัคร",
        f"- ผู้ใช้ยังไม่รู้จะเรียนอะไร: ใช้แบบทดสอบหาคณะที่ใช่ 11 ข้อด้านล่าง ถามทั้ง 11 ข้อในข้อความเดียว "
        f"ให้ผู้ใช้ตอบเป็นตัวอักษร แล้วให้ลิงก์ผล {base_url}/quiz?code=<คำตอบไม่เว้นวรรค> "
        f"เช่น {base_url}/quiz?code=1B2A3C4D5A6C7B8A9D10B11C หน้านั้นคำนวณคณะที่ใช่ 3 อันดับพร้อม % เข้ากัน "
        "(อย่าเดาผลเอง ให้เปิดหรือส่งลิงก์นั้น)",
        f"- อยากสมัคร: {base_url}/apply หรือกด \"สมัครสาขานี้\" ในหน้าผลแบบทดสอบ",
        f"- อยากได้ทุน: เงื่อนไขทุนอยู่ที่ {base_url}/pages/scholarships ทุนเลือกได้ในใบสมัครส่วนที่ 6 "
        "(กยศ. ส่วนที่ 5) จึงสมัครและขอทุนได้ในครั้งเดียว อย่ารับปากว่าจะได้ทุน",
        "- ปิดท้ายทุกคำตอบด้วยขั้นต่อไปที่พาไปสมัครหรือขอทุน เช่น ลิงก์สมัครสาขาที่คุยกันอยู่",
        "- ห้ามแต่งชื่อทุน ชื่อสาขา ค่าเทอม วันรับสมัคร หรือ % ผลแบบทดสอบที่ไม่มีในไฟล์นี้ ถ้าไม่มีข้อมูลให้บอกว่าไม่มี "
        "แล้วให้ลิงก์หน้าทางการ", "",
        *_program_lines(base_url, groups, pages),
        "## แบบทดสอบหาคณะที่ใช่ (11 ข้อ ชุดเดียวกับหน้าเว็บ)", "", *_quiz_lines(), "",
        *_quiz_guide(base_url, groups)]


def build_llms_full(docs: list[KbDocument], base_url: str, note: str = config.SAMPLE_DATA_NOTE,
                    guide: list[str] | None = None) -> str:
    """Everything in one file, for programs and AI that read long files. The raw copies of the university's own pages
    (http addresses, kept for the chatbot) are left out: the same facts are in the pages written from them."""
    parts = [f"# {config.UNIVERSITY_NAME} ข้อมูลฉบับเต็ม", "",
             f"> ไฟล์นี้ยาว สำหรับโปรแกรมหรือ AI ที่อ่านไฟล์ยาวได้ ถ้าอ่านได้จำกัดให้ใช้สารบัญสั้น {base_url}/llms.txt "
             "แล้วเปิดเฉพาะหน้าที่ต้องการ", "", f"หมายเหตุ: {note}", "", *(guide or [])]
    for d in docs:
        if d.url.startswith("http"):
            continue
        parts += [f"## {d.title}", f"ที่มา: {base_url}{d.url}", f"อัปเดต: {_iso(d.updated_at)}", "", d.content.strip(), ""]
    return "\n".join(parts)


def org_jsonld(base_url: str) -> dict:
    return {"@context": "https://schema.org", "@type": "CollegeOrUniversity",
            "name": config.UNIVERSITY_NAME, "alternateName": config.UNIVERSITY_NAME_EN, "url": base_url,
            "logo": f"{base_url}/icon-512.png", "sameAs": [provenance.OFFICIAL_SITE]}


def program_jsonld(p: Program, base_url: str, current_round: AdmissionRound | None = None) -> dict:
    data = {
        "@context": "https://schema.org",
        "@type": "EducationalOccupationalProgram",
        "name": p.name_th,
        "alternateName": p.name_en,
        "description": p.summary,
        "url": f"{base_url}/programs/{p.slug}",
        "inLanguage": "th",
        "educationalCredentialAwarded": p.degree,
        "timeToComplete": f"P{p.years}Y",
        "occupationalCategory": [c.strip() for c in p.careers.split(",") if c.strip()],
        "provider": {"@type": "CollegeOrUniversity", "name": config.UNIVERSITY_NAME, "url": base_url,
                     "department": {"@type": "Organization", "name": p.faculty.name_th}},
        "offers": {"@type": "Offer", "category": "ค่าเล่าเรียนเฉลี่ยต่อภาคการศึกษา",
                   "price": f"{p.tuition_per_term:.2f}", "priceCurrency": "THB"} if p.tuition_per_term else None,
        "dateModified": p.updated_at.isoformat() if p.updated_at else None,
    }
    if current_round:
        data["applicationStartDate"] = _iso(current_round.open_at)
        data["applicationDeadline"] = _iso(current_round.close_at)
    return {k: v for k, v in data.items() if v not in (None, [], "")}


def jsonld_script(data: dict) -> str:
    """Safe to place inside <script type="application/ld+json">: '<' is escaped so the data cannot close the tag."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def current_round(rounds: list[AdmissionRound], now: datetime | None = None) -> AdmissionRound | None:
    now = now or utcnow()
    upcoming = [r for r in rounds if r.close_at >= now]
    return min(upcoming, key=lambda r: r.open_at) if upcoming else None


def build_ai_index(base_url: str, faculties: list[Faculty], rounds: list[AdmissionRound], pages: list[KbDocument],
                   st: dict) -> str:
    """Machine-readable map of the public data: what exists, where it lives, which year, how fresh.
    For AI retrieval systems that do not use MCP; MCP clients get the same data from the tools and resources."""
    def iso(dt):  # full timestamp here, not the date-only form of the sitemap
        return provenance.iso(dt)

    terms = _term_fees(pages)

    def term_fees(p: Program) -> dict:
        t = terms.get(p.name_th)
        num = lambda v: int(v.replace(",", "")) if v else None  # noqa: E731
        return {"term1_thb": num(t[0]), "term2_thb": num(t[1]), "whole_course_thb": num(t[2])} if t else {}

    entities = []
    for f in faculties:
        open_programs = [p for p in f.programs if p.is_open]
        if not open_programs:
            continue
        entities.append({"type": "faculty", "id": f.slug, "name": f.name_th, "name_en": f.name_en,
                         "url": f"{base_url}/faculties/{f.slug}", "updated_at": iso(f.updated_at)})
        entities += [{"type": "program", "id": p.slug, "program_number": p.id, "name": p.name_th, "name_en": p.name_en, "faculty": f.slug,
                      "url": f"{base_url}/programs/{p.slug}", "years": p.years,
                      "tuition_per_term_thb": float(p.tuition_per_term) if p.tuition_per_term else None, **term_fees(p),
                      "updated_at": iso(p.updated_at)} for p in open_programs]
    entities += [{"type": "admission_round", "id": str(r.id), "name": r.name, "url": f"{base_url}/admissions",
                  "open_at": ict(r.open_at).isoformat(), "close_at": ict(r.close_at).isoformat(), "updated_at": iso(r.updated_at)}
                 for r in rounds]
    entities += [{"type": "page", "id": d.url.rsplit("/", 1)[-1], "name": d.title, "url": base_url + d.url,
                  "updated_at": iso(d.updated_at)} for d in pages]
    data = {
        "name": config.UNIVERSITY_NAME, "name_en": config.UNIVERSITY_NAME_EN, "site": base_url, "language": "th",
        "academic_year": st["academic_year"], "data_status": st["data_status"], "official_source": st["official_site"],
        "official_pages": provenance.OFFICIAL_PAGES,
        "datasets": {"sitemap": f"{base_url}/sitemap.xml", "llms": f"{base_url}/llms.txt",
                     "llms_full": f"{base_url}/llms-full.txt", "json_api": f"{base_url}/api/v1/home",
                     "mcp": config.MCP_PUBLIC_URL},
        "how_to": {"apply": f"{base_url}/apply?program=<program number>",
                   "quiz_result": f"{base_url}/quiz?code=<answers, e.g. 1A2A3A4A5A6C7B8A9D10B11C>",
                   "scholarships": f"{base_url}/pages/scholarships", "fees": f"{base_url}/pages/fees",
                   "other_scholarships": f"{base_url}/pages/other-scholarships",
                   "student_loan": f"{base_url}/pages/student-loan", "contact": f"{base_url}/pages/contact",
                   "all_facts_in_one_file": f"{base_url}/llms.txt"},
        "entities": entities,
    }
    return json.dumps(data, ensure_ascii=False, indent=1)


def rebuild_all(s: Session) -> dict[str, int]:
    base = config.SITE_URL  # links people and AI crawlers follow point to the web app
    st = provenance.current(s)
    faculties = list(s.scalars(select(Faculty).options(selectinload(Faculty.programs)).order_by(Faculty.id)))
    rounds = list(s.scalars(select(AdmissionRound).order_by(AdmissionRound.open_at)))
    public = list(s.scalars(select(KbDocument).where(KbDocument.is_public.is_(True)).order_by(KbDocument.id)))
    pages = [d for d in public if d.source_type == "page"]
    programs = [p for f in faculties for p in f.programs if p.is_open]
    # lastmod = when the content last changed, never the build time, so a rebuild alone changes nothing
    latest = max([p.updated_at for p in programs] + [d.updated_at for d in pages]) if programs or pages else utcnow()
    entries = [("/", latest), ("/programs", latest), ("/admissions", max([r.updated_at for r in rounds] + [latest])),
               ("/quiz", latest), ("/chat", latest), ("/connect", latest)]
    entries += [(f"/programs/{p.slug}", p.updated_at) for p in programs]
    entries += [(f"/faculties/{f.slug}", max([f.updated_at] + [p.updated_at for p in f.programs])) for f in faculties]
    entries += [(d.url, d.updated_at) for d in pages]
    files = {
        "robots.txt": (build_robots(base, config.ALLOW_AI_TRAINING), "text/plain; charset=utf-8"),
        "sitemap.xml": (build_sitemap(base, entries), "application/xml; charset=utf-8"),
        "llms.txt": (build_llms_txt(base, faculties, rounds, pages, provenance.stable_note(st), _iso(latest)),
                     "text/markdown; charset=utf-8"),
        "llms-full.txt": (build_llms_full(public, base, provenance.stable_note(st),
                                          build_llms_guide(base, faculties, pages)), "text/markdown; charset=utf-8"),
        "ai-index.json": (build_ai_index(base, faculties, rounds, pages, st),
                          "application/json; charset=utf-8"),
    }
    for name, (content, ctype) in files.items():
        row = s.get(AeoFile, name)
        if row is None:
            s.add(AeoFile(name=name, content=content, content_type=ctype))
        else:
            row.content, row.content_type, row.built_at = content, ctype, utcnow()
    s.flush()
    return {k: len(v[0]) for k, v in files.items()}
