"""Offline text embedding: hashed character n-grams.

Thai has no spaces between words, so character 2- and 3-grams work better than word tokens here.
No external API is needed; a real embedding model can replace `embed` later without schema changes
other than the vector size.
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata

DIM = 384
_SPACE = re.compile(r"\s+")
_DROP = re.compile(r"[^\w฀-๿ ]+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    text = _DROP.sub(" ", text)
    return _SPACE.sub(" ", text).strip()


def ngrams(text: str, sizes: tuple[int, ...] = (2, 3)) -> list[str]:
    out: list[str] = []
    for word in normalize(text).split(" "):
        if not word:
            continue
        padded = f" {word} "
        for n in sizes:
            out.extend(padded[i:i + n] for i in range(max(len(padded) - n + 1, 1)))
    return out


def embed(text: str) -> list[float]:
    vec = [0.0] * DIM
    for g in ngrams(text):
        h = hashlib.blake2b(g.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "little") % DIM
        vec[idx] += 1.0 if h[4] & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm else vec


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def trigram_overlap(a: str, b: str) -> float:
    """Jaccard overlap of character n-grams, 0..1 (used for short skill/interest matching)."""
    ga, gb = set(ngrams(a)), set(ngrams(b))
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga | gb)
