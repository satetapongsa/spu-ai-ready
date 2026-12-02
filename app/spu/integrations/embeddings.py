"""Embedding providers. The vector size is fixed by the schema (embedding.DIM), so remote models are asked
for that many dimensions. Changing provider needs `python -m spu.manage reindex`."""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Protocol

import httpx

from .. import config
from ..embedding import DIM, embed as ngram_embed

log = logging.getLogger("spu")


class EmbeddingError(Exception):
    pass


class Embedder(Protocol):
    model_id: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class NgramEmbedder:
    model_id = "ngram-v1"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [ngram_embed(t) for t in texts]


class OpenAICompatibleEmbedder:
    """Any service that implements POST {base}/embeddings (OpenAI, Azure OpenAI, vLLM, Ollama, ...)."""

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 20):
        if not api_key:
            raise EmbeddingError("EMBEDDING_API_KEY is not set")
        self.base_url, self.model, self.timeout = base_url, model, timeout
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self.model_id = f"openai:{model}:{DIM}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 64):
            batch = [t[:8000] for t in texts[i:i + 64]]
            try:
                r = httpx.post(f"{self.base_url}/embeddings", headers=self._headers, timeout=self.timeout,
                               json={"model": self.model, "input": batch, "dimensions": DIM})
                r.raise_for_status()
                data = sorted(r.json()["data"], key=lambda d: d["index"])
            except (httpx.HTTPError, KeyError, ValueError) as e:
                raise EmbeddingError(f"embedding request failed: {type(e).__name__}") from None
            vecs = [d["embedding"] for d in data]
            if any(len(v) != DIM for v in vecs):
                raise EmbeddingError(f"provider returned a vector size other than {DIM}")
            out.extend(vecs)
        return out


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    if config.EMBEDDING_PROVIDER == "openai":
        return OpenAICompatibleEmbedder(config.EMBEDDING_API_URL, config.EMBEDDING_API_KEY, config.EMBEDDING_MODEL)
    if config.EMBEDDING_PROVIDER != "ngram":
        log.warning("unknown EMBEDDING_PROVIDER %r, using ngram", config.EMBEDDING_PROVIDER)
    return NgramEmbedder()
