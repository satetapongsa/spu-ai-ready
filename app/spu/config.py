"""Settings from environment variables. Secrets never have a usable default."""
from __future__ import annotations

import logging
import os
import secrets

log = logging.getLogger("spu")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _db_url(url: str) -> str:
    """Hosting platforms give postgres:// or postgresql:// URLs; SQLAlchemy needs the psycopg 3 driver name."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _host_url(url_var: str, host_var: str, default: str, path: str = "") -> str:
    """Full URL from env, or https://<host> when the platform only gives a host name (Render fromService)."""
    url, host = os.getenv(url_var, "").strip(), os.getenv(host_var, "").strip()
    if url:
        return url.rstrip("/")
    if host:
        if "." not in host:  # Render gives the service slug (spu-web-ezwc); its public name is <slug>.onrender.com
            host += ".onrender.com"
        return f"https://{host}{path}"
    return default


DATABASE_URL = _db_url(os.getenv("DATABASE_URL", "postgresql+psycopg://spu:spu@localhost:5433/spu"))
REDIS_URL = os.getenv("REDIS_URL", "").strip()  # empty: rate limits are kept in PostgreSQL
RATE_LIMIT_STORE = os.getenv("RATE_LIMIT_STORE", "").strip().lower()  # redis | postgres | memory (default: auto)

SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    log.warning("SECRET_KEY missing or shorter than 32 chars: using a random key, sessions reset on restart")
    SECRET_KEY = secrets.token_urlsafe(48)

PUBLIC_BASE_URL = _host_url("PUBLIC_BASE_URL", "PUBLIC_HOST", "http://localhost:8300")
# where people open the site (the React app on Cloudflare Pages); links shown to users and AI point here.
# PUBLIC_BASE_URL stays the backend: OAuth issuer, AEO files, staff/admin console.
SITE_URL = (os.getenv("SITE_URL", "").strip() or PUBLIC_BASE_URL).rstrip("/")
# ownership codes for Google Search Console / Bing Webmaster Tools (HTML meta tag method); public values
GOOGLE_SITE_VERIFICATION = os.getenv("GOOGLE_SITE_VERIFICATION", "").strip()
BING_SITE_VERIFICATION = os.getenv("BING_SITE_VERIFICATION", "").strip()
# IndexNow key (32 hex characters, public): the web app must serve it at SITE_URL/<key>.txt
INDEXNOW_KEY = os.getenv("INDEXNOW_KEY", "").strip().lower()
MCP_PUBLIC_URL = _host_url("MCP_PUBLIC_URL", "MCP_PUBLIC_HOST", "http://localhost:8301/mcp", "/mcp")
COOKIE_SECURE = _bool("COOKIE_SECURE")
# Trust CF-Connecting-IP / X-Forwarded-For for the client IP. Only when the ports are reachable solely through
# a proxy you control (Cloudflare Tunnel, BIND_ADDR=127.0.0.1); otherwise clients could fake their IP.
TRUST_PROXY_HEADERS = _bool("TRUST_PROXY_HEADERS")
# Secret shared with the Cloudflare Worker (wrangler secret EDGE_KEY). With it the backend trusts the worker's
# X-SPU-Client-IP and otherwise only CF-Connecting-IP (Cloudflare in front of Render overwrites that one), never the
# client-editable X-Forwarded-For. Empty: the old behaviour (address from the ASGI server).
EDGE_KEY = os.getenv("EDGE_KEY", "").strip()
if EDGE_KEY and len(EDGE_KEY) < 32:
    log.warning("EDGE_KEY shorter than 32 chars: ignored")
    EDGE_KEY = ""

# The first admin account is created from these on startup (only if both are set).
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

# robots.txt policy for crawlers that collect training data (AI search crawlers are always allowed).
ALLOW_AI_TRAINING = _bool("ALLOW_AI_TRAINING")

# Admin "import from URL" only fetches https pages on these hosts.
INGEST_ALLOWED_HOSTS = {h.strip().lower() for h in os.getenv("INGEST_ALLOWED_HOSTS", "www.spu.ac.th,spu.ac.th").split(",") if h.strip()}

RATE_PUBLIC_PER_MIN = int(os.getenv("RATE_PUBLIC_PER_MIN", "60"))
RATE_PRIVATE_PER_MIN = int(os.getenv("RATE_PRIVATE_PER_MIN", "10"))
RATE_LOGIN_PER_15MIN = int(os.getenv("RATE_LOGIN_PER_15MIN", "10"))
RATE_CHAT_PER_MIN = int(os.getenv("RATE_CHAT_PER_MIN", "12"))

# --- chatbot (OpenAI-compatible chat API: Groq, Ollama, OpenAI ...; "none" = answer from search only) ---
CHAT_PROVIDER = os.getenv("CHAT_PROVIDER", "none").strip().lower()
_CHAT_DEFAULTS = {
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
    "ollama": ("http://localhost:11434/v1", "qwen2.5:3b"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
}
CHAT_BASE_URL = (os.getenv("CHAT_BASE_URL", "").strip() or _CHAT_DEFAULTS.get(CHAT_PROVIDER, ("", ""))[0]).rstrip("/")
CHAT_MODEL = os.getenv("CHAT_MODEL", "").strip() or _CHAT_DEFAULTS.get(CHAT_PROVIDER, ("", ""))[1]
CHAT_API_KEY = os.getenv("CHAT_API_KEY", "").strip()  # not needed for Ollama
CHAT_TIMEOUT_S = float(os.getenv("CHAT_TIMEOUT_S", "25"))
CHAT_MAX_TOKENS = int(os.getenv("CHAT_MAX_TOKENS", "900"))

CONFIRM_LINK_MINUTES = 30
CONSENT_VERSION = "2027-01"
UNIVERSITY_NAME = "มหาวิทยาลัยศรีปทุม"
UNIVERSITY_NAME_EN = "Sripatum University"
# Who built the platform, shown in the footer (override with env when the credit changes)
DEVELOPER_NAME = os.getenv("DEVELOPER_NAME", "คณะเทคโนโลยีสารสนเทศ สาขาวิชาวิศวกรรมคอมพิวเตอร์ มหาวิทยาลัยศรีปทุม")
DEVELOPER_URL = os.getenv("DEVELOPER_URL", "https://www.spu.ac.th")
SAMPLE_DATA_NOTE = "ข้อมูลในระบบนี้เป็นข้อมูลตัวอย่างสำหรับพัฒนาและทดสอบ ยังไม่ใช่ข้อมูลทางการของมหาวิทยาลัย"

# MCP endpoints: public tools without sign-in, applicant tools behind OAuth 2.1 / personal token
MCP_APPLICANT_URL = _host_url("MCP_APPLICANT_URL", "MCP_APPLICANT_HOST", "http://localhost:8302/mcp", "/mcp")
OAUTH_ACCESS_MINUTES = int(os.getenv("OAUTH_ACCESS_MINUTES", "60"))
OAUTH_REFRESH_DAYS = int(os.getenv("OAUTH_REFRESH_DAYS", "30"))
OAUTH_SCOPE = "applications"
# staff endpoint: admissions staff and admins ask about applications through their AI app. Its tokens carry
# STAFF_SCOPE only, so they never work on the applicant endpoint and applicant tokens never work here.
MCP_STAFF_URL = _host_url("MCP_STAFF_URL", "MCP_STAFF_HOST", "http://localhost:8303/mcp", "/mcp")
STAFF_SCOPE = "staff"
STAFF_ROLES = ("staff", "admin")
# executives see the admissions dashboard: totals and trends only, never names, contacts or documents
EXEC_ROLES = ("executive", "admin")
ROLES = ("applicant", "staff", "executive", "admin")
# who may connect an AI app to the staff MCP endpoint; each tool still checks its own roles
STAFF_ENDPOINT_ROLES = ("staff", "executive", "admin")

# API gateway: the MCP servers do not open the database for their tools; they call the web app's
# /api/v1/gateway/* (same rules, rate limits and audit as the website). GATEWAY_URL empty = call the web app
# inside the same process (tests, single-container setups). GATEWAY_KEY proves the caller is our MCP server.
GATEWAY_URL = _host_url("GATEWAY_URL", "GATEWAY_HOST", "")
GATEWAY_KEY = os.getenv("GATEWAY_KEY", "").strip()
if len(GATEWAY_KEY) < 32:
    GATEWAY_KEY = secrets.token_urlsafe(32)  # only works in-process; set the same value on web and MCP services
    if GATEWAY_URL:
        log.warning("GATEWAY_KEY missing or shorter than 32 chars: MCP calls to %s will be refused", GATEWAY_URL)
GATEWAY_TIMEOUT_S = float(os.getenv("GATEWAY_TIMEOUT_S", "30"))
# The website chatbot reaches the knowledge base through the public MCP server (one engine for every channel);
# off, or when the MCP server does not answer in time, it searches the database directly.
CHAT_VIA_MCP = _bool("CHAT_VIA_MCP")
CHAT_MCP_TIMEOUT_S = float(os.getenv("CHAT_MCP_TIMEOUT_S", "8"))
CHAT_MCP_URL = os.getenv("CHAT_MCP_URL", "").strip() or MCP_PUBLIC_URL  # inside docker: http://mcp:8301/mcp

# Admissions system integration: "local" keeps applications here, "http" sends them to the real system
ADMISSIONS_BACKEND = os.getenv("ADMISSIONS_BACKEND", "local").strip().lower()
ADMISSIONS_API_URL = os.getenv("ADMISSIONS_API_URL", "").rstrip("/")
ADMISSIONS_API_KEY = os.getenv("ADMISSIONS_API_KEY", "")
ADMISSIONS_TIMEOUT_S = float(os.getenv("ADMISSIONS_TIMEOUT_S", "10"))

# Embeddings: "ngram" works offline; "openai" calls any OpenAI-compatible /embeddings endpoint
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "ngram").strip().lower()
EMBEDDING_API_URL = os.getenv("EMBEDDING_API_URL", "https://api.openai.com/v1").rstrip("/")
EMBEDDING_API_KEY = os.getenv("EMBEDDING_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

# Background worker
WORKER_INTERVAL_S = float(os.getenv("WORKER_INTERVAL_S", "5"))
STATUS_SYNC_S = int(os.getenv("STATUS_SYNC_S", "300"))
DRAFT_RETENTION_DAYS = int(os.getenv("DRAFT_RETENTION_DAYS", "30"))
OUTBOX_MAX_ATTEMPTS = int(os.getenv("OUTBOX_MAX_ATTEMPTS", "8"))
WEB_WORKERS = int(os.getenv("WEB_WORKERS", "2"))
# Run the worker loop inside the web process (hosting plans without a separate background worker)
EMBEDDED_WORKER = _bool("EMBEDDED_WORKER")
# Pull programs, tuition and TCAS rounds from www.spu.ac.th every N hours inside the web app (0 = off)
SPU_SYNC_HOURS = float(os.getenv("SPU_SYNC_HOURS", "0") or 0)

# Email (verification and password reset) through any SMTP server: Gmail with an app password, Brevo, the
# university's own server. SMTP_HOST empty = nothing is sent; with MAIL_LOG_LINKS=true (local only) the link is
# written to the log instead so the flow can be tried without a mail server.
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "").strip() or 587)
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_SECURITY = os.getenv("SMTP_SECURITY", "").strip().lower() or "starttls"  # starttls | ssl | none (local test only)
SMTP_FROM = os.getenv("SMTP_FROM", "").strip() or SMTP_USER
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "SPU AI Ready").strip()
SMTP_TIMEOUT_S = float(os.getenv("SMTP_TIMEOUT_S", "15"))
MAIL_LOG_LINKS = _bool("MAIL_LOG_LINKS")
EMAIL_VERIFY_HOURS = int(os.getenv("EMAIL_VERIFY_HOURS", "48"))
PASSWORD_RESET_MINUTES = int(os.getenv("PASSWORD_RESET_MINUTES", "30"))
# true: an application can be submitted only after the applicant has confirmed their email address
REQUIRE_VERIFIED_EMAIL = _bool("REQUIRE_VERIFIED_EMAIL")
