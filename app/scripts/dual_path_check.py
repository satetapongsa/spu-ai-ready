"""Production check of both ways an AI reaches the data, and of the fallback between them.

Run:  python scripts/dual_path_check.py [site] [mcp url] [programs to check, default 5]
For a few programs listed in the live /ai-index.json:
  1. web path  - fetch the public page with plain HTTP (no JavaScript) and read the facts from its HTML
  2. MCP path  - call get_program_detail on the public MCP server
  3. compare   - name, years and tuition must be the same on both paths
  4. fallback  - with an MCP address that does not answer, the retriever must still answer from the website
Reads only public data; changes nothing. Exit code 1 when a check fails.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SITE = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("CHECK_SITE", "https://spu-ai-ready.spu-th.workers.dev"))
os.environ["SITE_URL"] = SITE.rstrip("/")  # before spu.config is imported: only this site may be fetched
MCP = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CHECK_MCP", "https://spu-mcp.onrender.com/mcp")
COUNT = int(sys.argv[3]) if len(sys.argv) > 3 else 5
PAUSE_S = 1.5

import httpx  # noqa: E402

from spu import retrieval  # noqa: E402

fails: list[str] = []


def ok(cond: bool, label: str) -> None:
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


def main() -> None:
    index = httpx.get(f"{os.environ['SITE_URL']}/ai-index.json", timeout=60).json()
    slugs = [e["id"] for e in index["entities"] if e["type"] == "program"][:COUNT]
    ok(bool(slugs), f"ai-index.json lists programs ({len(slugs)} checked)")
    web = retrieval.Retriever(mcp=None)
    via_mcp = retrieval.Retriever(mcp=lambda tool, args: retrieval.call_mcp_tool(tool, args, MCP, timeout=60),
                                  retries=1)
    for n, slug in enumerate(slugs):
        if n:
            time.sleep(PAUSE_S)  # stay under the public MCP limit (RATE_PUBLIC_PER_MIN, 60 a minute)
        w = web.program(slug)
        # tuition may be unpublished (the page then says so); name and length of study must always be there
        ok(w.via == "web" and bool(w.facts.get("name_th")) and bool(w.facts.get("years")), f"{slug}: readable without JS")
        ok(w.facts.get("academic_year") == "2570" or bool(w.facts.get("academic_year")), f"{slug}: page states the academic year")
        ok(any("spu.ac.th" in u for u in w.sources), f"{slug}: page links the official source")
        m = via_mcp.program(slug)
        ok(m.via == "mcp", f"{slug}: answered by MCP" + (f" ({'; '.join(m.warnings)})" if m.warnings else ""))
        diffs = retrieval.same_facts(m.facts, w.facts)
        ok(not diffs, f"{slug}: MCP and website agree" + (f" ({'; '.join(diffs)})" if diffs else ""))
    dead = retrieval.Retriever(mcp=lambda tool, args: retrieval.call_mcp_tool(tool, args, "http://127.0.0.1:9/mcp",
                                                                              timeout=5), retries=1)
    if slugs:
        r = dead.program(slugs[0])
        ok(r.via == "web" and bool(r.warnings), "MCP down: answered from the website instead")
    print(f"\n{len(fails)} failed" if fails else "\nALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
