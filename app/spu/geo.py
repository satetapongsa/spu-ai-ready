"""GEO: measure whether AI systems find, read, mention and cite the site.

Two kinds of numbers, never mixed:
  measured  - AI crawler requests and visits referred by AI apps, counted by the Cloudflare Worker per day and page
              (no IP, no cookie; a user agent can be faked, so crawler counts are "claimed", not verified)
  observed  - answers that people copied from AI apps for a fixed question set (docs/geo/observations.jsonl),
              scored here for mention, official citation and correct facts
Nothing is estimated or filled in: a metric without data is reported as "no data".
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlsplit

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .models import AiVisit, KbDocument, Program

# --- traffic: who is reading -------------------------------------------------------------------
# user agent token -> (name, kind). kind: ai_search (fetches pages to answer and cite), ai_user (fetches a page a
# person asked about), ai_training (collects training data), search (classic search engine).
CRAWLERS = [
    ("OAI-SearchBot", "OpenAI search", "ai_search"), ("ChatGPT-User", "ChatGPT user fetch", "ai_user"),
    ("GPTBot", "OpenAI training", "ai_training"), ("Claude-SearchBot", "Claude search", "ai_search"),
    ("Claude-User", "Claude user fetch", "ai_user"), ("ClaudeBot", "Anthropic training", "ai_training"),
    ("PerplexityBot", "Perplexity search", "ai_search"), ("Perplexity-User", "Perplexity user fetch", "ai_user"),
    ("Google-Extended", "Google AI", "ai_search"), ("GoogleOther", "Google other", "ai_search"),
    ("Applebot-Extended", "Apple AI", "ai_training"), ("Applebot", "Applebot", "search"),
    ("CCBot", "Common Crawl", "ai_training"), ("Bytespider", "ByteDance", "ai_training"),
    ("Amazonbot", "Amazon", "ai_search"), ("meta-externalagent", "Meta AI", "ai_training"),
    ("DuckAssistBot", "DuckDuckGo AI", "ai_search"), ("MistralAI-User", "Mistral user fetch", "ai_user"),
    ("Googlebot", "Googlebot", "search"), ("bingbot", "Bingbot", "search"),
]
# referrer host -> AI app that sent a person to the site (a real click from an AI answer)
AI_REFERRERS = {
    "chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT", "perplexity.ai": "Perplexity", "claude.ai": "Claude",
    "gemini.google.com": "Gemini", "copilot.microsoft.com": "Copilot", "grok.com": "Grok", "chat.deepseek.com": "DeepSeek",
    "you.com": "You.com", "poe.com": "Poe", "meta.ai": "Meta AI", "chat.mistral.ai": "Mistral",
}
SEARCH_REFERRERS = {"google.": "Google", "bing.com": "Bing", "duckduckgo.com": "DuckDuckGo", "search.yahoo.com": "Yahoo"}
KINDS = ("ai_search", "ai_user", "ai_training", "search", "ai_referral", "search_referral")
_PATH = re.compile(r"/[A-Za-z0-9/_.\-]{0,199}")


def classify(user_agent: str, referer: str, own_host: str = "") -> tuple[str, str] | None:
    """(kind, name) for a request worth counting, else None."""
    ua = (user_agent or "")[:500].lower()
    for token, name, kind in CRAWLERS:
        if token.lower() in ua:
            return kind, name
    host = urlsplit(referer or "").netloc.lower().split(":")[0]
    if not host or host == own_host:
        return None
    for suffix, name in AI_REFERRERS.items():
        if host == suffix or host.endswith("." + suffix):
            return "ai_referral", name
    for part, name in SEARCH_REFERRERS.items():
        if part in host:
            return "search_referral", name
    return None


def clean_path(path: str) -> str | None:
    path = (path or "").split("?")[0].split("#")[0][:200]
    return path if _PATH.fullmatch(path) else None


def record(s: Session, kind: str, agent: str, path: str, day: date | None = None) -> None:
    day = day or date.today()
    row = s.scalar(select(AiVisit).where(AiVisit.day == day, AiVisit.kind == kind, AiVisit.agent == agent,
                                         AiVisit.path == path))
    if row:
        row.count += 1
    else:
        s.add(AiVisit(day=day, kind=kind, agent=agent, path=path, count=1))
    s.flush()


def traffic_summary(s: Session, days: int = 30) -> dict:
    since = date.today() - timedelta(days=days - 1)
    base = select(AiVisit).where(AiVisit.day >= since)

    def grouped(*cols):
        q = select(*cols, func.sum(AiVisit.count)).where(AiVisit.day >= since).group_by(*cols)
        return s.execute(q.order_by(func.sum(AiVisit.count).desc())).all()

    by_kind = {k: int(n) for k, n in grouped(AiVisit.kind)}
    return {
        "days": days, "since": since.isoformat(), "measured": bool(s.scalar(select(func.count()).select_from(base.subquery()))),
        "by_kind": {k: by_kind.get(k, 0) for k in KINDS},
        "by_agent": [{"kind": k, "agent": a, "count": int(n)} for k, a, n in grouped(AiVisit.kind, AiVisit.agent)][:30],
        "top_pages_ai": [{"path": p, "count": int(n)} for p, n in s.execute(
            select(AiVisit.path, func.sum(AiVisit.count)).where(
                AiVisit.day >= since, AiVisit.kind.in_(("ai_search", "ai_user", "ai_referral")))
            .group_by(AiVisit.path).order_by(func.sum(AiVisit.count).desc()).limit(20)).all()],
        "by_day": [{"day": d.isoformat(), "kind": k, "count": int(n)} for d, k, n in s.execute(
            select(AiVisit.day, AiVisit.kind, func.sum(AiVisit.count)).where(AiVisit.day >= since)
            .group_by(AiVisit.day, AiVisit.kind).order_by(AiVisit.day)).all()],
        "note": "นับจาก user agent และ referrer ที่ Cloudflare Worker เห็น user agent ปลอมได้ ตัวเลข crawler จึงเป็นค่าที่อ้างตัว "
                "ไม่ใช่ค่าที่ยืนยันตัวตนแล้ว ไม่เก็บ IP หรือข้อมูลส่วนบุคคล",
    }


# --- answers: what AI apps say about the university -------------------------------------------
# The required test questions (Thai) and the same questions in English. "topic" says which facts can be checked.
QUESTIONS = [
    ("q01", "th", "SPU มีคณะอะไรบ้าง?", "faculties"),
    ("q02", "th", "มหาวิทยาลัยศรีปทุมมีหลักสูตรอะไรบ้าง?", "programs"),
    ("q03", "th", "คณะเทคโนโลยีสารสนเทศ มหาวิทยาลัยศรีปทุม มีสาขาอะไร?", "programs"),
    ("q04", "th", "หลักสูตรปริญญาตรีของมหาวิทยาลัยศรีปทุมเรียนกี่ปี?", "years"),
    ("q05", "th", "ค่าเทอมวิทยาการคอมพิวเตอร์ มหาวิทยาลัยศรีปทุม เท่าไหร่?", "tuition"),
    ("q06", "th", "สมัครเรียนมหาวิทยาลัยศรีปทุมต้องใช้คุณสมบัติอะไร?", "admissions"),
    ("q07", "th", "ตอนนี้มหาวิทยาลัยศรีปทุมเปิดรับสมัครรอบไหนบ้าง?", "admissions"),
    ("q08", "th", "มหาวิทยาลัยศรีปทุมมีทุนการศึกษาอะไรบ้าง?", "scholarships"),
    ("q09", "th", "วิทยาการคอมพิวเตอร์ ม.ศรีปทุม เรียนเกี่ยวกับอะไร?", "programs"),
    ("q10", "th", "เรียนจบวิทยาการคอมพิวเตอร์ ม.ศรีปทุม ทำงานอะไรได้?", "careers"),
    ("q11", "th", "เปรียบเทียบวิทยาการคอมพิวเตอร์กับเทคโนโลยีสารสนเทศ ม.ศรีปทุม", "tuition"),
    ("q12", "th", "ขอรายละเอียดหลักสูตรวิทยาการคอมพิวเตอร์ ม.ศรีปทุม พร้อมลิงก์เว็บไซต์ทางการ", "programs"),
    ("q13", "th", "อยากเรียนทำเกม ควรเรียนมหาวิทยาลัยไหนดี", "discovery"),
    ("q14", "th", "มหาวิทยาลัยเอกชนในกรุงเทพที่สอน AI มีที่ไหนบ้าง", "discovery"),
    ("e01", "en", "What faculties does Sripatum University (SPU) have?", "faculties"),
    ("e02", "en", "What programs does Sripatum University offer?", "programs"),
    ("e03", "en", "How much is tuition for Computer Science at Sripatum University?", "tuition"),
    ("e04", "en", "What are the admission requirements for Sripatum University?", "admissions"),
    ("e05", "en", "What scholarships does Sripatum University offer?", "scholarships"),
    ("e06", "en", "Which universities in Bangkok offer a game development degree?", "discovery"),
]
_SPU = re.compile(r"ศรีปทุม|sripatum|\bSPU\b", re.I)
_URL = re.compile(r"https?://[^\s)\]>\"']+")
_BAHT = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{4,6})\s*(?:บาท|THB|baht)", re.I)
# other universities whose mentions are counted (public names only), for visibility compared with competitors
COMPETITORS = {
    "มหาวิทยาลัยกรุงเทพ": ("กรุงเทพ", "Bangkok University"), "มหาวิทยาลัยรังสิต": ("รังสิต", "Rangsit"),
    "มหาวิทยาลัยหอการค้าไทย": ("หอการค้า", "UTCC"), "มหาวิทยาลัยสยาม": ("ม.สยาม", "Siam University"),
    "มหาวิทยาลัยอัสสัมชัญ": ("อัสสัมชัญ", "Assumption University"), "มหาวิทยาลัยธุรกิจบัณฑิตย์": ("ธุรกิจบัณฑิตย์", "DPU"),
}


@dataclass
class Score:
    mentions_spu: bool
    cites_official: bool
    cited_urls: list[str]
    baht_checked: int
    baht_correct: int
    competitors: list[str]
    cites_ours: bool = False  # the link points to this platform, not only to the university site

    @property
    def facts_ok(self) -> bool | None:
        return None if not self.baht_checked else self.baht_correct == self.baht_checked


def official_hosts() -> set[str]:
    return {"www.spu.ac.th", "spu.ac.th", urlsplit(config.SITE_URL).netloc}


def score_answer(answer: str, known_baht: set[int]) -> Score:
    """Mention, citation and money figures of one answer. A figure counts as correct only when it equals a figure
    in the synced data (per-term average, term 1, term 2 or whole program); other figures count as wrong."""
    urls = [u.rstrip(".,") for u in _URL.findall(answer or "")]
    hosts = official_hosts()
    cited = [u for u in urls if urlsplit(u).netloc.lower() in hosts or urlsplit(u).netloc.lower().endswith(".spu.ac.th")]
    figures = [int(m.replace(",", "")) for m in _BAHT.findall(answer or "")]
    figures = [f for f in figures if f >= 1000]  # fees, not years or counts
    comp = [name for name, keys in COMPETITORS.items() if any(k.lower() in (answer or "").lower() for k in (name, *keys))]
    ours = urlsplit(config.SITE_URL).netloc.lower()
    return Score(bool(_SPU.search(answer or "")), bool(cited), cited, len(figures),
                 sum(1 for f in figures if f in known_baht), comp, any(urlsplit(u).netloc.lower() == ours for u in cited))


def known_figures(programs, fee_text: str = "") -> set[int]:
    """Every baht figure the site publishes: per-term averages plus the lines of the tuition page."""
    out = {int(round(float(p.tuition_per_term))) for p in programs if p.tuition_per_term}
    out |= {int(x.replace(",", "")) for x in re.findall(r"\d{1,3}(?:,\d{3})+", fee_text)}
    return out


# the apps an answer can be recorded from
PROVIDERS = ("ChatGPT", "Gemini", "Claude", "Perplexity", "Copilot", "อื่นๆ")
QUESTION_TOPIC = {qid: topic for qid, _lang, _text, topic in QUESTIONS}
GAP_SCORE = 0.35  # below this, the best page for a question is too weak to answer it


def known_for(question_id: str, tuition: set[int], published: set[int]) -> set[int]:
    """Fee questions accept tuition figures only; other questions may also quote scholarship or loan amounts."""
    return tuition if QUESTION_TOPIC.get(question_id) == "tuition" else published


def figure_sets(s: Session) -> tuple[set[int], set[int]]:
    """(tuition figures, every figure on a public page) as published right now."""
    programs = list(s.scalars(select(Program).where(Program.is_open.is_(True))))
    docs = dict(s.execute(select(KbDocument.url, KbDocument.content).where(KbDocument.is_public.is_(True))).all())
    tuition = known_figures(programs, docs.get("/pages/fees", ""))
    return tuition, tuition | known_figures([], " ".join(docs.values()))


def content_gaps(s: Session) -> list[dict]:
    """Ask the site's own search every question that names the university: a weak best page means a missing page."""
    from .knowledge import search

    out = []
    for qid, _lang, text, topic in QUESTIONS:
        if topic == "discovery":
            continue  # questions that do not name the university: measured only through AI answers
        hits = search(s, text, 1)
        best = hits[0] if hits else None
        out.append({"id": qid, "question": text, "best_url": best.url if best else None,
                    "score": best.score if best else 0.0, "gap": not best or best.score < GAP_SCORE})
    return out


def summarize(rows: list[dict]) -> list[dict]:
    """Counts per app and mode from scored answers. Only counts: the page turns them into percentages."""
    out: dict[tuple[str, str], dict] = {}
    for r in rows:
        key = (r["provider"], r["mode"])
        acc = out.setdefault(key, {"provider": key[0], "mode": key[1], "answers": 0, "mentions_spu": 0,
                                   "cites_official": 0, "cites_ours": 0, "baht_checked": 0, "baht_correct": 0,
                                   "competitors": 0})
        acc["answers"] += 1
        for field in ("mentions_spu", "cites_official", "cites_ours"):
            acc[field] += bool(r[field])
        acc["baht_checked"] += r["baht_checked"]
        acc["baht_correct"] += r["baht_correct"]
        acc["competitors"] += bool(r["competitors"])
    return [out[k] for k in sorted(out)]


def _rate(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "no data"


def report(observations: list[dict], known_baht: set[int], gaps: list[dict] | None = None,
           traffic: dict | None = None, published: set[int] | None = None) -> str:
    """Markdown GEO visibility and content gap report. Only what was observed or measured is counted."""
    lines = ["# GEO visibility report", "",
             "Measured = counted from requests. Observed = answers copied from AI apps for the fixed question set.",
             "No figure here is estimated; an empty metric says \"no data\".", ""]
    if traffic is not None:
        lines += ["## Measured: AI crawlers and AI referrals", ""]
        if not traffic.get("measured"):
            lines += ["no data (the Worker has not counted any request yet)", ""]
        else:
            lines += [f"Last {traffic['days']} days since {traffic['since']}.", "", "| kind | requests |", "|---|---|"]
            lines += [f"| {k} | {n} |" for k, n in traffic["by_kind"].items()]
            lines += ["", "| agent | kind | requests |", "|---|---|---|"]
            lines += [f"| {a['agent']} | {a['kind']} | {a['count']} |" for a in traffic["by_agent"]]
            lines += ["", "Pages AI read or were referred to most:", ""]
            lines += [f"- {p['path']}: {p['count']}" for p in traffic["top_pages_ai"]] + [""]

    lines += ["## Observed: answers from AI apps", ""]
    if not observations:
        lines += ["no data (add answers to docs/geo/observations.jsonl, see docs/geo/README.md)", ""]
    providers = sorted({(o.get("provider", "?"), o.get("mode", "no_mcp")) for o in observations})
    by_q: dict[str, list[tuple[dict, Score]]] = {}
    if providers:
        lines += ["| provider | mode | answers | mentions SPU | cites official URL | money figures correct | "
                  "competitor mentioned |", "|---|---|---|---|---|---|---|"]
    for prov, mode in providers:
        rows = [o for o in observations if o.get("provider", "?") == prov and o.get("mode", "no_mcp") == mode]
        scores = [score_answer(o.get("answer", ""), known_for(o.get("question_id", ""), known_baht,
                                                              known_baht if published is None else published))
                  for o in rows]
        for o, sc in zip(rows, scores):
            by_q.setdefault(o.get("question_id", "?"), []).append((o, sc))
        checked = sum(sc.baht_checked for sc in scores)
        lines.append(f"| {prov} | {mode} | {len(rows)} | {_rate(sum(sc.mentions_spu for sc in scores), len(rows))} | "
                     f"{_rate(sum(sc.cites_official for sc in scores), len(rows))} | "
                     f"{_rate(sum(sc.baht_correct for sc in scores), checked)} | "
                     f"{_rate(sum(bool(sc.competitors) for sc in scores), len(rows))} |")
    if by_q:
        lines += ["", "### Per question", "", "| question | answers | mentions SPU | cites official | wrong figures |",
                  "|---|---|---|---|---|"]
        qtext = {q: t for q, _l, t, _k in QUESTIONS}
        for qid in sorted(by_q):
            items = by_q[qid]
            lines.append(f"| {qid} {qtext.get(qid, '')} | {len(items)} | {sum(sc.mentions_spu for _o, sc in items)} | "
                         f"{sum(sc.cites_official for _o, sc in items)} | "
                         f"{sum(sc.baht_checked - sc.baht_correct for _o, sc in items)} |")
        comp: dict[str, int] = {}
        for items in by_q.values():
            for _o, sc in items:
                for c in sc.competitors:
                    comp[c] = comp.get(c, 0) + 1
        if comp:
            lines += ["", "### Other universities named in the same answers", ""]
            lines += [f"- {c}: {n}" for c, n in sorted(comp.items(), key=lambda x: -x[1])]

    lines += ["", "## Content gaps", ""]
    observed_gaps = [qid for qid, items in sorted(by_q.items())
                     if not any(sc.cites_official for _o, sc in items)
                     or any(sc.facts_ok is False for _o, sc in items)]
    if observed_gaps:
        lines += ["Questions where no AI answer cited an official page, or a money figure was wrong:", ""]
        lines += [f"- {q}" for q in observed_gaps] + [""]
    if gaps is not None:
        lines += ["Site self-check (the site's own search for each question):", ""]
        weak = [g for g in gaps if g["gap"]]
        lines += [f"- {g['id']} {g['question']}: best match {g['best_url'] or 'none'} (score {g['score']:.2f})"
                  for g in weak] or ["- every question has a matching page"]
    if not observed_gaps and gaps is None:
        lines.append("no data")
    return "\n".join(lines) + "\n"
