"""Settings from environment variables. Secrets never have a usable default."""
from __future__ import annotations

import logging
import os
import secrets

log = logging.getLogger("spu")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://spu:spu@localhost:5433/spu")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6380/0")

SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    log.warning("SECRET_KEY missing or shorter than 32 chars: using a random key, sessions reset on restart")
    SECRET_KEY = secrets.token_urlsafe(48)

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8300").rstrip("/")
MCP_PUBLIC_URL = os.getenv("MCP_PUBLIC_URL", "http://localhost:8301/mcp")
COOKIE_SECURE = _bool("COOKIE_SECURE")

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

CONFIRM_LINK_MINUTES = 30
CONSENT_VERSION = "2027-01"
UNIVERSITY_NAME = "มหาวิทยาลัยศรีปทุม"
UNIVERSITY_NAME_EN = "Sripatum University"
SAMPLE_DATA_NOTE = "ข้อมูลในระบบนี้เป็นข้อมูลตัวอย่างสำหรับพัฒนาและทดสอบ ยังไม่ใช่ข้อมูลทางการของมหาวิทยาลัย"
