"""OAuth 2.1 endpoints so AI apps can connect to the applicant MCP endpoint without copying a token by hand."""
from __future__ import annotations

from urllib.parse import quote, urlencode, urlsplit

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse

from .. import config, oauth, services
from ..db import session_scope
from ..security import limiter
from .common import CSP, check_csrf, client_ip, current_user, render

router = APIRouter()
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Content-Type, Authorization",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Cache-Control": "no-store"}


def _json(body: dict, status: int = 200) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers=CORS)


def _limited(request: Request, scope: str, limit: int, window: int = 60) -> bool:
    return not limiter.hit(f"{scope}:{client_ip(request)}", limit, window)


@router.options("/{path:path}", include_in_schema=False)
def preflight(path: str):
    if path.startswith(("oauth/", ".well-known/")):
        return JSONResponse({}, headers=CORS)
    return JSONResponse({}, status_code=404)


@router.get("/.well-known/oauth-authorization-server")
def as_metadata():
    return _json(oauth.metadata())


@router.post("/oauth/register")
async def register(request: Request):
    if _limited(request, "oauth-register", 10, 3600):
        return _json({"error": "slow_down"}, 429)
    try:
        data = await request.json()
    except ValueError:
        return _json({"error": "invalid_client_metadata", "error_description": "JSON body required"}, 400)
    if not isinstance(data, dict):
        return _json({"error": "invalid_client_metadata"}, 400)
    try:
        with session_scope() as s:
            c = oauth.register_client(s, data)
            services.audit(s, "oauth", "oauth.register", c.client_id, name=c.client_name)
            return _json(oauth.client_response(c), 201)
    except oauth.OAuthError as e:
        return _json(e.body(), e.status)


def _redirect_error(params: dict, e: oauth.OAuthError) -> RedirectResponse:
    q = {"error": e.error, "error_description": e.description, **({"state": params["state"]} if params["state"] else {})}
    sep = "&" if "?" in params["redirect_uri"] else "?"
    return RedirectResponse(f"{params['redirect_uri']}{sep}{urlencode(q)}", status_code=303)


def _check(s, q: dict):
    """Returns (client, params, error_response). Client/redirect errors are shown on our page, never redirected."""
    try:
        client, params = oauth.check_authorize(s, q)
        return client, params, None
    except oauth.OAuthError as e:
        if e.error in ("invalid_client",) or "redirect_uri" in e.description:
            return None, None, e
        # validation after the redirect URI was confirmed: tell the client through the redirect
        client = oauth.get_client(s, q.get("client_id", ""))
        ruri = q.get("redirect_uri") or client.redirect_uris[0]
        return None, {"redirect_uri": ruri, "state": (q.get("state") or "")[:500]}, e


@router.get("/oauth/authorize")
def authorize_form(request: Request):
    q = dict(request.query_params)
    with session_scope() as s:
        client, params, err = _check(s, q)
        if err and params is None:
            return render(request, "error.html", current_user(request, s), 400, code=400,
                          message=f"คำขอเชื่อมต่อไม่ถูกต้อง: {err.description}")
        if err:
            return _redirect_error(params, err)
        user = current_user(request, s)
        if not user:
            nxt = quote(f"/oauth/authorize?{request.url.query}", safe="")
            return RedirectResponse(f"/login?next={nxt}", status_code=303)
        staff = params["scope"] == config.STAFF_SCOPE
        if staff and user.role not in config.STAFF_ENDPOINT_ROLES:
            return render(request, "error.html", user, 403, code=403,
                          message="การเชื่อมต่อนี้สำหรับเจ้าหน้าที่รับสมัครเท่านั้น")
        has_consent = staff or services.has_consent(s, user.id)  # PDPA consent is the applicant's, not staff's
        resp = render(request, "oauth_consent.html", user, client_name=client.client_name, params=params,
                      redirect_host=urlsplit(params["redirect_uri"]).netloc, has_consent=has_consent,
                      access_minutes=config.OAUTH_ACCESS_MINUTES, staff=staff)
    # browsers apply form-action to the redirect after the POST, so the client's origin must be allowed
    p = urlsplit(params["redirect_uri"])
    resp.headers["Content-Security-Policy"] = CSP.replace("form-action 'self'", f"form-action 'self' {p.scheme}://{p.netloc}")
    resp.headers["Cache-Control"] = "no-store"
    return resp


@router.post("/oauth/authorize")
def authorize(request: Request, decision: str = Form(""), csrf: str = Form(""), client_id: str = Form(""),
              redirect_uri: str = Form(""), state: str = Form(""), code_challenge: str = Form(""),
              resource: str = Form(""), scope: str = Form(""), consent: str = Form("")):
    check_csrf(request, csrf)
    q = {"client_id": client_id, "redirect_uri": redirect_uri, "state": state, "code_challenge": code_challenge,
         "code_challenge_method": "S256", "response_type": "code", "resource": resource, "scope": scope}
    with session_scope() as s:
        client, params, err = _check(s, q)
        if err and params is None:
            return render(request, "error.html", current_user(request, s), 400, code=400, message=err.description)
        if err:
            return _redirect_error(params, err)
        user = current_user(request, s)
        if not user:
            return RedirectResponse("/login", status_code=303)
        if decision != "allow":
            services.audit(s, f"user:{user.id}", "oauth.deny", client.client_id)
            return _redirect_error(params, oauth.OAuthError("access_denied", "the user declined"))
        if params["scope"] == config.STAFF_SCOPE:
            if user.role not in config.STAFF_ENDPOINT_ROLES:
                return _redirect_error(params, oauth.OAuthError("access_denied", "staff only"))
        else:
            if consent == "yes" and not services.has_consent(s, user.id):
                services.set_consent(s, user, True)
            if not services.has_consent(s, user.id):
                return _redirect_error(params, oauth.OAuthError("access_denied", "consent for AI connectors is required"))
        code = oauth.issue_code(s, user, params)
        services.audit(s, f"user:{user.id}", "oauth.authorize", client.client_id)
    sep = "&" if "?" in params["redirect_uri"] else "?"
    q = {"code": code, **({"state": params["state"]} if params["state"] else {}), "iss": oauth.issuer()}
    return RedirectResponse(f"{params['redirect_uri']}{sep}{urlencode(q)}", status_code=303)


@router.post("/oauth/token")
async def token(request: Request):
    if _limited(request, "oauth-token", 30):
        return _json({"error": "slow_down"}, 429)
    form = {k: str(v)[:600] for k, v in (await request.form()).items()}
    grant = form.get("grant_type")
    # errors are caught inside the transaction so that "code used" and reuse revocations are committed
    with session_scope() as s:
        try:
            if grant == "authorization_code":
                return _json(oauth.exchange_code(s, form))
            if grant == "refresh_token":
                return _json(oauth.refresh(s, form))
            raise oauth.OAuthError("unsupported_grant_type")
        except oauth.OAuthError as e:
            err = e
    return _json(err.body(), err.status)


@router.post("/oauth/revoke")
async def revoke(request: Request):
    if _limited(request, "oauth-revoke", 30):
        return _json({"error": "slow_down"}, 429)
    form = await request.form()
    with session_scope() as s:
        oauth.revoke_token(s, str(form.get("token", ""))[:200])
    return _json({})  # RFC 7009: always 200, even for unknown tokens
