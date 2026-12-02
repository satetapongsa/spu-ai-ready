"""Passwords, tokens, keyed hashes and rate limiting."""
from __future__ import annotations

import hashlib
import hmac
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


# --- rate limiting ------------------------------------------------------------
class RateLimiter:
    """Fixed-window counter in Redis; falls back to process memory if Redis is unreachable."""

    def __init__(self, redis_url: str | None = None):
        self._redis = None
        self._mem: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()
        if redis_url:
            try:
                import redis

                self._redis = redis.Redis.from_url(redis_url, socket_timeout=0.5, socket_connect_timeout=0.5)
            except Exception:  # pragma: no cover
                self._redis = None

    def hit(self, key: str, limit: int, window_s: int) -> bool:
        """Count one request; return True if it is allowed."""
        bucket = f"rl:{key}:{int(time.time() // window_s)}"
        if self._redis is not None:
            try:
                pipe = self._redis.pipeline()
                pipe.incr(bucket)
                pipe.expire(bucket, window_s + 1)
                count = pipe.execute()[0]
                return int(count) <= limit
            except Exception:
                log.warning("redis unavailable, using in-memory rate limit")
        with self._lock:
            now = time.time()
            self._mem = {k: v for k, v in self._mem.items() if v[1] > now}
            count, exp = self._mem.get(bucket, (0, now + window_s))
            self._mem[bucket] = (count + 1, exp)
            return count + 1 <= limit


    def healthy(self) -> bool:
        """True when the shared store works (or none is configured, e.g. in tests)."""
        if self._redis is None:
            return True
        try:
            return bool(self._redis.ping())
        except Exception:
            return False


limiter = RateLimiter(config.REDIS_URL)
