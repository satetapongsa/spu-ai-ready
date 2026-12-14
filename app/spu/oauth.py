"""OAuth 2.1 authorization server rules (authorization code + PKCE S256, refresh rotation, dynamic registration).
Pure checks and database operations; HTTP handling is in web/oauth_routes.py."""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .models import AccessToken, OAuthClient, OAuthCode, OAuthRefreshToken, User, utcnow
from .security import new_token, token_hash

CODE_MINUTES = 10
VERIFIER = re.compile(r"^[A-Za-z0-9\-._~]{43,128}$")
CHALLENGE = re.compile(r"^[A-Za-z0-9\-_]{43}$")


class OAuthError(Exception):
    def __init__(self, error: str, description: str = "", status: int = 400):
        super().__init__(description or error)
        self.error, self.description, self.status = error, description, status

    def body(self) -> dict:
        return {"error": self.error, **({"error_description": self.description} if self.description else {})}


def issuer() -> str:
    """Same form the MCP SDK advertises in its protected-resource metadata (with a trailing slash)."""
    return config.PUBLIC_BASE_URL + "/"


def metadata() -> dict:
    base = config.PUBLIC_BASE_URL
    return {
        "issuer": issuer(),
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/oauth/token",
        "registration_endpoint": f"{base}/oauth/register",
        "revocation_endpoint": f"{base}/oauth/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "revocation_endpoint_auth_methods_supported": ["none"],
        "scopes_supported": [config.OAUTH_SCOPE, config.STAFF_SCOPE],
        "service_documentation": f"{config.SITE_URL}/connect",  # the connect guide lives on the web app
    }


def valid_redirect_uri(uri: str) -> bool:
    try:
        p = urlsplit(uri)
    except ValueError:
        return False
    if p.fragment or not p.hostname or len(uri) > 500:
        return False
    if p.scheme == "https":
        return True
    return p.scheme == "http" and p.hostname in ("localhost", "127.0.0.1", "::1")  # native / dev clients


def register_client(s: Session, data: dict) -> OAuthClient:
    uris = data.get("redirect_uris")
    if not isinstance(uris, list) or not 1 <= len(uris) <= 5 or not all(isinstance(u, str) and valid_redirect_uri(u) for u in uris):
        raise OAuthError("invalid_redirect_uri", "redirect_uris must be 1-5 https (or http://localhost) URLs")
    grants = data.get("grant_types") or ["authorization_code", "refresh_token"]
    if not set(grants) <= {"authorization_code", "refresh_token"}:
        raise OAuthError("invalid_client_metadata", "unsupported grant_types")
    name = " ".join(str(data.get("client_name") or "AI connector").split())[:120]
    c = OAuthClient(client_id="spc_" + secrets.token_urlsafe(24), client_name=name, redirect_uris=uris)
    s.add(c)
    s.flush()
    return c


def client_response(c: OAuthClient) -> dict:
    return {"client_id": c.client_id, "client_id_issued_at": int(c.created_at.timestamp()), "client_name": c.client_name,
            "redirect_uris": c.redirect_uris, "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"], "token_endpoint_auth_method": "none", "scope": config.OAUTH_SCOPE}


def get_client(s: Session, client_id: str) -> OAuthClient | None:
    return s.scalar(select(OAuthClient).where(OAuthClient.client_id == (client_id or "")[:64]))


def check_authorize(s: Session, q: dict) -> tuple[OAuthClient, dict]:
    """Validate an authorization request. Errors about the client or redirect URI must NOT redirect."""
    client = get_client(s, q.get("client_id", ""))
    if not client:
        raise OAuthError("invalid_client", "unknown client_id")
    redirect_uri = q.get("redirect_uri") or (client.redirect_uris[0] if len(client.redirect_uris) == 1 else "")
    if redirect_uri not in client.redirect_uris:
        raise OAuthError("invalid_request", "redirect_uri is not registered for this client")
    params = {"client_id": client.client_id, "redirect_uri": redirect_uri, "state": (q.get("state") or "")[:500],
              "scope": config.OAUTH_SCOPE, "code_challenge": q.get("code_challenge") or "",
              "resource": (q.get("resource") or "")[:300]}
    # the remaining errors can be returned to the client through the redirect
    if q.get("response_type") != "code":
        raise OAuthError("unsupported_response_type", "only response_type=code")
    if q.get("code_challenge_method") != "S256" or not CHALLENGE.match(params["code_challenge"]):
        raise OAuthError("invalid_request", "PKCE with code_challenge_method=S256 is required")
    # AI clients may add generic scopes (offline_access, openid ...); only OAUTH_SCOPE is ever granted
    # (RFC 6749 3.3 lets the server issue fewer scopes than requested), so unknown ones are ignored
    # the scope follows the MCP endpoint the token is for (RFC 8707 resource), never what the client asks for
    resource = params["resource"].rstrip("/")
    if resource == config.MCP_STAFF_URL.rstrip("/"):
        params["scope"] = config.STAFF_SCOPE
    elif resource and resource != config.MCP_APPLICANT_URL.rstrip("/"):
        raise OAuthError("invalid_target", "unknown resource")
    return client, params


def resource_for_scope(scope: str) -> str | None:
    """The MCP endpoint (RFC 8707 audience) a token was issued for. authorize() binds the scope to the endpoint:
    the staff resource gets STAFF_SCOPE, the applicant resource (or none) gets OAUTH_SCOPE, any other resource is
    refused; personal connector tokens carry OAUTH_SCOPE and are for the applicant endpoint only."""
    scopes = set((scope or "").split())
    if scopes == {config.STAFF_SCOPE}:
        return config.MCP_STAFF_URL
    if scopes == {config.OAUTH_SCOPE}:
        return config.MCP_APPLICANT_URL
    return None  # unknown or mixed: no endpoint accepts it


def issue_code(s: Session, user: User, params: dict) -> str:
    raw = secrets.token_urlsafe(32)
    s.add(OAuthCode(code_hash=token_hash(raw), client_id=params["client_id"], user_id=user.id,
                    redirect_uri=params["redirect_uri"], code_challenge=params["code_challenge"],
                    scope=params["scope"], resource=params["resource"],
                    expires_at=utcnow() + timedelta(minutes=CODE_MINUTES)))
    return raw


def _s256(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def _issue_tokens(s: Session, client: OAuthClient, user_id: int, scope: str, resource: str) -> dict:
    access = new_token()
    s.add(AccessToken(user_id=user_id, name=client.client_name[:60], token_hash=token_hash(access), prefix=access[:10],
                      expires_at=utcnow() + timedelta(minutes=config.OAUTH_ACCESS_MINUTES), kind="oauth",
                      client_id=client.client_id, scope=scope))
    refresh = new_token("spr_")
    s.add(OAuthRefreshToken(token_hash=token_hash(refresh), client_id=client.client_id, user_id=user_id, scope=scope,
                            resource=resource, expires_at=utcnow() + timedelta(days=config.OAUTH_REFRESH_DAYS)))
    return {"access_token": access, "token_type": "Bearer", "expires_in": config.OAUTH_ACCESS_MINUTES * 60,
            "refresh_token": refresh, "scope": scope}


def exchange_code(s: Session, form: dict) -> dict:
    client = get_client(s, form.get("client_id", ""))
    if not client:
        raise OAuthError("invalid_client", "unknown client_id", 401)
    code = s.scalar(select(OAuthCode).where(OAuthCode.code_hash == token_hash(form.get("code") or "")).with_for_update())
    verifier = form.get("code_verifier") or ""
    if not code or code.client_id != client.client_id or code.expires_at < utcnow():
        raise OAuthError("invalid_grant", "code is invalid or expired")
    if code.used_at:  # a replayed code: revoke what it produced
        revoke_client_tokens(s, code.user_id, client.client_id)
        raise OAuthError("invalid_grant", "code was already used")
    code.used_at = utcnow()
    if form.get("redirect_uri", code.redirect_uri) != code.redirect_uri:
        raise OAuthError("invalid_grant", "redirect_uri does not match")
    if not VERIFIER.match(verifier) or not hmac.compare_digest(_s256(verifier), code.code_challenge):
        raise OAuthError("invalid_grant", "PKCE verification failed")
    user = s.get(User, code.user_id)
    if not user or user.deleted_at:
        raise OAuthError("invalid_grant", "user no longer exists")
    return _issue_tokens(s, client, user.id, code.scope, code.resource)


def refresh(s: Session, form: dict) -> dict:
    client = get_client(s, form.get("client_id", ""))
    if not client:
        raise OAuthError("invalid_client", "unknown client_id", 401)
    rt = s.scalar(select(OAuthRefreshToken).where(OAuthRefreshToken.token_hash == token_hash(form.get("refresh_token") or ""))
                  .with_for_update())
    if not rt or rt.client_id != client.client_id or rt.expires_at < utcnow():
        raise OAuthError("invalid_grant", "refresh token is invalid or expired")
    if rt.revoked_at:  # reuse of a rotated refresh token: assume theft, revoke the whole grant
        revoke_client_tokens(s, rt.user_id, client.client_id)
        raise OAuthError("invalid_grant", "refresh token was already used")
    rt.revoked_at = utcnow()
    user = s.get(User, rt.user_id)
    if not user or user.deleted_at:
        raise OAuthError("invalid_grant", "user no longer exists")
    return _issue_tokens(s, client, user.id, rt.scope, rt.resource)


def revoke_client_tokens(s: Session, user_id: int, client_id: str) -> None:
    now = utcnow()
    for t in s.scalars(select(AccessToken).where(AccessToken.user_id == user_id, AccessToken.client_id == client_id,
                                                 AccessToken.revoked_at.is_(None))):
        t.revoked_at = now
    for r in s.scalars(select(OAuthRefreshToken).where(OAuthRefreshToken.user_id == user_id,
                                                       OAuthRefreshToken.client_id == client_id,
                                                       OAuthRefreshToken.revoked_at.is_(None))):
        r.revoked_at = now


def revoke_token(s: Session, raw: str) -> None:
    h, now = token_hash(raw or ""), utcnow()
    t = s.scalar(select(AccessToken).where(AccessToken.token_hash == h, AccessToken.kind == "oauth"))
    if t and not t.revoked_at:
        t.revoked_at = now
    r = s.scalar(select(OAuthRefreshToken).where(OAuthRefreshToken.token_hash == h))
    if r and not r.revoked_at:
        r.revoked_at = now
