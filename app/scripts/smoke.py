"""End-to-end check against a running stack: web, AEO files, both MCP endpoints, OAuth 2.1, the hand-off to the
admissions system (outbox -> mock -> status sync), staff pages and account deletion.

Run inside the compose network:  docker compose run --rm --no-deps mcp python scripts/smoke.py
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import time
from urllib.parse import parse_qs, urlsplit

# a complete application form (synthetic person, no ID number: it is never sent through a chat)
FULL = {"birth_date": "2008-02-26", "prefix": "นาย", "nationality": "ไทย", "first_name_th": "ทดสอบ",
        "last_name_th": "ระบบ", "first_name_en": "Smoke", "last_name_en": "Test", "phone": "0812345678",
        "parent_phone": "0898765432", "house_no": "1", "province": "กรุงเทพมหานคร", "district": "จตุจักร",
        "subdistrict": "เสนานิคม", "postal_code": "10900", "education": "มัธยมศึกษาปีที่ 6",
        "school_province": "กรุงเทพมหานคร", "school": "โรงเรียนทดสอบ", "year_start": "2566", "year_end": "2568",
        "gpa": "3.40", "transfer": "ไม่ต้องการเทียบโอน", "student_loan": "ไม่ต้องการกู้ยืม",
        "scholarship": "ไม่ประสงค์รับทุน", "insurance_ack": True}

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

WEB = os.getenv("SMOKE_WEB", "http://web:8300")
MCP_PUBLIC = os.getenv("SMOKE_MCP", "http://mcp:8301/mcp")
MCP_APPLICANT = os.getenv("SMOKE_MCP_APPLICANT", "http://mcp-applicant:8302/mcp")
MCP_STAFF = os.getenv("SMOKE_MCP_STAFF", "http://mcp-staff:8303/mcp")
STAFF_RESOURCE = os.getenv("MCP_STAFF_URL", "http://localhost:8303/mcp")  # the URL the web app knows it by
MOCK = os.getenv("SMOKE_MOCK", "http://mock-admissions:8310")
MAILPIT = os.getenv("SMOKE_MAILPIT", "http://mailpit:8025")  # local mail catcher (docker compose)
MOCK_KEY = os.getenv("MOCK_ADMISSIONS_KEY", "")
REDIRECT = "http://localhost:9999/callback"
POLL_S = 7  # status polling stays under the per-tool limit (RATE_PRIVATE_PER_MIN, 10 a minute)


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def csrf_of(html: str) -> str:
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


async def call(url: str, token: str | None, tool: str, args: dict) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with streamablehttp_client(url, headers=headers) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool(tool, args)
            text = res.content[0].text
            try:
                return json.loads(text)
            except json.JSONDecodeError:  # arguments the tool schema refuses come back as plain text
                return {"error": text, "isError": res.isError}


async def blocks(url: str) -> tuple[set[str], set[str], set[str], str, dict]:
    """Resources, resource templates and prompts of an endpoint, one prompt's text and one resource's data."""
    async with streamablehttp_client(url) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = {str(x.uri) for x in (await s.list_resources()).resources}
            tpl = {x.uriTemplate for x in (await s.list_resource_templates()).resourceTemplates}
            prm = {x.name for x in (await s.list_prompts()).prompts}
            text = (await s.get_prompt("find_my_major")).messages[0].content.text
            fac = json.loads((await s.read_resource("spu://faculties")).contents[0].text)
            return res, tpl, prm, text, fac


async def tool_names(url: str, token: str | None = None) -> set[str]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with streamablehttp_client(url, headers=headers) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            return {t.name for t in (await s.list_tools()).tools}


def mcp_status(token: str | None, url: str = MCP_APPLICANT) -> int:
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1"}}}
    return httpx.post(url, json=body, headers=headers, timeout=10).status_code


def mail_link(to: str, path: str, tries: int = 20) -> str | None:
    """The newest link to <path> mailed to <to>, read from Mailpit."""
    for _ in range(tries):
        found = httpx.get(f"{MAILPIT}/api/v1/search", params={"query": f'to:"{to}"'}, timeout=10).json()
        for m in found.get("messages", []):
            text = httpx.get(f"{MAILPIT}/api/v1/message/{m['ID']}", timeout=10).json().get("Text", "")
            hit = re.search(rf"https?://\S+/{path}#t=[\w-]+", text)
            if hit:
                return hit.group(0)
        time.sleep(0.5)
    return None


def api(cl: httpx.Client, path: str, body: dict) -> httpx.Response:
    """POST to the JSON API with the CSRF token of this client's session."""
    return cl.post(path, json=body, headers={"X-CSRF-Token": cl.get("/api/v1/session").json()["csrf"]})


def sign_in(c: httpx.Client, email: str, password: str) -> httpx.Response:
    return c.post("/login", data={"email": email, "password": password, "csrf": csrf_of(c.get("/login").text)})


async def main():
    c = httpx.Client(base_url=WEB, follow_redirects=False, timeout=20)
    for path in ["/", "/programs", "/programs/computer-engineering", "/admissions", "/recommend", "/connect",
                 "/pages/scholarships"]:
        ok(c.get(path).status_code == 200, f"GET {path}")
    ok(c.get("/readyz").json()["status"] == "ok", "readyz: database migrated, rate limit store up")
    ok("Disallow: /admin/" in c.get("/robots.txt").text, "robots.txt")
    ok("/programs/computer-engineering" in c.get("/sitemap.xml").text, "sitemap.xml")
    llms = c.get("/llms.txt").text
    ok(llms.startswith("# ") and "วิศวกรรมคอมพิวเตอร์" in llms and "ไม่เผยแพร่" not in llms, "llms.txt (no internal doc)")
    ok('"EducationalOccupationalProgram"' in c.get("/programs/computer-engineering").text, "JSON-LD on program page")
    ok("default-src 'self'" in c.get("/").headers.get("content-security-policy", ""), "CSP header")
    ok(c.get("/admin").status_code in (303, 404), "admin needs sign-in")

    # applicant account, consent and personal token
    email, password = f"smoke-{secrets.token_hex(4)}@example.com", "smoke-password-123"
    r = c.post("/register", data={"email": email, "full_name": "ทดสอบ ระบบ", "password": password,
                                  "csrf": csrf_of(c.get("/register").text)})
    ok(r.status_code == 303, "register")
    ok(c.post("/register", data={"email": "x@example.com", "full_name": "x", "password": "p" * 12, "csrf": "bad"}).status_code == 403,
       "CSRF rejected")
    c.post("/me/consent", data={"accept": "yes", "csrf": csrf_of(c.get("/me").text)})
    c.post("/me/tokens", data={"name": "smoke", "csrf": csrf_of(c.get("/me").text)})
    token = re.search(r'class="token">(spu_[^<]+)<', c.get("/me").text).group(1)
    ok(token.startswith("spu_"), "personal token shown once")

    # public MCP endpoint: public tools, resources and prompts; no application tools
    names = await tool_names(MCP_PUBLIC)
    ok(len(names) == 10 and "start_application" not in names and "get_quiz_questions" not in names
       and {"spu_start", "apply_for_program", "get_faculty_quiz", "check_faculty_match", "guide_next_step"} <= names, "public MCP has 10 tools")
    menu = await call(MCP_PUBLIC, None, "spu_start", {})
    ok(len(menu["menu"]) == 5 and "get_faculty_quiz" in menu["how_to_show"], "spu_start shows the start menu")
    handoff = await call(MCP_PUBLIC, None, "apply_for_program", {"program": "computer-engineering"})
    ok("/apply?program=" in handoff.get("apply_url", "") and "&round=" in handoff["apply_url"]
       and handoff["in_chat"]["connector_url"], "apply_for_program gives a prefilled apply link and the in-chat option")
    fq = await call(MCP_PUBLIC, None, "get_faculty_quiz", {})
    fpicks = {q["id"]: q["options"][0]["id"] for q in fq["questions"]}
    fm = await call(MCP_PUBLIC, None, "check_faculty_match", {"picks": fpicks, "program": "computer-engineering"})
    ok(len(fq["questions"]) == 11 and "right" not in str(fq) and fm["type"]["name"] and fm["top"]
       and fm["target"]["slug"] == "computer-engineering" and fm["top"][0]["url"].startswith("http"),
       "faculty quiz through MCP gives a type and matching faculties")
    ok("11." in fq["form_text"] and "1B 2A" in fq["form_text"], "faculty quiz has all 11 questions in one message")
    coded = await call(MCP_PUBLIC, None, "check_faculty_match", {"answer_code": "1A 2A 3A 4A 5A 6A 7A 8A 9A 10A 11A"})
    ok([f["slug"] for f in coded["top"]] == [f["slug"] for f in fm["top"]], "one-line answer code gives the same result as picks")
    ok(len(coded["chart"]) == len(coded["top"]) and coded["next_prompts"], "result has a chart and next prompts")
    web_fm = api(c, "/api/v1/match", {"answers": {"picks": fpicks}}).json()
    ok([f["slug"] for f in web_fm["top"]] == [f["slug"] for f in coded["top"]]
       and [f["match"] for f in web_fm["top"]] == [f["match"] for f in coded["top"]], "website and chat give the same result")
    ok("error" in await call(MCP_PUBLIC, None, "check_faculty_match", {"answer_code": "1Z"}), "bad answer code refused")
    res, tpl, prm, text, fac = await blocks(MCP_PUBLIC)
    ok({"spu://overview", "spu://faculties", "spu://admission-rounds", "spu://quiz/questions",
        "ui://spu/faculty-quiz.html"} <= res
       and "spu://programs/{slug}" in tpl, "MCP resources listed")
    ok({"start", "find_my_major", "apply_now", "compare_programs", "admission_help"} <= prm and "check_faculty_match" in text,
       "MCP prompts listed and find_my_major guides the quiz")
    ok(any(f["programs"] for f in fac.get("faculties", [])), "spu://faculties read through the gateway")
    web_q = c.get("/api/v1/match/questions").json()
    ok(web_q["questions"] == fq["questions"], "website and MCP ask the same 11 questions")
    ok(c.get("/api/v1/gateway/rounds").status_code == 401, "gateway refuses calls without the key")
    res = await call(MCP_PUBLIC, None, "search_spu_info", {"query": "ทุนเรียนดี"})
    ok(res["results"] and "scholarships" in res["results"][0]["url"], "search_spu_info finds scholarships")
    internal = await call(MCP_PUBLIC, None, "search_spu_info", {"query": "แผนจำนวนรับภายใน"})
    ok(all("internal" not in x["url"] for x in internal["results"]), "internal doc never returned")
    rounds = (await call(MCP_PUBLIC, None, "get_admission_rounds", {}))["rounds"]
    open_round = next(r for r in rounds if r["state"] == "open")
    recs = (await call(MCP_PUBLIC, None, "recommend_programs", {"interests": ["เกม"], "skills": ["เขียนโปรแกรม"]}))["recommendations"]
    ok(3 <= len(recs) <= 5 and recs[0]["reasons"], "recommend_programs")

    # applicant MCP endpoint: authentication required
    ok(mcp_status(None) == 401, "applicant MCP without token -> 401")
    ok(mcp_status("spu_not-a-real-token") == 401, "applicant MCP with a wrong token -> 401")
    names = await tool_names(MCP_APPLICANT, token)
    ok(len(names) == 15 and {"open_application_form", "submit_application_form", "guide_next_step"} <= set(names),
       "applicant MCP with personal token has 15 tools, the chat form included")

    # OAuth 2.1: discovery, dynamic registration, authorization code + PKCE, refresh rotation
    prm = httpx.get(MCP_APPLICANT.rsplit("/mcp", 1)[0] + "/.well-known/oauth-protected-resource/mcp", timeout=10).json()
    ok(prm["authorization_servers"], "protected resource metadata")
    meta = c.get("/.well-known/oauth-authorization-server").json()
    ok(meta["code_challenge_methods_supported"] == ["S256"], "authorization server metadata")
    reg = c.post("/oauth/register", json={"client_name": "Smoke AI", "redirect_uris": [REDIRECT]})
    ok(reg.status_code == 201, "dynamic client registration")
    client_id = reg.json()["client_id"]
    ok(c.post("/oauth/register", json={"redirect_uris": ["http://evil.example/cb"]}).status_code == 400,
       "http redirect URI on a public host refused")
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    q = {"response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT, "state": "xyz",
         "code_challenge": challenge, "code_challenge_method": "S256", "scope": "applications"}
    anon = httpx.Client(base_url=WEB, follow_redirects=False, timeout=20)
    ok(anon.get("/oauth/authorize", params=q).headers["location"].startswith("/login?next="), "authorize asks to sign in")
    page = c.get("/oauth/authorize", params=q)
    ok(page.status_code == 200 and "Smoke AI" in page.text, "consent page")
    ok("localhost:9999" in page.headers["content-security-policy"], "CSP allows redirect to the client only")
    form = {"decision": "allow", "csrf": csrf_of(page.text), **{k: q[k] for k in ("client_id", "redirect_uri", "state", "code_challenge", "scope")}}
    loc = urlsplit(c.post("/oauth/authorize", data=form).headers["location"])
    code = parse_qs(loc.query)["code"][0]
    ok(parse_qs(loc.query)["state"] == ["xyz"], "code returned with state")
    bad = c.post("/oauth/token", data={"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                       "redirect_uri": REDIRECT, "code_verifier": secrets.token_urlsafe(48)})
    ok(bad.status_code == 400, "wrong PKCE verifier refused")
    # the code was spent by the failed attempt: a fresh one is needed
    page = c.get("/oauth/authorize", params=q)
    form["csrf"] = csrf_of(page.text)
    code = parse_qs(urlsplit(c.post("/oauth/authorize", data=form).headers["location"]).query)["code"][0]
    tok = c.post("/oauth/token", data={"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                       "redirect_uri": REDIRECT, "code_verifier": verifier}).json()
    ok(tok.get("access_token", "").startswith("spu_") and tok.get("refresh_token"), "token exchange")
    ok(mcp_status(tok["access_token"]) == 200, "OAuth access token works on applicant MCP")
    new = c.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": tok["refresh_token"],
                                       "client_id": client_id}).json()
    ok(new.get("access_token") and new["refresh_token"] != tok["refresh_token"], "refresh rotates")
    reuse = c.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": tok["refresh_token"],
                                         "client_id": client_id})
    ok(reuse.status_code == 400 and mcp_status(new["access_token"]) == 401, "refresh reuse revokes the grant")
    ok(c.post("/oauth/token", data={"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                    "redirect_uri": REDIRECT, "code_verifier": verifier}).status_code == 400, "code works once")
    tok = c.post("/oauth/token", data={"grant_type": "authorization_code", "client_id": client_id,
                                       "redirect_uri": REDIRECT, "code_verifier": verifier,
                                       "code": parse_qs(urlsplit(c.post("/oauth/authorize", data={**form, "csrf": csrf_of(c.get("/oauth/authorize", params=q).text)}).headers["location"]).query)["code"][0]}).json()
    oauth_token = tok["access_token"]

    # application through the applicant endpoint with the OAuth token
    draft = await call(MCP_APPLICANT, oauth_token, "start_application",
                       {"program_id": recs[0]["program_id"], "round_id": open_round["id"],
                        "form": {k: v for k, v in FULL.items() if k != "gpa"}})
    ok(draft.get("missing") == ["เกรดเฉลี่ยสะสม"], "start_application saves a partial form and says what is missing")
    ok(draft.get("status") == "draft" and "/applications/confirm/" in draft["confirm_url"], "start_application (OAuth)")
    pdf = base64.b64encode(b"%PDF-1.4 smoke transcript").decode()
    up = await call(MCP_APPLICANT, oauth_token, "upload_document", {"application_id": draft["application_id"],
                    "kind": "transcript", "filename": "transcript.pdf", "content_base64": pdf})
    ok(up.get("documents") and up["documents"][0]["uploaded"], "upload_document attaches proof 1 through the gateway")
    fake = await call(MCP_APPLICANT, oauth_token, "upload_document", {"application_id": draft["application_id"],
                      "kind": "photo", "filename": "x.jpg", "content_base64": base64.b64encode(b"<html>").decode()})
    ok("error" in fake, "a file that is not PDF/JPG/PNG is refused")
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n smoke photo").decode()
    img = await call(MCP_APPLICANT, oauth_token, "upload_document", {"application_id": draft["application_id"],
                     "kind": "photo", "filename": "face.png", "content_base64": png})
    ok("error" in img and "PDF" in img["error"], "the required photo must be a PDF, an image is refused")
    port = await call(MCP_APPLICANT, oauth_token, "upload_document", {"application_id": draft["application_id"],
                      "kind": "portfolio", "filename": "work.png", "content_base64": png})
    ok(not port.get("error"), "optional documents may still be images")

    async def attach_required(app_id: int):
        for kind in ("transcript", "photo"):
            r = await call(MCP_APPLICANT, oauth_token, "upload_document", {"application_id": app_id, "kind": kind,
                           "filename": f"{kind}.pdf", "content_base64": base64.b64encode(b"%PDF-1.4 " + kind.encode()).decode()})
            ok(not r.get("error"), f"{kind} attached as PDF")

    await attach_required(draft["application_id"])
    status = await call(MCP_APPLICANT, oauth_token, "get_application_status", {})
    ok(status["applications"][0]["status"] == "draft", "status is draft until the user confirms")

    # apply from the chat: a second draft submitted with the user's typed confirmation
    other = next(r for r in recs if r["program_id"] != recs[0]["program_id"])
    d2 = await call(MCP_APPLICANT, oauth_token, "start_application",
                    {"program_id": other["program_id"], "round_id": open_round["id"], "form": FULL})
    no = await call(MCP_APPLICANT, oauth_token, "submit_application",
                    {"application_id": d2["application_id"], "user_confirmed": False})
    ok("error" in no, "submit_application refuses without the user's confirmation")
    nodocs = await call(MCP_APPLICANT, oauth_token, "submit_application",
                        {"application_id": d2["application_id"], "user_confirmed": True})
    ok("error" in nodocs and "ปพ.1" in nodocs["error"], "an application without ปพ.1 and photo (PDF) cannot be sent")
    await attach_required(d2["application_id"])
    yes = await call(MCP_APPLICANT, oauth_token, "submit_application",
                     {"application_id": d2["application_id"], "user_confirmed": True})
    ok(yes.get("status") == "submitted", "submit_application sends the draft from the chat")
    twice = await call(MCP_APPLICANT, oauth_token, "submit_application",
                       {"application_id": d2["application_id"], "user_confirmed": True})
    ok("error" in twice, "a sent application cannot be sent twice")

    # the form inside the chat: open it, then the user's click sends the whole application
    third = next(r for r in recs if r["program_id"] not in (recs[0]["program_id"], other["program_id"]))
    form = await call(MCP_APPLICANT, oauth_token, "open_application_form", {"program": str(third["program_id"])})
    keys = {f["key"]: f["type"] for sec in form["sections"] for f in sec["fields"]}
    ok(form["selected_program_id"] == third["program_id"] and keys["national_id"] == "note"
       and form["prefill"].get("school") == "โรงเรียนทดสอบ", "open_application_form: program chosen, prefilled, no ID field")
    gap = await call(MCP_APPLICANT, oauth_token, "submit_application_form",
                     {"program_id": third["program_id"], "round_id": open_round["id"], "consent": True, "confirm": True,
                      "form": {k: v for k, v in FULL.items() if k != "phone"}})
    ok("error" in gap and "เบอร์มือถือ" in gap["error"], "submit_application_form refuses a form with a gap")
    sent = await call(MCP_APPLICANT, oauth_token, "submit_application_form",
                      {"program_id": third["program_id"], "round_id": open_round["id"], "form": FULL, "consent": True,
                       "confirm": True})
    ok(sent.get("status") == "draft" and len(sent.get("missing_documents") or []) == 2,
       "submit_application_form keeps the form as a draft until ปพ.1 and photo are attached")
    await attach_required(sent["application_id"])
    sent = await call(MCP_APPLICANT, oauth_token, "submit_application_form",
                      {"program_id": third["program_id"], "round_id": open_round["id"], "form": FULL, "consent": True,
                       "confirm": True})
    ok(sent.get("status") == "submitted", "submit_application_form sends the application from the chat form")

    path = "/applications/confirm/" + draft["confirm_url"].rsplit("/", 1)[1]
    page = c.get(path)
    c.post(path, data={"agree": "yes", "csrf": csrf_of(page.text)})
    ok(c.get(path).status_code == 200, "a draft with a gap is not sent from the confirm page")
    done = await call(MCP_APPLICANT, oauth_token, "start_application",
                      {"program_id": recs[0]["program_id"], "round_id": open_round["id"], "form": {"gpa": "3.40"}})
    ok(done.get("application_id") == draft["application_id"] and done.get("missing") == [],
       "start_application on the same draft adds the missing answer")
    path = "/applications/confirm/" + done["confirm_url"].rsplit("/", 1)[1]
    page = c.get(path)
    ok(page.status_code == 200 and "โรงเรียนทดสอบ" in page.text, "confirm page shows the draft")
    c.post(path, data={"agree": "yes", "csrf": csrf_of(page.text)})
    ok(c.get(path).status_code == 400, "confirm link works only once")

    # worker delivers the outbox to the admissions system and stores its reference
    async def app_status():
        apps = (await call(MCP_APPLICANT, token, "get_application_status", {}))["applications"]
        return next(x for x in apps if x["application_id"] == draft["application_id"])

    end, a = time.time() + 60, None
    while time.time() < end:
        a = await app_status()
        if a["status"] == "received":
            break
        await asyncio.sleep(POLL_S)
    ok(a["status"] == "received" and (a["reference"] or "").startswith("ADM-"), "delivered to admissions system")

    # an officer changes the status in the admissions system; the worker syncs it back
    m = httpx.post(f"{MOCK}/applications/{a['reference']}/status", json={"status": "accepted", "note": "ยินดีด้วย"},
                   headers={"Authorization": f"Bearer {MOCK_KEY}"}, timeout=10)
    ok(m.status_code == 200, "status changed in admissions system")
    end = time.time() + 90
    while time.time() < end:
        a = await app_status()
        if a["status"] == "accepted":
            break
        await asyncio.sleep(POLL_S)
    ok(a["status"] == "accepted" and a["note"] == "ยินดีด้วย", "status synced back to the platform")

    # quick apply from a quiz result: one form makes the account, records consent and saves the draft
    qa = httpx.Client(base_url=WEB, follow_redirects=False, timeout=20)
    hdr = {"X-CSRF-Token": qa.get("/api/v1/session").json()["csrf"]}
    home = qa.get("/api/v1/home").json()
    prog = next(p["id"] for f in home["faculties"] for p in f["programs"] if p["is_open"])
    rnd = next(r["id"] for r in home["rounds"] if r["state"] == "open")
    form = {"program_id": prog, "round_id": rnd, "phone": "0812345678", "consent": True}
    ok(qa.post("/api/v1/apply", json=form, headers=hdr).status_code == 400, "quick apply needs an account when signed out")
    ok(qa.post("/api/v1/apply", json={**form, "consent": False, "account": {"full_name": "นักเรียน ด่วน",
       "email": f"quick-{secrets.token_hex(4)}@example.com", "password": password}}, headers=hdr).status_code == 400,
       "quick apply needs PDPA consent")
    quick = qa.post("/api/v1/apply", json={**form, "account": {"full_name": "นักเรียน ด่วน",
                    "email": f"quick-{secrets.token_hex(4)}@example.com", "password": password}}, headers=hdr)
    qj = quick.json()
    ok(quick.status_code == 200 and qj["confirm_token"] and len(qj["documents"]) == 4, "quick apply makes account + draft")
    mine_q = qa.get("/api/v1/me").json()
    ok(mine_q["consent"] and mine_q["applications"][0]["status"] == "draft", "quick applicant is signed in with a draft")

    # admin makes a staff account; staff sees applications (read-only while connected to the real system)
    admin = httpx.Client(base_url=WEB, follow_redirects=False, timeout=20)
    ok(sign_in(admin, os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"]).headers["location"] == "/admin", "admin sign-in")
    staff_email = f"staff-{secrets.token_hex(4)}@example.com"
    sc = httpx.Client(base_url=WEB, follow_redirects=False, timeout=20)
    sc.post("/register", data={"email": staff_email, "full_name": "เจ้าหน้าที่ ทดสอบ", "password": password,
                               "csrf": csrf_of(sc.get("/register").text)})
    ok(sc.get("/staff/applications").status_code == 404, "applicant cannot open staff pages")
    users = admin.get("/admin/users", params={"q": staff_email}).text
    uid = re.search(r'/admin/users/(\d+)/role', users).group(1)
    admin.post(f"/admin/users/{uid}/role", data={"role": "staff", "csrf": csrf_of(users)})
    lst = sc.get("/staff/applications")
    ok(lst.status_code == 200 and "ADM-" in lst.text, "staff sees applications with references")
    ok(admin.get("/admin/integration").status_code == 200, "integration page")

    # staff MCP: OAuth for the staff resource gives the "staff" scope; only staff/admin may authorize it
    qs = {**q, "resource": STAFF_RESOURCE}
    ok(c.get("/oauth/authorize", params=qs).status_code == 403, "applicant cannot authorize the staff endpoint")
    page = sc.get("/oauth/authorize", params=qs)
    ok(page.status_code == 200 and "เจ้าหน้าที่รับสมัคร" in page.text, "staff consent page")
    sform = {"decision": "allow", "csrf": csrf_of(page.text),
             **{k: qs[k] for k in ("client_id", "redirect_uri", "state", "code_challenge", "scope", "resource")}}
    scode = parse_qs(urlsplit(sc.post("/oauth/authorize", data=sform).headers["location"]).query)["code"][0]
    stok = sc.post("/oauth/token", data={"grant_type": "authorization_code", "code": scode, "client_id": client_id,
                                         "redirect_uri": REDIRECT, "code_verifier": verifier}).json()
    staff_token = stok["access_token"]
    ok(stok.get("scope") == "staff", "staff token has only the staff scope")
    ok(mcp_status(None, MCP_STAFF) == 401, "staff MCP without token -> 401")
    ok(mcp_status(oauth_token, MCP_STAFF) in (401, 403), "applicant token refused on staff MCP")
    ok(mcp_status(token, MCP_STAFF) in (401, 403), "personal token refused on staff MCP")
    ok(mcp_status(staff_token) in (401, 403), "staff token refused on applicant MCP")
    names = await tool_names(MCP_STAFF, staff_token)
    ok(len(names) == 14 and "prepare_status_change" in names and "admissions_dashboard" in names
       and "start_application" not in names, "staff MCP has 14 tools")
    dash = await call(MCP_STAFF, staff_token, "admissions_dashboard", {"days": 30})
    ok(dash.get("kpi", {}).get("applications", 0) >= 1 and "by_faculty" in dash, "admissions dashboard through MCP")
    summ = await call(MCP_STAFF, staff_token, "application_summary", {})
    ok(summ.get("total", 0) >= 1, "application summary")
    rows = (await call(MCP_STAFF, staff_token, "list_applications", {}))["applications"]
    mine = next(r for r in rows if r["application_id"] == a["application_id"])
    ok(mine["applicant"] == "ท*** ร***" and "email" not in mine, "list masks the applicant")
    one = await call(MCP_STAFF, staff_token, "get_application", {"application_id": a["application_id"]})
    ok(one["applicant_email"].startswith("sm***@") and "phone" not in one, "detail masks email, no phone")
    prep = await call(MCP_STAFF, staff_token, "prepare_status_change",
                      {"application_id": a["application_id"], "status": "under_review"})
    ok("error" in prep, "no status change while the real admissions system owns statuses")
    ok("error" in await call(MCP_STAFF, staff_token, "get_application", {"application_id": 10**9}), "unknown id")
    admin.post(f"/admin/users/{uid}/role", data={"role": "applicant", "csrf": csrf_of(admin.get("/admin/users").text)})
    ok("error" in await call(MCP_STAFF, staff_token, "application_summary", {}), "role removed -> staff tools stop")

    # executive: dashboard numbers only, no staff tools, no applicant lists
    ok(c.get("/api/v1/exec/overview").status_code == 403, "applicant cannot open the executive dashboard")
    exec_email = f"exec-{secrets.token_hex(4)}@example.com"
    ec = httpx.Client(base_url=WEB, follow_redirects=False, timeout=20)
    ec.post("/register", data={"email": exec_email, "full_name": "ผู้บริหาร ทดสอบ", "password": password,
                               "csrf": csrf_of(ec.get("/register").text)})
    users = admin.get("/admin/users", params={"q": exec_email}).text
    eid = re.search(r'/admin/users/(\d+)/role', users).group(1)
    admin.post(f"/admin/users/{eid}/role", data={"role": "executive", "csrf": csrf_of(users)})
    ov = ec.get("/api/v1/exec/overview", params={"days": 90})
    body = ov.json() if ov.status_code == 200 else {}
    ok(body.get("kpi", {}).get("applications", 0) >= 1 and len(body.get("weekly", [])) == 12, "executive dashboard")
    ok("email" not in json.dumps(body) and "@" not in json.dumps(body), "dashboard has no personal data")
    ok(ec.get("/api/v1/exec/overview", params={"days": 5}).status_code == 400, "dashboard period is checked")
    ok(ec.get("/staff/applications").status_code == 404, "executive cannot open staff pages")

    # email verification and password reset (JSON API; Mailpit catches the mail)
    mc = httpx.Client(base_url=WEB, timeout=20)
    em, pw1, pw2 = f"mail-{secrets.token_hex(4)}@example.com", "Smoke-pass-1234", "Smoke-pass-5678"
    r = api(mc, "/api/v1/auth/register", {"email": em, "full_name": "ทดสอบ อีเมล", "password": pw1})
    ok(r.status_code == 200 and r.json()["user"]["email_verified"] is False, "new account starts unverified")
    link = mail_link(em, "verify-email")
    ok(bool(link), "verification email arrives")
    vtok = link.split("#t=")[1]
    r = api(mc, "/api/v1/auth/verify", {"token": vtok})
    ok(r.status_code == 200 and r.json()["user"]["email_verified"] is True, "email confirmed by the link")
    ok(api(mc, "/api/v1/auth/verify", {"token": vtok}).status_code == 400, "verification link works once")
    anon = httpx.Client(base_url=WEB, timeout=20)
    ok(api(anon, "/api/v1/auth/forgot", {"email": f"nobody-{secrets.token_hex(4)}@example.com"}).json() == {"ok": True},
       "forgot password: same answer for an unknown address")
    ok(api(anon, "/api/v1/auth/forgot", {"email": em}).json() == {"ok": True}, "forgot password request")
    link = mail_link(em, "reset-password")
    ok(bool(link), "reset email arrives")
    rtok = link.split("#t=")[1]
    ok(api(anon, "/api/v1/auth/reset", {"token": rtok, "password": "short"}).status_code == 400, "weak new password refused")
    ok(api(anon, "/api/v1/auth/reset", {"token": rtok, "password": pw2}).status_code == 200, "password reset")
    ok(mc.get("/api/v1/me").status_code == 401, "sessions from before the reset are signed out")
    ok(api(anon, "/api/v1/auth/reset", {"token": rtok, "password": pw2}).status_code == 400, "reset link works once")
    ok(api(anon, "/api/v1/auth/login", {"email": em, "password": pw1}).status_code == 401, "old password no longer works")
    nc = httpx.Client(base_url=WEB, timeout=20)
    ok(api(nc, "/api/v1/auth/login", {"email": em, "password": pw2}).status_code == 200
       and nc.get("/api/v1/me").status_code == 200, "sign in with the new password")

    # PDPA: delete account -> tokens stop working, sign-in fails
    r = c.post("/me/delete", data={"password": password, "csrf": csrf_of(c.get("/me").text)})
    ok(r.status_code == 303 and r.headers["location"] == "/", "account deleted")
    ok(mcp_status(token) == 401 and mcp_status(oauth_token) == 401, "tokens revoked after deletion")
    ok(sign_in(httpx.Client(base_url=WEB, timeout=20), email, password).status_code == 401, "deleted account cannot sign in")
    print("ALL PASS")


if __name__ == "__main__":
    asyncio.run(main())
