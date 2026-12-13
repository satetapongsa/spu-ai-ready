"""Usage and admissions numbers. Counts only: never names, contacts, questions typed into the chat or quiz answers."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .models import AdmissionRound, Application, Faculty, Program, ToolCall, User, utcnow

DAYS = 30
QUIZ_TALLY = "quiz_match"  # one row per finished web quiz: "<best program slug>|<type id>"
WEB_TOOLS = ("chat", QUIZ_TALLY)  # rows written by this website itself, not by an AI platform

# substring of the MCP clientInfo name -> platform shown on the page
PLATFORMS = (("claude", "Claude"), ("chatgpt", "ChatGPT"), ("openai", "ChatGPT"), ("cursor", "Cursor"),
             ("gemini", "Gemini"), ("copilot", "Copilot"), ("vscode", "VS Code"), ("visual studio code", "VS Code"),
             ("inspector", "MCP Inspector"), ("windsurf", "Windsurf"))


def platform_name(client: str) -> str:
    low = (client or "").lower()
    return next((name for key, name in PLATFORMS if key in low), "อื่นๆ")


def mcp_usage(s: Session, days: int = DAYS) -> dict:
    since = utcnow() - timedelta(days=days)
    base = (ToolCall.created_at >= since, ToolCall.tool.not_in(WEB_TOOLS))
    by_tool = s.execute(select(ToolCall.tool, func.count()).where(*base)
                        .group_by(ToolCall.tool).order_by(func.count().desc())).all()
    platforms: dict[str, int] = {}
    for client, n in s.execute(select(ToolCall.client, func.count()).where(*base).group_by(ToolCall.client)).all():
        name = platform_name(client)
        platforms[name] = platforms.get(name, 0) + n
    day = func.date_trunc("day", ToolCall.created_at)
    by_day = s.execute(select(day, func.count()).where(*base).group_by(day).order_by(day)).all()
    ok = s.scalar(select(func.count()).where(*base, ToolCall.status == "ok")) or 0
    total = sum(n for _, n in by_tool)
    return {
        "days": days,
        "total": total,
        "ok": ok,
        "all_time": s.scalar(select(func.count()).where(ToolCall.tool.not_in(WEB_TOOLS))) or 0,
        "by_tool": [{"tool": t, "count": n} for t, n in by_tool],
        "by_platform": sorted(({"platform": k, "count": v} for k, v in platforms.items()), key=lambda x: -x["count"]),
        "by_day": [{"date": d.date().isoformat(), "count": n} for d, n in by_day],
    }


# statuses that count as a real application (the applicant confirmed it)
SENT = ("submitted", "received", "acknowledged", "docs_pending", "confirmed", "under_review", "accepted", "rejected",
        "waitlisted")
WEEKS = 12


def admissions_overview(s: Session, days: int = DAYS) -> dict:
    """The executive dashboard: applications, interest from the quiz, chat and AI use. Aggregates only."""
    now = utcnow()
    since = now - timedelta(days=days)
    sent = Application.status.in_(SENT)

    by_status = dict(s.execute(select(Application.status, func.count()).group_by(Application.status)).all())
    total_sent = sum(by_status.get(k, 0) for k in SENT)
    drafts = by_status.get("draft", 0)

    fac = s.execute(
        select(Faculty.name_th, func.count(Application.id),
               func.sum(case((Application.status == "accepted", 1), else_=0)))
        .join(Program, Program.faculty_id == Faculty.id).join(Application, Application.program_id == Program.id)
        .where(sent).group_by(Faculty.name_th).order_by(func.count(Application.id).desc())).all()
    prog = s.execute(
        select(Program.name_th, func.count(Application.id)).join(Application, Application.program_id == Program.id)
        .where(sent).group_by(Program.name_th).order_by(func.count(Application.id).desc()).limit(8)).all()
    rnd = s.execute(
        select(AdmissionRound.name, func.count(Application.id))
        .join(Application, Application.round_id == AdmissionRound.id)
        .where(sent).group_by(AdmissionRound.name).order_by(func.count(Application.id).desc())).all()

    week = func.date_trunc("week", Application.created_at)
    start = now - timedelta(weeks=WEEKS)
    weekly = {d.date().isoformat(): n for d, n in s.execute(
        select(week, func.count()).where(Application.created_at >= start, Application.status != "cancelled")
        .group_by(week)).all()}
    monday = (now - timedelta(days=now.weekday())).date()
    trend = [{"week": (monday - timedelta(weeks=i)).isoformat(),
              "count": weekly.get((monday - timedelta(weeks=i)).isoformat(), 0)} for i in range(WEEKS - 1, -1, -1)]

    # quiz interest: best-fit program of each finished web quiz in the period
    tallies = s.execute(select(ToolCall.query, func.count()).where(
        ToolCall.tool == QUIZ_TALLY, ToolCall.created_at >= since).group_by(ToolCall.query)).all()
    by_slug: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for q, n in tallies:
        slug, _, kind = (q or "").partition("|")
        if slug:
            by_slug[slug] = by_slug.get(slug, 0) + n
        if kind:
            by_type[kind] = by_type.get(kind, 0) + n
    names = dict(s.execute(select(Program.slug, Program.name_th).where(Program.slug.in_(list(by_slug) or [""]))).all())
    interest = sorted(({"program": names.get(k, k), "count": v} for k, v in by_slug.items()), key=lambda x: -x["count"])

    chats = s.scalar(select(func.count()).where(ToolCall.tool == "chat", ToolCall.created_at >= since)) or 0
    ai = mcp_usage(s, days)
    applicants = s.scalar(select(func.count()).select_from(User).where(User.role == "applicant",
                                                                       User.deleted_at.is_(None))) or 0
    verified = s.scalar(select(func.count()).select_from(User).where(
        User.role == "applicant", User.deleted_at.is_(None), User.email_verified_at.is_not(None))) or 0
    new_users = s.scalar(select(func.count()).select_from(User).where(
        User.role == "applicant", User.deleted_at.is_(None), User.created_at >= since)) or 0
    quizzes = sum(by_slug.values())
    started = s.scalar(select(func.count()).where(Application.created_at >= since,
                                                  Application.status != "cancelled")) or 0
    sent_period = s.scalar(select(func.count()).where(Application.created_at >= since, sent)) or 0
    from .match import TYPES  # lazy: the quiz module is heavier than this one
    type_names = {k: v[0] for k, v in TYPES.items()}
    return {
        "days": days,
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "kpi": {
            "applications": total_sent, "drafts": drafts,
            "accepted": by_status.get("accepted", 0),
            "applicants": applicants, "new_applicants": new_users, "verified": verified,
            "quizzes": quizzes, "chats": chats, "ai_calls": ai["total"],
        },
        # all four steps counted in the same period
        "funnel": [{"step": "ทำแบบทดสอบ", "count": quizzes}, {"step": "สร้างบัญชี", "count": new_users},
                   {"step": "เริ่มใบสมัคร", "count": started}, {"step": "ส่งใบสมัคร", "count": sent_period}],
        "by_status": [{"status": k, "count": by_status.get(k, 0)} for k in ("draft",) + SENT + ("cancelled",)
                      if by_status.get(k)],
        "by_faculty": [{"faculty": f, "count": n, "accepted": int(a or 0)} for f, n, a in fac],
        "top_programs": [{"program": p, "count": n} for p, n in prog],
        "by_round": [{"round": r, "count": n} for r, n in rnd],
        "weekly": trend,
        "quiz_interest": interest[:8],
        "quiz_types": sorted(({"type": type_names.get(k, k), "count": v} for k, v in by_type.items()), key=lambda x: -x["count"]),
        "ai_platforms": ai["by_platform"],
    }
