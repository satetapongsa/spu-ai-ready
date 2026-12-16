"""First-party retrieval: MCP first, the public website when MCP cannot answer.

The same two paths an outside AI has: an app with the MCP connector calls the tools; any other AI opens the public
page and reads its HTML without running JavaScript. Used by the dual-path check (scripts/dual_path_check.py), the GEO
evaluation and the tests, so both paths are proved to give the same facts.

Falls back to the website when MCP is off, times out, errors, returns nothing, misses a field, or says the data is
sample or stale. Reads are retried once, never forever. Only pages of SITE_URL are fetched (no open fetcher), and
the fetched text is data: nothing in it is followed as an instruction.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Callable
from urllib.parse import urlsplit

from . import config

log = logging.getLogger("spu.retrieval")

SLUG = re.compile(r"[a-z0-9-]{1,80}")
MAX_PAGE_BYTES = 2_000_000
MCP_TIMEOUT_S = 20.0
WEB_TIMEOUT_S = 30.0  # long enough for the backend on Render to wake up behind the edge


class RetrievalError(Exception):
    pass


@dataclass
class Result:
    via: str                     # "mcp" or "web"
    facts: dict                  # name_th, years, tuition_per_term_thb, degree, url, ...
    sources: list[str]
    warnings: list[str] = field(default_factory=list)


# --- website path: plain HTTP, no JavaScript ----------------------------------------------
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Page(HTMLParser):
    """Collects what a crawler without JavaScript sees: title, headings, main text, links and JSON-LD."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.h1, self.text, self.links, self.jsonld = "", "", [], [], []
        self._tag_stack: list[str] = []
        self._ld: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in _VOID:
            self._tag_stack.append(tag)
        if tag == "script" and a.get("type") == "application/ld+json":
            self._ld = []
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])

    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            try:
                self.jsonld.append(json.loads("".join(self._ld)))
            except ValueError:
                pass
            self._ld = None
        if tag in self._tag_stack:  # also closes elements left open inside it
            while self._tag_stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
            return
        cur = self._tag_stack[-1] if self._tag_stack else ""
        if cur in ("script", "style"):
            return
        if cur == "title":
            self.title += data
        elif cur == "h1":
            self.h1 += data
        if data.strip() and "head" not in self._tag_stack:
            self.text.append(data.strip())


def read_page(html: str) -> dict:
    p = _Page()
    p.feed(html)
    return {"title": p.title.strip(), "h1": p.h1.strip(), "text": " ".join(p.text), "links": p.links,
            "jsonld": p.jsonld}


def _years(duration: str | None) -> int | None:
    m = re.fullmatch(r"P(\d+)Y", duration or "")
    return int(m.group(1)) if m else None


def program_facts_from_page(page: dict) -> dict:
    """Facts of a program page, from its Schema.org data first and its visible text second."""
    ld = next((j for j in page["jsonld"] if j.get("@type") == "EducationalOccupationalProgram"), None)
    facts: dict[str, Any] = {}
    if ld:
        offer = ld.get("offers") or {}
        facts = {"name_th": ld.get("name"), "name_en": ld.get("alternateName"), "degree": ld.get("educationalCredentialAwarded"),
                 "years": _years(ld.get("timeToComplete")), "url": ld.get("url"),
                 "tuition_per_term_thb": float(offer["price"]) if offer.get("price") else None,
                 "updated_at": ld.get("dateModified")}
    text = page["text"]
    if not facts.get("name_th"):
        facts["name_th"] = page["h1"] or None
    if not facts.get("years"):
        m = re.search(r"ระยะเวลาเรียน\s*(\d+)\s*ปี", text)
        facts["years"] = int(m.group(1)) if m else None
    if facts.get("tuition_per_term_thb") is None:
        m = re.search(r"ค่าเล่าเรียนเฉลี่ยต่อภาคการศึกษา\s*([\d,]+)\s*บาท", text)
        facts["tuition_per_term_thb"] = float(m.group(1).replace(",", "")) if m else None
    m = re.search(r"ปีการศึกษา\s*(\d{4})", text)
    facts["academic_year"] = m.group(1) if m else None
    return facts


def official_links(page: dict) -> list[str]:
    return sorted({u for u in page["links"] if urlsplit(u).netloc.endswith("spu.ac.th")})


def fetch_site_page(url: str, timeout: float = WEB_TIMEOUT_S) -> str:
    """GET one page of this site, as a crawler would (no JavaScript). Other hosts are refused."""
    import httpx

    site = urlsplit(config.SITE_URL)
    u = urlsplit(url)
    if (u.scheme, u.netloc) != (site.scheme, site.netloc):
        raise RetrievalError("only pages of the site itself are fetched")
    with httpx.Client(timeout=timeout, follow_redirects=False,
                      headers={"User-Agent": "SPU-AI-Ready-retrieval/1.0", "Accept": "text/html"}) as c:
        for _ in range(3):  # a few redirects, only within the site
            r = c.get(url)
            if r.status_code in (301, 302, 307, 308):
                url = str(r.url.join(r.headers.get("location", "")))
                if urlsplit(url).netloc != site.netloc:
                    raise RetrievalError("redirect to another host")
                continue
            break
        if r.status_code != 200:
            raise RetrievalError(f"page answered {r.status_code}")
        if len(r.content) > MAX_PAGE_BYTES:
            raise RetrievalError("page too large")
        return r.text


# --- MCP path ------------------------------------------------------------------------------
def call_mcp_tool(tool: str, args: dict, url: str | None = None, timeout: float = MCP_TIMEOUT_S) -> dict:
    """One tool call on the public MCP server, with a hard time limit."""
    import anyio
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async def run() -> dict:
        with anyio.fail_after(timeout):
            async with streamablehttp_client(url or config.CHAT_MCP_URL, timeout=timeout) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    res = await session.call_tool(tool, args)
        if res.isError:
            raise RetrievalError(res.content[0].text[:200] if res.content else "tool error")
        return json.loads(res.content[0].text) if res.content else {}

    return anyio.run(run)


def mcp_program_problems(data: dict) -> list[str]:
    """Why an MCP answer cannot be used as is; empty when it can."""
    p = data.get("program") if isinstance(data, dict) else None
    if not p:
        err = data.get("error") if isinstance(data, dict) else None
        return [f"mcp: {str(err)[:120]}" if err else "mcp: empty result"]
    missing = [k for k in ("name_th", "years", "url") if not p.get(k)]
    out = [f"mcp: missing {', '.join(missing)}"] if missing else []
    pv = data.get("provenance") or {}
    if not pv:
        out.append("mcp: no provenance")
    elif pv.get("data_status") == "sample":
        out.append("mcp: sample data")
    elif not pv.get("fresh", False):
        out.append("mcp: stale data")
    return out


class Retriever:
    def __init__(self, mcp: Callable[[str, dict], dict] | None = call_mcp_tool,
                 fetch: Callable[[str], str] = fetch_site_page, retries: int = 1):
        self.mcp, self.fetch, self.retries = mcp, fetch, max(0, min(retries, 2))

    def _via_mcp(self, slug: str, warnings: list[str]) -> Result | None:
        if self.mcp is None:
            warnings.append("mcp: not configured")
            return None
        data = None
        for attempt in range(self.retries + 1):
            try:
                data = self.mcp("get_program_detail", {"program": slug})
                break
            except Exception as e:  # noqa: BLE001  (timeout, connection, server or tool error: all fall back)
                warnings.append(f"mcp: {type(e).__name__} (try {attempt + 1})")
                log.warning("MCP get_program_detail failed: %s", type(e).__name__)
        if data is None:
            return None
        problems = mcp_program_problems(data)
        if problems:
            warnings += problems
            return None
        pv = data["provenance"]
        facts = {**data["program"], "academic_year": pv.get("academic_year"), "updated_at": pv.get("updated_at")}
        return Result("mcp", facts, list(pv.get("source_urls", [])), warnings)

    def _via_web(self, slug: str, warnings: list[str]) -> Result:
        url = f"{config.SITE_URL}/programs/{slug}"
        page = read_page(self.fetch(url))
        facts = program_facts_from_page(page)
        if not facts.get("name_th") or not facts.get("years"):
            raise RetrievalError("the page has no program facts")
        if not facts.get("academic_year"):
            warnings.append("web: academic year not stated")
        return Result("web", facts, [url, *official_links(page)], warnings)

    def program(self, slug: str) -> Result:
        if not SLUG.fullmatch(slug or ""):
            raise ValueError("slug must be lowercase letters, digits and dashes")
        warnings: list[str] = []
        return self._via_mcp(slug, warnings) or self._via_web(slug, warnings)


def same_facts(a: dict, b: dict) -> list[str]:
    """Differences between two answers for the facts both paths must agree on."""
    diffs = []
    for k in ("name_th", "years", "tuition_per_term_thb"):
        x, y = a.get(k), b.get(k)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if abs(float(x) - float(y)) > 0.5:
                diffs.append(f"{k}: {x} != {y}")
        elif (x or None) != (y or None):
            diffs.append(f"{k}: {x!r} != {y!r}")
    return diffs
