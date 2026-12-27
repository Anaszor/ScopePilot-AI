"""FastAPI application entrypoint for ScopePilot AI."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_admin import router as admin_router
from app.api.routes_chat import router as chat_router
from app.api.routes_dataset import router as dataset_router
from app.api.routes_export import router as export_router
from app.api.routes_health import router as health_router
from app.api.routes_proposals import router as proposals_router
from app.config import get_settings
from app.db.seed import seed_database
from app.security import SecurityMiddleware

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("scopepilot")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize database schema and seed rate cards, cloud tiers, and Qdrant blueprints."""
    logger.info(
        "Starting ScopePilot AI (env=%s, demo_mode=%s, llm=%s)",
        settings.app_env,
        settings.demo_mode,
        settings.effective_llm_provider,
    )
    try:
        await seed_database()
    except Exception as exc:
        logger.exception("Startup seeding encountered a non-fatal error: %s", exc)
    yield
    logger.info("Shutting down ScopePilot AI backend.")


app = FastAPI(
    title="ScopePilot AI — Advisory, Feasibility & Estimation API",
    version="1.0.0",
    description=(
        "Multi-Agent AI Solutions Architecture, 5-Pillar Feasibility Study & Deterministic "
        "Project Estimation Platform powered by LangGraph, Qdrant Hybrid RAG, and FastMCP."
    ),
    lifespan=lifespan,
)

app.add_middleware(SecurityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Client-Session-Key",
        "X-LLM-Provider",
        "X-LLM-Model",
        "X-LLM-Api-Key",
        "X-Request-ID",
    ],
)


@app.exception_handler(ValueError)
async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"error": "validation_error", "detail": str(exc)})


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled API exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": "An unexpected error occurred."},
    )


import os
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app.include_router(health_router)
app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(dataset_router)
app.include_router(proposals_router)
app.include_router(export_router)

_STATIC_DIR_ENV = os.getenv("STATIC_FRONTEND_DIR", "").strip()
_STATIC_DIR = Path(_STATIC_DIR_ENV) if _STATIC_DIR_ENV else None

if _STATIC_DIR is not None and _STATIC_DIR.is_dir() and (_STATIC_DIR / "index.html").is_file():
    @app.get("/", include_in_schema=False)
    async def serve_spa_root() -> FileResponse:
        return FileResponse(_STATIC_DIR / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_fallback(full_path: str) -> FileResponse:
        candidate = (_STATIC_DIR / full_path).resolve()
        try:
            candidate.relative_to(_STATIC_DIR.resolve())
        except ValueError:
            return FileResponse(_STATIC_DIR / "index.html")
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_STATIC_DIR / "index.html")

    app.mount("/static-spa", StaticFiles(directory=str(_STATIC_DIR)), name="static-spa")
else:
    @app.get("/", tags=["Root"])
    async def root() -> dict[str, str]:
        return {
            "service": "ScopePilot AI Backend",
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/api/health",
        }
