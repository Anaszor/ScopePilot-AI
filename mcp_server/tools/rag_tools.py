"""Hybrid RAG search MCP tool querying Qdrant past project blueprints."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

# Ensure backend/app is importable when mcp_server runs standalone from monorepo root
_BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))


def search_past_projects(
    query: str,
    domain: str | None = None,
    complexity: str | None = None,
    region: str | None = None,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Search similar historical consulting blueprints using hybrid Qdrant RAG + metadata filters."""
    from app.rag.qdrant_store import get_blueprint_store

    store = get_blueprint_store()
    matches = store.hybrid_search(
        query=query,
        domain=domain,
        complexity=complexity,
        region=region,
        limit=max(1, min(10, int(limit))),
    )
    return [
        {
            "blueprint_id": m["blueprint_id"],
            "title": m["title"],
            "domain": m["domain"],
            "complexity": m["complexity"],
            "region": m["region"],
            "relevance_score": float(m.get("relevance_score", 0.75)),
            "typical_duration_weeks": int(m["typical_duration_weeks"]),
            "typical_budget_usd": float(m["typical_budget_usd"]),
            "key_architecture": list(m.get("key_architecture", [])),
            "lessons_learned": str(m.get("lessons_learned", "")),
        }
        for m in matches
    ]
