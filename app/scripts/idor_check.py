"""Two applicants against a running stack: the second one must not read or change anything of the first.

Run inside the compose network:  docker compose run --rm --no-deps mcp python scripts/idor_check.py
"""
from __future__ import annotations

import secrets

from smoke import FULL, api, ok
from smoke_admin import client


def signed_up(c, program_id: int, round_id: int) -> dict:
    email = f"idor-{secrets.token_hex(4)}@example.com"
    r = api(c, "/api/v1/apply", {"program_id": program_id, "round_id": round_id, "form": FULL, "consent": True,
                                 "account": {"email": email, "full_name": "ผู้ทดสอบ สิทธิ์", "password": "Smoke-Test-9xq!"}})
    ok(r.status_code == 200, f"applicant created ({r.status_code})")
    return r.json()


def main():
    owner, other, anon = client(), client(), client()
    home = owner.get("/api/v1/home").json()
    programs = [p for f in home["faculties"] for p in f["programs"] if p["is_open"]]
    rnd = next(r for r in home["rounds"] if r["state"] == "open")
    a = signed_up(owner, programs[0]["id"], rnd["id"])
    signed_up(other, programs[1]["id"], rnd["id"])
    app_id, token = a["application_id"], a["confirm_token"]
    base = f"/api/v1/me/applications/{app_id}"

    def csrf(c):
        return {"X-CSRF-Token": c.get("/api/v1/session").json()["csrf"]}

    def upload(c):
        return c.post(f"{base}/documents", headers=csrf(c), data={"kind": "transcript"},
                      files={"file": ("t.pdf", b"%PDF-1.4 owner", "application/pdf")})

    ok(upload(owner).status_code == 200, "owner attaches a document")
    ok(owner.get(f"{base}/documents/transcript").status_code == 200, "owner downloads it")

    for who, c, codes in (("another applicant", other, {400, 403, 404}), ("a visitor", anon, {401, 403})):
        tries = {
            "download the document": c.get(f"{base}/documents/transcript"),
            "replace the document": upload(c),
            "delete the document": c.post(f"{base}/documents/transcript/delete", headers=csrf(c)),
            "cancel the application": api(c, f"{base}/cancel", {}),
            "open the confirm link": c.get(f"/api/v1/applications/confirm/{token}"),
            "send the application": api(c, f"/api/v1/applications/confirm/{token}", {"agree": True}),
            "list all applications": c.get("/api/v1/manage/applications"),
            "read it as staff": c.get(f"/api/v1/manage/applications/{app_id}"),
            "read the document as staff": c.get(f"/api/v1/manage/applications/{app_id}/documents/transcript"),
            "change its status": api(c, f"/api/v1/manage/applications/{app_id}/status", {"status": "accepted", "note": ""}),
            "delete it as admin": api(c, f"/api/v1/admin/applications/{app_id}/delete", {"confirm": str(app_id)}),
            "list users": c.get("/api/v1/admin/users"),
            "open the executive figures": c.get("/api/v1/exec/overview"),
        }
        for what, r in tries.items():
            ok(r.status_code in codes, f"{who} cannot {what} ({r.status_code})")

    ok(all(x["id"] != app_id for x in other.get("/api/v1/me").json()["applications"]), "another applicant does not see it")
    mine = next(x for x in owner.get("/api/v1/me").json()["applications"] if x["id"] == app_id)
    ok(mine["status"] == "draft" and owner.get(f"{base}/documents/transcript").content == b"%PDF-1.4 owner",
       "the owner's application and document are unchanged")


if __name__ == "__main__":
    main()
