"""Qdrant hybrid search store (dense + sparse BM25 RRF) with metadata filtering and safe fallback."""

from __future__ import annotations

import logging
from typing import Any

from qdrant_client import QdrantClient, models

from app.config import get_settings
from app.rag.embeddings import (
    compute_sparse_vector,
    cosine_similarity,
    get_embedding_provider,
)
from app.rag.seed_blueprints import BLUEPRINTS

logger = logging.getLogger(__name__)


def _blueprint_to_text(bp: dict[str, Any]) -> str:
    arch = ", ".join(bp.get("key_architecture", []))
    return (
        f"{bp['title']} | Domain: {bp['domain']} | Complexity: {bp['complexity']} | "
        f"Region: {bp['region']} | {bp['description']} | Architecture: {arch} | "
        f"Lessons: {bp['lessons_learned']}"
    )


def _sparse_overlap_score(
    query_sparse: tuple[list[int], list[float]],
    doc_sparse: tuple[list[int], list[float]],
) -> float:
    q_map = dict(zip(query_sparse[0], query_sparse[1], strict=False))
    d_map = dict(zip(doc_sparse[0], doc_sparse[1], strict=False))
    if not q_map or not d_map:
        return 0.0
    score = sum(q_w * d_map[idx] for idx, q_w in q_map.items() if idx in d_map)
    norm = sum(q_map.values())
    return min(1.0, score / max(norm, 1e-6))


class HybridBlueprintStore:
    """Manages Qdrant hybrid indexing/search with transparent in-memory fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.collection_name = self.settings.qdrant_collection
        self.embedder = get_embedding_provider()
        self._client: QdrantClient | None = None
        self._qdrant_available: bool = False
        self._memory_records: list[dict[str, Any]] = []
        self._connect()

    def _connect(self) -> None:
        try:
            api_key = self.settings.qdrant_api_key or None
            client = QdrantClient(
                url=self.settings.qdrant_url,
                api_key=api_key,
                timeout=3.0,
            )
            client.get_collections()
            self._client = client
            self._qdrant_available = True
            logger.info("Connected to Qdrant at %s", self.settings.qdrant_url)
        except Exception as exc:
            self._client = None
            self._qdrant_available = False
            logger.info(
                "Qdrant unreachable at %s (%s); using in-memory hybrid search fallback.",
                self.settings.qdrant_url,
                exc,
            )

    @property
    def is_qdrant_connected(self) -> bool:
        return self._qdrant_available and self._client is not None

    def ensure_collection(self) -> None:
        """Ensure Qdrant collection exists with named dense + sparse vectors."""
        if not self.is_qdrant_connected or self._client is None:
            return
        existing = {c.name for c in self._client.get_collections().collections}
        if self.collection_name in existing:
            return
        self._client.create_collection(
            collection_name=self.collection_name,
            vectors_config={
                "dense": models.VectorParams(
                    size=self.embedder.dimension,
                    distance=models.Distance.COSINE,
                )
            },
            sparse_vectors_config={
                "sparse": models.SparseVectorParams(
                    index=models.SparseIndexParams(on_disk=False),
                )
            },
        )
        for field_name in ("domain", "complexity", "region"):
            self._client.create_payload_index(
                collection_name=self.collection_name,
                field_name=field_name,
                field_schema=models.PayloadSchemaType.KEYWORD,
            )

    def upsert_blueprints(self, blueprints: list[dict[str, Any]] | None = None) -> int:
        """Upsert consulting blueprints into both Qdrant (when available) and memory index."""
        items = blueprints if blueprints is not None else BLUEPRINTS
        texts = [_blueprint_to_text(bp) for bp in items]
        dense_vectors = self.embedder.embed_texts(texts)
        sparse_vectors = [compute_sparse_vector(t) for t in texts]

        self._memory_records = []
        points: list[models.PointStruct] = []
        for idx, (bp, dense_vec, (sp_idx, sp_val)) in enumerate(
            zip(items, dense_vectors, sparse_vectors, strict=False),
            start=1,
        ):
            self._memory_records.append(
                {
                    "payload": bp,
                    "dense": dense_vec,
                    "sparse": (sp_idx, sp_val),
                }
            )
            points.append(
                models.PointStruct(
                    id=idx,
                    vector={
                        "dense": dense_vec,
                        "sparse": models.SparseVector(indices=sp_idx, values=sp_val),
                    },
                    payload=bp,
                )
            )

        if self.is_qdrant_connected and self._client is not None:
            try:
                self.ensure_collection()
                self._client.upsert(collection_name=self.collection_name, points=points)
                logger.info(
                    "Upserted %d blueprints into Qdrant collection '%s'.",
                    len(points),
                    self.collection_name,
                )
            except Exception as exc:
                logger.warning("Qdrant upsert failed (%s); keeping memory index active.", exc)
                self._qdrant_available = False

        return len(items)

    def _build_filter(
        self,
        domain: str | None = None,
        complexity: str | None = None,
        region: str | None = None,
    ) -> models.Filter | None:
        conditions: list[models.Condition] = []
        if domain and domain != "general_enterprise":
            conditions.append(
                models.FieldCondition(key="domain", match=models.MatchValue(value=domain))
            )
        if complexity:
            conditions.append(
                models.FieldCondition(key="complexity", match=models.MatchValue(value=complexity))
            )
        if region:
            conditions.append(
                models.FieldCondition(key="region", match=models.MatchValue(value=region))
            )
        return models.Filter(must=conditions) if conditions else None

    def hybrid_search(
        self,
        query: str,
        domain: str | None = None,
        complexity: str | None = None,
        region: str | None = None,
        limit: int = 4,
    ) -> list[dict[str, Any]]:
        """Run hybrid search (dense + BM25 sparse RRF) with graceful filter relaxation."""
        if not self._memory_records:
            self.upsert_blueprints(BLUEPRINTS)

        q_dense = self.embedder.embed_query(query)
        q_sparse = compute_sparse_vector(query)

        if self.is_qdrant_connected and self._client is not None:
            try:
                results = self._search_qdrant(q_dense, q_sparse, domain, complexity, region, limit)
                if results:
                    return results
                # Relax region/complexity filter if strict metadata filter returned zero hits
                if domain or complexity or region:
                    return self._search_qdrant(q_dense, q_sparse, domain, None, None, limit) or (
                        self._search_qdrant(q_dense, q_sparse, None, None, None, limit)
                    )
            except Exception as exc:
                logger.warning("Qdrant query failed (%s); falling back to memory search.", exc)

        return self._search_memory(q_dense, q_sparse, domain, complexity, region, limit)

    def _search_qdrant(
        self,
        q_dense: list[float],
        q_sparse: tuple[list[int], list[float]],
        domain: str | None,
        complexity: str | None,
        region: str | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        assert self._client is not None
        query_filter = self._build_filter(domain=domain, complexity=complexity, region=region)
        prefetch = [
            models.Prefetch(
                query=q_dense,
                using="dense",
                limit=max(limit * 3, 10),
                filter=query_filter,
            ),
            models.Prefetch(
                query=models.SparseVector(indices=q_sparse[0], values=q_sparse[1]),
                using="sparse",
                limit=max(limit * 3, 10),
                filter=query_filter,
            ),
        ]
        response = self._client.query_points(
            collection_name=self.collection_name,
            prefetch=prefetch,
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=True,
        )
        matches: list[dict[str, Any]] = []
        for rank, point in enumerate(response.points, start=1):
            payload = dict(point.payload or {})
            raw_score = float(point.score or 0.0)
            # Normalize RRF score cleanly into [0.55, 0.99] display range
            normalized = min(0.99, max(0.50, round(0.96 - (rank - 1) * 0.06 + raw_score * 0.1, 3)))
            payload["relevance_score"] = normalized
            matches.append(payload)
        return matches

    def _search_memory(
        self,
        q_dense: list[float],
        q_sparse: tuple[list[int], list[float]],
        domain: str | None,
        complexity: str | None,
        region: str | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        scored: list[tuple[float, dict[str, Any]]] = []
        for record in self._memory_records:
            payload = record["payload"]
            dense_sim = cosine_similarity(q_dense, record["dense"])
            sparse_sim = _sparse_overlap_score(q_sparse, record["sparse"])
            metadata_boost = 0.0
            if domain and payload.get("domain") == domain:
                metadata_boost += 0.25
            if complexity and payload.get("complexity") == complexity:
                metadata_boost += 0.08
            if region and payload.get("region") == region:
                metadata_boost += 0.05
            combined = 0.55 * dense_sim + 0.35 * sparse_sim + metadata_boost
            scored.append((combined, payload))

        scored.sort(key=lambda item: item[0], reverse=True)
        top_items = scored[:limit]
        max_score = top_items[0][0] if top_items and top_items[0][0] > 0 else 1.0
        results: list[dict[str, Any]] = []
        for score, payload in top_items:
            entry = dict(payload)
            entry["relevance_score"] = round(min(0.98, max(0.45, score / max(max_score, 0.65))), 3)
            results.append(entry)
        return results

    def check_health(self) -> tuple[str, str]:
        """Return health status and detail message for /api/health."""
        if self.is_qdrant_connected and self._client is not None:
            try:
                info = self._client.get_collection(self.collection_name)
                return (
                    "healthy",
                    f"Qdrant connected ({self.collection_name}, {info.points_count} blueprints)",
                )
            except Exception as exc:
                return "degraded", f"Qdrant connected but collection check failed: {exc}"
        return (
            "degraded",
            f"In-memory hybrid fallback active ({len(self._memory_records)} blueprints loaded)",
        )


_store_singleton: HybridBlueprintStore | None = None


def get_blueprint_store() -> HybridBlueprintStore:
    """Return singleton HybridBlueprintStore instance."""
    global _store_singleton
    if _store_singleton is None:
        _store_singleton = HybridBlueprintStore()
    return _store_singleton
