"""Passwords, tokens, keyed hashes and rate limiting."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import logging
import secrets
import threading
import time

import bcrypt

from . import config

log = logging.getLogger("spu")


# --- passwords ----------------------------------------------------------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode())
    except ValueError:
        return False


_DUMMY_HASH = bcrypt.hashpw(b"timing-equaliser", bcrypt.gensalt(rounds=12)).decode()


def verify_or_dummy(password: str, hashed: str | None) -> bool:
    """Spend the same time whether or not the account exists."""
    ok = verify_password(password, hashed or _DUMMY_HASH)
    return ok and hashed is not None


def password_problem(password: str) -> str | None:
    if len(password) < 10:
        return "รหัสผ่านต้องยาวอย่างน้อย 10 ตัวอักษร"
    if len(password.encode("utf-8")) > 72:
        return "รหัสผ่านยาวเกิน 72 ไบต์"
    return None


# --- tokens -------------------------------------------------------------------
def new_token(prefix: str = "spu_") -> str:
    return prefix + secrets.token_urlsafe(32)


def token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def subject_hash(value: str) -> str:
    """Keyed hash so logs can count unique users without storing who they are."""
    return hmac.new(config.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()[:32]


# --- client address (rate-limit key) -------------------------------------------------
def _ip_or_none(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address((value or "").strip()))
    except ValueError:
        return None


def client_ip_from(headers, peer: str, edge: bool = True) -> str:
    """Address used for rate limits. Order: the Cloudflare Worker's X-SPU-Client-IP (only with the right EDGE_KEY),
    then CF-Connecting-IP (set by Cloudflare, which callers cannot override) when TRUST_PROXY_HEADERS, then the
    connecting address. X-Forwarded-For is never read here: a direct caller can put anything at its start."""
    if edge and config.EDGE_KEY:
        sent = headers.get("x-spu-edge-key", "")
        if sent and hmac.compare_digest(sent, config.EDGE_KEY):
            ip = _ip_or_none(headers.get("x-spu-client-ip", ""))
            if ip:
                return ip
    if config.TRUST_PROXY_HEADERS and (config.EDGE_KEY or not edge):
        ip = _ip_or_none(headers.get("cf-connecting-ip", ""))
        if ip:
            return ip
    return peer


# --- rate limiting ------------------------------------------------------------
class RateLimiter:
    """Fixed-window counter shared by every process.

    Store: Redis when REDIS_URL is set, otherwise a small UNLOGGED table in PostgreSQL (so hosts without a
    Redis add-on still share limits between services). Falls back to process memory if the store fails.
    """

    def __init__(self, redis_url: str | None = None, store: str | None = None):
        self._redis = None
        self._mem: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()
        self.store = store or ("redis" if redis_url else "postgres")
        if self.store == "redis" and redis_url:
            try:
                import redis

                self._redis = redis.Redis.from_url(redis_url, socket_timeout=0.5, socket_connect_timeout=0.5)
            except Exception:  # pragma: no cover
                self.store = "memory"

    def _hit_postgres(self, bucket: str, window_s: int) -> int:
        from sqlalchemy import text

        from .db import engine

        with engine.begin() as c:
            count = c.execute(text(
                "INSERT INTO rate_limits (bucket, count, expires_at) "
                "VALUES (:b, 1, now() + make_interval(secs => :w)) "
                "ON CONFLICT (bucket) DO UPDATE SET count = rate_limits.count + 1 RETURNING count"),
                {"b": bucket, "w": window_s + 1}).scalar_one()
            if secrets.randbelow(100) == 0:  # cheap housekeeping, about 1 in 100 requests
                c.execute(text("DELETE FROM rate_limits WHERE expires_at < now()"))
        return int(count)

    def hit(self, key: str, limit: int, window_s: int) -> bool:
        """Count one request; return True if it is allowed."""
        bucket = f"rl:{key}:{int(time.time() // window_s)}"
        try:
            if self._redis is not None:
                pipe = self._redis.pipeline()
                pipe.incr(bucket)
                pipe.expire(bucket, window_s + 1)
                return int(pipe.execute()[0]) <= limit
            if self.store == "postgres":
                return self._hit_postgres(bucket, window_s) <= limit
        except Exception:
            log.warning("rate limit store %s unavailable, using in-memory counter", self.store)
        with self._lock:
            now = time.time()
            self._mem = {k: v for k, v in self._mem.items() if v[1] > now}
            count, exp = self._mem.get(bucket, (0, now + window_s))
            self._mem[bucket] = (count + 1, exp)
            return count + 1 <= limit

    def healthy(self) -> bool:
        """True when the shared store answers (memory store is always healthy)."""
        try:
            if self._redis is not None:
                return bool(self._redis.ping())
            if self.store == "postgres":
                from sqlalchemy import text

                from .db import engine

                with engine.connect() as c:
                    c.execute(text("SELECT 1 FROM rate_limits LIMIT 1"))
            return True
        except Exception:
            return False


limiter = RateLimiter(config.REDIS_URL, config.RATE_LIMIT_STORE or None)
