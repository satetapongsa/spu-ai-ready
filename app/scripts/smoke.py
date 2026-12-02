"""End-to-end check against a running stack: web pages, AEO files, MCP tools and the application flow.

Run inside the compose network:  docker compose run --rm --no-deps mcp python scripts/smoke.py
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import secrets

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

WEB = os.getenv("SMOKE_WEB", "http://web:8300")
MCP = os.getenv("SMOKE_MCP", "http://mcp:8301/mcp")


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def csrf_of(html: str) -> str:
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


async def call(token: str | None, tool: str, args: dict) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with streamablehttp_client(MCP, headers=headers) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool(tool, args)
            return json.loads(res.content[0].text)


async def main():
    c = httpx.Client(base_url=WEB, follow_redirects=False, timeout=20)
    for path in ["/", "/programs", "/programs/computer-engineering", "/admissions", "/recommend", "/connect",
                 "/pages/scholarships"]:
        ok(c.get(path).status_code == 200, f"GET {path}")
    ok("Disallow: /admin/" in c.get("/robots.txt").text, "robots.txt")
    ok("/programs/computer-engineering" in c.get("/sitemap.xml").text, "sitemap.xml")
    llms = c.get("/llms.txt").text
    ok(llms.startswith("# ") and "วิศวกรรมคอมพิวเตอร์" in llms and "ไม่เผยแพร่" not in llms, "llms.txt (no internal doc)")
    ok('"EducationalOccupationalProgram"' in c.get("/programs/computer-engineering").text, "JSON-LD on program page")
    ok("default-src 'self'" in c.get("/").headers.get("content-security-policy", ""), "CSP header")
    ok(c.get("/admin").status_code in (303, 404), "admin needs sign-in")

    # applicant account, consent and token through the web
    email = f"smoke-{secrets.token_hex(4)}@example.com"
    r = c.post("/register", data={"email": email, "full_name": "ทดสอบ ระบบ", "password": "smoke-password-123",
                                  "csrf": csrf_of(c.get("/register").text)})
    ok(r.status_code == 303, "register")
    ok(c.post("/register", data={"email": "x@example.com", "full_name": "x", "password": "p" * 12, "csrf": "bad"}).status_code == 403,
       "CSRF rejected")
    c.post("/me/consent", data={"accept": "yes", "csrf": csrf_of(c.get("/me").text)})
    c.post("/me/tokens", data={"name": "smoke", "csrf": csrf_of(c.get("/me").text)})
    token = re.search(r'class="token">(spu_[^<]+)<', c.get("/me").text).group(1)
    ok(token.startswith("spu_"), "token shown once")
    ok("spu_" not in c.get("/me").text.split('class="token"')[-1][:20], "token not shown again")

    # MCP tools
    res = await call(None, "search_spu_info", {"query": "ทุนเรียนดี"})
    ok(res["results"] and "scholarships" in res["results"][0]["url"], "search_spu_info finds scholarships")
    internal = await call(None, "search_spu_info", {"query": "แผนจำนวนรับภายใน"})
    ok(all("internal" not in x["url"] for x in internal["results"]), "internal doc never returned")
    ok(len((await call(None, "list_programs", {}))["faculties"]) >= 5, "list_programs")
    ok((await call(None, "get_program_detail", {"program": "data-science-ai"}))["program"]["years"] == 4, "get_program_detail")
    rounds = (await call(None, "get_admission_rounds", {}))["rounds"]
    open_round = next(r for r in rounds if r["state"] == "open")
    recs = (await call(None, "recommend_programs", {"interests": ["เกม"], "skills": ["เขียนโปรแกรม"]}))["recommendations"]
    ok(3 <= len(recs) <= 5 and recs[0]["reasons"], "recommend_programs")
    denied = await call(None, "start_application", {"program_id": recs[0]["program_id"], "round_id": open_round["id"]})
    ok("error" in denied, "start_application without token is refused")
    draft = await call(token, "start_application", {"program_id": recs[0]["program_id"], "round_id": open_round["id"],
                                                     "school": "โรงเรียนทดสอบ", "gpa": "3.4"})
    ok(draft.get("status") == "draft" and "/applications/confirm/" in draft["confirm_url"], "start_application draft")
    status = await call(token, "get_application_status", {})
    ok(status["applications"][0]["status"] == "draft", "status is draft until the user confirms")

    # user confirms on the website
    path = "/applications/confirm/" + draft["confirm_url"].rsplit("/", 1)[1]
    page = c.get(path)
    ok(page.status_code == 200 and "โรงเรียนทดสอบ" in page.text, "confirm page shows the draft")
    c.post(path, data={"agree": "yes", "csrf": csrf_of(page.text)})
    status = await call(token, "get_application_status", {})
    ok(status["applications"][0]["status"] == "submitted", "submitted after user confirms")
    ok(c.get(path).status_code == 400, "confirm link works only once")
    print("ALL PASS")


if __name__ == "__main__":
    asyncio.run(main())
