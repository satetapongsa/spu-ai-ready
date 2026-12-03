"""Public usage numbers for MCP tools: how often AI platforms call each tool. Counts only, no queries or subjects."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import ToolCall, utcnow

DAYS = 30
WEB_TOOLS = ("chat",)  # calls made by this website itself, not by an AI platform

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
