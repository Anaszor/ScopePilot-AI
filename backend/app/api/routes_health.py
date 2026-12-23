"""Health check endpoint verifying Database, Qdrant RAG, and FastMCP Server status."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings
from app.db.session import check_db_health
from app.rag.embeddings import get_embedding_provider
from app.rag.qdrant_store import get_blueprint_store
from app.schemas.proposal import ComponentHealth, HealthResponse
from app.services.mcp_client import get_mcp_client

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return live dependency health across DB, Qdrant vector store, and standalone MCP server."""
    settings = get_settings()
    db_ok, db_detail = await check_db_health()
    qdrant_status, qdrant_detail = get_blueprint_store().check_health()
    mcp_status, mcp_detail = await get_mcp_client().check_health()

    components = [
        ComponentHealth(
            name="database",
            status="healthy" if db_ok else "unavailable",
            detail=db_detail,
        ),
        ComponentHealth(
            name="qdrant",
            status=qdrant_status,  # type: ignore[arg-type]
            detail=qdrant_detail,
        ),
        ComponentHealth(
            name="mcp_server",
            status=mcp_status,  # type: ignore[arg-type]
            detail=mcp_detail,
        ),
    ]

    overall = "healthy" if all(c.status == "healthy" for c in components) else "degraded"
    return HealthResponse(
        status=overall,
        demo_mode=settings.demo_mode,
        llm_provider=settings.effective_llm_provider,
        embedding_provider=get_embedding_provider().name,
        components=components,
    )
