"""AEO check of every page in the sitemap, on the HTML that search engines and AI readers receive.

Each rule is something a page either has or has not: it is indexable, has one main heading, a description of its
own, structured data, and enough text that still fits in what a short reader takes in. No score is invented.
"""
from __future__ import annotations

import html
import re
from collections import Counter

from sqlalchemy.orm import Session

from . import config, seo
from .models import AeoFile

MIN_DESCRIPTION = 50
MIN_TEXT = 200
_NAV = re.compile(r"<nav\b.*?</nav>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")
_H1 = re.compile(r"<h1\b", re.I)
_LOC = re.compile(r"<loc>(.*?)</loc>")


def text_of(body_html: str) -> str:
    """The words on the page, without the menu."""
    return " ".join(html.unescape(_TAG.sub(" ", _NAV.sub(" ", body_html or ""))).split())


def check_page(page: dict) -> list[str]:
    if page["status"] != 200:
        return [f"เปิดหน้าไม่ได้ (status {page['status']})"]
    issues = []
    if "noindex" in page["robots"]:
        issues.append("ถูกสั่งไม่ให้เก็บเข้าดัชนี")
    if len(page["description"]) < MIN_DESCRIPTION:
        issues.append(f"คำอธิบายหน้าสั้นกว่า {MIN_DESCRIPTION} ตัวอักษร")
    if not page["jsonld"]:
        issues.append("ไม่มีข้อมูลโครงสร้าง (JSON-LD)")
    headings = len(_H1.findall(page["body_html"]))
    if headings != 1:
        issues.append(f"หัวข้อหลัก (h1) ต้องมี 1 อัน พบ {headings}")
    chars = len(text_of(page["body_html"]))
    if chars < MIN_TEXT:
        issues.append(f"เนื้อหาน้อย ({chars} ตัวอักษร)")
    elif chars > seo.READ_CHARS:
        issues.append(f"ยาว {chars:,} ตัวอักษร เกิน {seo.READ_CHARS:,} AI บางตัวอ่านไม่ถึงท้ายหน้า")
    return issues


def check_pages(pages: list[dict]) -> list[dict]:
    """One row per page, pages with something to fix first."""
    titles = Counter(p["title"] for p in pages)
    descriptions = Counter(p["description"] for p in pages)
    rows = []
    for p in pages:
        issues = check_page(p)
        if titles[p["title"]] > 1:
            issues.append("ชื่อหน้าซ้ำกับหน้าอื่น")
        if descriptions[p["description"]] > 1:
            issues.append("คำอธิบายหน้าซ้ำกับหน้าอื่น")
        rows.append({"path": p["path"], "title": p["title"], "chars": len(text_of(p["body_html"])), "issues": issues})
    return sorted(rows, key=lambda r: (-len(r["issues"]), r["path"]))


def audit(s: Session) -> list[dict]:
    sitemap = s.get(AeoFile, "sitemap.xml")
    urls = [html.unescape(u) for u in _LOC.findall(sitemap.content)] if sitemap else []
    paths = [u.removeprefix(config.SITE_URL) or "/" for u in urls]
    return check_pages([seo.page_seo(s, p) for p in paths])
