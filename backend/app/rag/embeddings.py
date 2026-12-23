"""Dual embedding factory (OpenAI text-embedding-3-large + local all-mpnet-base-v2 + sparse BM25)."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from collections import Counter
from typing import Protocol

import numpy as np

from app.config import get_settings

logger = logging.getLogger(__name__)

TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_]+")
STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "your",
        "have",
        "will",
        "are",
        "was",
        "were",
        "can",
        "not",
        "but",
        "all",
        "our",
        "their",
        "about",
        "want",
        "need",
    }
)


def tokenize(text: str) -> list[str]:
    """Tokenize text into normalized lowercase keywords."""
    return [
        tok.lower()
        for tok in TOKEN_PATTERN.findall(text)
        if len(tok) > 1 and tok.lower() not in STOPWORDS
    ]


def compute_sparse_vector(text: str, vocab_size: int = 32768) -> tuple[list[int], list[float]]:
    """Compute a BM25-style hashed sparse vector (indices, values) for hybrid Qdrant search."""
    tokens = tokenize(text)
    if not tokens:
        return [], []
    counts = Counter(tokens)
    k1 = 1.5
    b = 0.75
    avg_dl = 40.0
    doc_len = float(len(tokens))
    bucket_weights: dict[int, float] = {}
    for token, tf in counts.items():
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=4).digest()
        idx = int.from_bytes(digest, "big") % vocab_size
        tf_norm = (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * (doc_len / avg_dl)))
        bucket_weights[idx] = bucket_weights.get(idx, 0.0) + round(tf_norm, 6)
    indices = sorted(bucket_weights.keys())
    values = [bucket_weights[i] for i in indices]
    return indices, values


class EmbeddingProvider(Protocol):
    """Protocol implemented by all dense embedding backends."""

    name: str
    dimension: int

    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, query: str) -> list[float]: ...


class OpenAIEmbeddingProvider:
    """Primary API embedding provider using OpenAI text-embedding-3-large."""

    def __init__(self, api_key: str, model: str = "text-embedding-3-large") -> None:
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key)
        self._model = model
        self.name = f"openai:{model}"
        self.dimension = 3072 if "large" in model else 1536

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embeddings.create(model=self._model, input=texts)
        return [item.embedding for item in response.data]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


class LocalSentenceTransformerProvider:
    """Open-source Hugging Face fallback using all-mpnet-base-v2."""

    def __init__(self, model_name: str = "sentence-transformers/all-mpnet-base-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)
        self.name = f"local:{model_name}"
        dim = self._model.get_sentence_embedding_dimension()
        self.dimension = int(dim) if dim is not None else 768

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [vec.tolist() for vec in vectors]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


class DeterministicHashEmbeddingProvider:
    """Lightweight deterministic dense projector for offline / DEMO_MODE execution."""

    def __init__(self, dimension: int = 384) -> None:
        self.name = "hash:deterministic-384"
        self.dimension = dimension

    def _encode_single(self, text: str) -> list[float]:
        vec = np.zeros(self.dimension, dtype=np.float32)
        tokens = tokenize(text)
        if not tokens:
            return vec.tolist()
        for token in tokens:
            # Project unigrams and character trigrams into signed buckets for semantic smoothness
            features = [token] + [token[i : i + 3] for i in range(max(0, len(token) - 2))]
            for feat in features:
                digest = hashlib.sha256(feat.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % self.dimension
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                weight = 1.5 if feat == token else 0.4
                vec[idx] += sign * weight
        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return [round(float(x), 6) for x in vec]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._encode_single(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._encode_single(query)


_cached_provider: EmbeddingProvider | None = None


def get_embedding_provider(force_reload: bool = False) -> EmbeddingProvider:
    """Return configured dual embedding provider with safe graceful fallback."""
    global _cached_provider
    if _cached_provider is not None and not force_reload:
        return _cached_provider

    settings = get_settings()
    provider_choice = settings.embedding_provider

    if provider_choice == "hash":
        _cached_provider = DeterministicHashEmbeddingProvider()
        return _cached_provider

    if provider_choice in ("auto", "openai") and settings.openai_api_key and not settings.demo_mode:
        try:
            _cached_provider = OpenAIEmbeddingProvider(
                api_key=settings.openai_api_key,
                model=settings.openai_embedding_model,
            )
            logger.info("Using OpenAI embedding provider: %s", _cached_provider.name)
            return _cached_provider
        except Exception as exc:
            logger.warning("OpenAI embedding init failed (%s); falling back to local.", exc)

    if provider_choice in ("auto", "local") and not settings.demo_mode:
        try:
            _cached_provider = LocalSentenceTransformerProvider(settings.local_embedding_model)
            logger.info("Using local HuggingFace embedding provider: %s", _cached_provider.name)
            return _cached_provider
        except Exception as exc:
            logger.warning(
                "Local sentence-transformers unavailable (%s); using deterministic hash embedder.",
                exc,
            )

    _cached_provider = DeterministicHashEmbeddingProvider()
    logger.info("Using deterministic offline embedding provider: %s", _cached_provider.name)
    return _cached_provider


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two dense vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=False))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))
