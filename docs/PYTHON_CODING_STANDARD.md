# ScopePilot AI — Python Enterprise Coding Standard (Adapted from Clean Architecture / ASP.NET Conventions)

This document defines the Python & Angular engineering standards enforced across **ScopePilot AI**, translating enterprise layered architecture principles (Controller → Service → Repository → DTO, RBAC policies, structured error envelopes, deterministic domain math, and automated quality gates) into idiomatic **Python 3.11+ / FastAPI / Pydantic v2 / SQLAlchemy 2.0** and **Angular 19 Signals**.

---

## 1. Layered Architecture Mapping (ASP.NET → Python FastAPI)

| Enterprise Layer | ASP.NET Core Concept | ScopePilot Python Implementation |
|---|---|---|
| **API / Presentation** | Thin `[ApiController]` | `backend/app/api/routes_*.py` — thin `APIRouter` endpoints using `Depends(...)` for DB sessions and RBAC principals; zero inline business math or SQL. |
| **DTOs / Contracts** | `ViewModels` / `DTOs` + FluentValidation | `backend/app/schemas/proposal.py` — strict Pydantic v2 models (`ConfigDict`, explicit `Literal` enums, numeric bounds `ge`/`le`, string `min_length`/`max_length`). |
| **Application Services** | `IService` / Application Handlers | `backend/app/services/*`, `backend/app/agents/*`, `mcp_server/tools/*` — pure async orchestration, deterministic financial/feasibility MCP tools, PDF/Excel exporters. |
| **Auth & RBAC** | `[Authorize(Roles = "Admin")]` | `backend/app/auth.py` — `require_user`, `require_roles("admin", "consultant")`, `require_admin` FastAPI dependencies verifying Firebase RS256 ID tokens (`Authorization: Bearer <token>`). |
| **Persistence / ORM** | EF Core `DbContext` + Entities | `backend/app/db/models.py` & `session.py` — SQLAlchemy 2.0 `Mapped[...]` async ORM models (`AsyncSessionLocal`, `pool_pre_ping=True`) + Firestore persistence for cloud sessions/proposals. |
| **Global Error Handling** | Exception Middleware | `backend/app/main.py` — centralized `@app.exception_handler(...)` returning structured JSON envelopes (`{"error": "...", "detail": "..."}`). |
| **Configuration** | `IOptions<T>` + `appsettings.json` | `backend/app/config.py` — cached Pydantic `BaseSettings` (`@lru_cache def get_settings()`) loading typed `.env` variables with safe defaults. |

---

## 2. Python Engineering Rules

1. **Strict Typing Everywhere:** Use `from __future__ import annotations`, full parameter/return type hints on all functions, and `Literal` / `TypedDict` / Pydantic v2 models instead of untyped dicts at API boundaries.
2. **Zero Hallucinated Domain Math:** LLMs synthesize qualitative consulting narratives only; all budgets, regional rate cards, cloud OpEx, ROI %, payback months, sensitivity curves, and 5-pillar weighted scores MUST execute deterministically through `mcp_server/tools/`.
3. **Least-Privilege RBAC & Zero Hardcoded Secrets:**
   - Verify bearer tokens cryptographically (never trust client-supplied role headers or unverified JWT payloads).
   - Never log, persist, or echo API keys (`X-LLM-API-Key` stays strictly in `contextvars` memory for the request lifetime).
4. **Idempotent Seeding & Graceful Degradation:** Database migrations/seeding (`app/db/seed.py`) must be safe to run repeatedly; external dependencies (Qdrant, remote FastMCP) degrade cleanly with transparent `/api/health` reporting.
5. **Automated Quality Gates (CI):**
   - `ruff check --config ruff.toml backend mcp_server ml_training` must pass with **0 errors**.
   - `pytest backend/tests -v` must verify deterministic MCP math, RBAC guards, SSE streaming, and PDF/XLSX exports.

---

## 3. Angular 19 Frontend Rules

1. **Standalone + Signals Only:** No `NgModules`. State lives in Signals (`signal`, `computed`, `effect`) inside injectable services (`ApiService`, `AuthService`, `ThemeService`).
2. **Strict TypeScript & Template Checking:** `strict: true` and `strictTemplates: true`; mirror backend Pydantic DTOs 1:1 in `src/app/models/proposal.model.ts`.
3. **Mobile-First Responsive Design:** Use `100dvh` layouts, accessible touch targets (`>= 40px`), dark/light theme CSS variables/classes, and responsive chart legends (`bottom` on narrow screens).
