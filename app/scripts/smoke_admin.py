"""End-to-end check of the admin console API and withdrawing an application, against a running stack.

Run inside the compose network:  docker compose run --rm --no-deps mcp python scripts/smoke_admin.py
"""
from __future__ import annotations

import os
import secrets

import httpx

from smoke import FULL, WEB, api, ok


def client() -> httpx.Client:
    return httpx.Client(base_url=WEB, timeout=30, follow_redirects=False)


def new_applicant() -> tuple[httpx.Client, str, int]:
    """A fresh applicant with one sent application; returns the client, email and application id."""
    c = client()
    email = f"adm-smoke-{secrets.token_hex(4)}@example.com"
    home = c.get("/api/v1/home").json()
    program = next(p for f in home["faculties"] for p in f["programs"] if p["is_open"])
    rnd = next(r for r in home["rounds"] if r["state"] == "open")
    r = api(c, "/api/v1/apply", {"program_id": program["id"], "round_id": rnd["id"], "form": FULL, "consent": True,
                                 "account": {"email": email, "full_name": "ผู้ทดสอบ แอดมิน", "password": "Smoke-Test-9xq!"}})
    ok(r.status_code == 200, f"applicant draft created ({r.status_code} {r.text[:120]})")
    token, app_id = r.json()["confirm_token"], r.json()["application_id"]
    r = api(c, f"/api/v1/applications/confirm/{token}", {"agree": True})
    ok(r.status_code == 400 and "ปพ.1" in r.text, "sending without ปพ.1 and photo is refused")
    for kind in ("transcript", "photo"):
        r = c.post(f"/api/v1/me/applications/{app_id}/documents", headers={"X-CSRF-Token": c.get("/api/v1/session").json()["csrf"]},
                   data={"kind": kind}, files={"file": (f"{kind}.pdf", b"%PDF-1.4 " + kind.encode(), "application/pdf")})
        ok(r.status_code == 200, f"{kind} attached as PDF ({r.status_code} {r.text[:80]})")
    r = api(c, f"/api/v1/applications/confirm/{token}", {"agree": True})
    ok(r.status_code == 200 and r.json()["application"]["status"] == "submitted", "applicant sent the application")
    return c, email, r.json()["application"]["id"]


def main():
    admin = client()
    r = api(admin, "/api/v1/auth/login", {"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]})
    ok(r.status_code == 200, "admin signed in")

    # 1. the applicant withdraws a sent application, even after admissions accepted it
    c, email, app_id = new_applicant()
    r = api(admin, f"/api/v1/manage/applications/{app_id}/status", {"status": "accepted", "note": ""})
    ok(r.status_code == 200 and r.json()["status"] == "accepted", f"admin may jump straight to any status ({r.text[:120]})")
    r = api(admin, f"/api/v1/manage/applications/{app_id}/status", {"status": "docs_pending", "note": "ขาด ปพ.1"})
    ok(r.status_code == 200 and r.json()["status"] == "docs_pending", "admin sets waiting for documents")
    r = api(c, f"/api/v1/me/applications/{app_id}/cancel", {})
    ok(r.status_code == 200, "applicant cancels a sent application")
    mine = c.get("/api/v1/me").json()["applications"]
    ok(next(a for a in mine if a["id"] == app_id)["status"] == "cancelled", "applicant sees it cancelled")
    r = api(c, f"/api/v1/me/applications/{app_id}/cancel", {})
    ok(r.status_code == 400, "cancelling twice is refused")
    first = next(a for a in mine if a["id"] == app_id)
    r = api(c, "/api/v1/me/applications", {"program_id": first["program_id"], "round_id": first["round_id"], "form": FULL})
    ok(r.status_code == 200, f"applicant applies again after withdrawing ({r.text[:120]})")
    again = next(a for a in c.get("/api/v1/me").json()["applications"] if a["id"] == app_id)
    ok(again["status"] == "draft" and not again["note"] and not again["submitted_at"] and not again["reference"],
       "the reopened application starts clean (no old note, send date or reference)")

    # 2. roles: only admins reach the console; a role given by email takes effect on the next call
    ok(c.get("/api/v1/admin/users").status_code == 403, "applicant is refused the admin API")
    ok(c.get("/api/v1/admin/geo").status_code == 403, "applicant is refused the GEO report")
    g = admin.get("/api/v1/admin/geo")
    ok(g.status_code == 200 and "by_kind" in g.json()["traffic"] and "data_status" in g.json()["data"]
       and g.json()["coverage"]["sitemap_urls"] > 0 and any(f["name"] == "llms.txt" for f in g.json()["files"]),
       "admin reads measured AI traffic and data freshness")
    ok(c.post("/api/v1/geo/hit", json={"path": "/", "user_agent": "GPTBot"}).status_code == 404,
       "GEO counter refuses requests without the edge key")
    ok(api(c, "/api/v1/admin/roles", {"email": email, "role": "admin"}).status_code == 403,
       "applicant cannot make itself admin")
    r = api(admin, "/api/v1/admin/roles", {"email": email, "role": "staff"})
    ok(r.status_code == 200 and r.json()["role"] == "staff", "admin gives the staff role by email")
    ok(c.get("/api/v1/manage/applications").status_code == 200, "new staff member can open admissions management")
    ok(c.get("/api/v1/admin/logs").status_code == 403, "staff is still refused the admin-only API")
    me_id = admin.get("/api/v1/session").json()["user"]["id"]
    ok(api(admin, f"/api/v1/admin/users/{me_id}/role", {"role": "applicant"}).status_code == 400,
       "admin cannot change its own role")
    users = admin.get("/api/v1/admin/users", params={"q": email}).json()
    ok(users["total"] == 1 and users["users"][0]["role"] == "staff", "user search finds the account")

    # 3. logs
    logs = admin.get("/api/v1/admin/logs", params={"action": "user"}).json()
    ok(any(i["action"] == "user.role" and i["target"] == str(users["users"][0]["id"]) for i in logs["items"]),
       "role change is in the audit log")
    ok(admin.get("/api/v1/admin/logs", params={"kind": "tools"}).status_code == 200, "tool call log opens")

    # 4. permanent deletion needs the exact confirmation
    c2, email2, app2 = new_applicant()
    ok(api(admin, f"/api/v1/admin/applications/{app2}/delete", {"confirm": "nope"}).status_code == 400,
       "application delete without the right id is refused")
    ok(api(admin, f"/api/v1/admin/applications/{app2}/delete", {"confirm": str(app2)}).status_code == 200,
       "admin deletes one application")
    ok(admin.get(f"/api/v1/manage/applications/{app2}").status_code == 404, "the application is gone")
    uid = users["users"][0]["id"]
    ok(api(admin, f"/api/v1/admin/users/{uid}/delete", {"confirm": "wrong@example.com"}).status_code == 400,
       "user delete without the right email is refused")
    ok(api(admin, f"/api/v1/admin/users/{uid}/delete", {"confirm": email}).status_code == 200, "admin deletes a user")
    ok(admin.get("/api/v1/admin/users", params={"q": email}).json()["total"] == 0, "the user is gone from the database")
    ok(c.get("/api/v1/me").status_code == 401, "the deleted user's session no longer works")
    ok(admin.get(f"/api/v1/manage/applications/{app_id}").status_code == 404, "their applications are gone too")
    uid2 = admin.get("/api/v1/admin/users", params={"q": email2}).json()["users"][0]["id"]
    api(admin, f"/api/v1/admin/users/{uid2}/delete", {"confirm": email2})
    print("admin console smoke test passed")


if __name__ == "__main__":
    main()
