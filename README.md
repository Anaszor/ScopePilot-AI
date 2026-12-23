# ScopePilot AI — Multi-Agent Advisory, Feasibility Study & Project Estimation Platform

**ScopePilot AI** acts as an autonomous senior consulting team (*Solution Architect + Business Analyst + Financial Modeler + Risk Officer*). A client arrives with a rough idea, completes a fast interactive discovery interview with clickable quick-reply chips, and receives a board-ready executive advisory study: **3 delivery options**, **Build vs. Buy vs. Hybrid comparison**, a **5-pillar scored feasibility study (`Go` / `Conditional Go` / `No-Go`)**, **deterministic ROI & What-If sensitivity analysis**, **Quick Wins**, **Gap Analysis**, and **PDF / Excel (`.xlsx`) exports**.

> **Zero Hallucinated Math:** All CapEx labor budgets, cloud OpEx, 3-Year TCO, ROI %, payback months, sensitivity curves, and 5-pillar weighted scores are computed **deterministically** by Python/SQL tools exposed over a standalone **FastMCP** server.

---

## System Architecture

```mermaid
flowchart TB
    UI[Angular 19 Standalone + Signals + Tailwind + Chart.js]
    API[FastAPI Backend + SSE Stream]
    LG[LangGraph 6-Agent StateGraph]
    ROUTER[Hybrid LLM Router: OpenAI / Gemini / Anthropic / Ollama / DEMO_MODE]
    LORA[Optional PyTorch PEFT LoRA Pre-Classifier]
    MCP[Standalone FastMCP Server]
    QDR[(Qdrant Hybrid Search: Dense + BM25 Sparse)]
    PG[(PostgreSQL 16 + SQLAlchemy 2.0 Async)]
    EXP[ReportLab PDF + OpenPyXL 7-Sheet Excel]

    UI -- "POST /api/chat (SSE) & What-If Sliders" --> API
    API --> LG
    LG --> ROUTER
    LG --> LORA
    LG -- "Deterministic Tool Calls" --> MCP
    MCP --> QDR
    MCP --> PG
    API --> PG
    API --> EXP
```

### Multi-Agent LangGraph Flow (with Critic Retry Loop)

```mermaid
flowchart LR
    START((Start)) --> INT[1. Interviewer Agent]
    INT -- "Criteria Incomplete" --> CLARIFY([Return 3-5 Quick-Reply Questions])
    INT -- "Context Ready / Generate Now" --> ARCH[2. Architect Agent + Qdrant Hybrid RAG]
    ARCH --> EST[3. Estimator Agent + MCP SQL Budgets]
    EST --> FEAS[4. Feasibility Agent + MCP ROI/Sensitivity/5-Pillar]
    FEAS --> RISK[5. Risk & Gap Agent + Quick Wins]
    RISK --> CRIT[6. Critic QA Agent]
    CRIT -- "Defect Found (max 2 retries)" --> EST
    CRIT -- "Audit Passed" --> DONE([Persisted ProposalReport + PDF/XLSX])
```

---

## Quickstart

### Option 1: Docker Compose (Full Production Stack — Zero API Keys Needed)
`DEMO_MODE=true` is enabled by default so the entire stack (PostgreSQL 16, Qdrant, FastMCP server, FastAPI backend, and Angular Nginx UI) runs end-to-end immediately:

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up --build
```

- **Angular Executive Dashboard:** `http://localhost:8080`
- **FastAPI OpenAPI Docs:** `http://localhost:8000/docs`
- **Standalone FastMCP Server Health:** `http://localhost:8001/health`
- **Qdrant Dashboard:** `http://localhost:6333/dashboard`

### Option 2: Local Development (Backend + Angular)

**Backend:**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DEMO_MODE=true
export DATABASE_URL="sqlite+aiosqlite:///./scopepilot.db"
uvicorn app.main:app --reload --port 8000
```

**Standalone FastMCP Server (Optional Separate Terminal):**
```bash
python mcp_server/server.py --transport http --port 8001
# Or pure MCP stdio transport for Claude Desktop / MCP clients:
python mcp_server/server.py --transport stdio
```

**Frontend (Angular 19):**
```bash
cd frontend
npm install
npm start
# Serves http://localhost:4200 with proxy to http://localhost:8000/api
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Verifies Database, Qdrant, FastMCP, active LLM provider, and embedding backend |
| `POST` | `/api/chat` | SSE stream (`session`, `trace`, `clarification`, `proposal`, `done`, `error`) driving the 6-agent LangGraph pipeline |
| `GET` | `/api/sessions` | Lists recent advisory sessions |
| `GET` | `/api/sessions/{session_id}` | Returns session messages, discovery state, and latest generated proposal |
| `GET` | `/api/proposals` | Lists all persisted executive proposals |
| `GET` | `/api/proposals/{proposal_id}` | Fetches full `ProposalReport` JSON |
| `POST` | `/api/proposals/{proposal_id}/sensitivity` | Recalculates deterministic What-If ROI, payback, and 36-month cashflow curve via MCP |
| `GET` | `/api/proposals/{proposal_id}/export?format=pdf\|xlsx\|json` | Downloads Executive PDF, 7-sheet Excel workbook, or JSON |

---

## Standalone FastMCP Tool Catalog (`mcp_server/server.py`)

1. `search_past_projects` — Hybrid Qdrant search (dense embeddings + BM25 sparse RRF) with `domain`, `complexity`, and `region` metadata filters.
2. `calculate_budget_sql` — Deterministic regional role rate-card CapEx, contingency, support OpEx, and 3-Year TCO calculation.
3. `estimate_cloud_cost` — Deterministic cloud infrastructure monthly/annual OpEx across MVP, Balanced, and Enterprise tiers.
4. `calculate_roi_and_breakeven` — Deterministic 3-Year TCO, Net 3-Year Value, ROI %, Break-Even payback months, NPV, IRR, and 36-month cashflow curve.
5. `run_sensitivity_analysis` — Best Case, Base Case, Worst Case, and live Custom What-If stress testing.
6. `score_feasibility_matrix` — Weighted 5-pillar scoring (Financial 25%, Technical 20%, Schedule 20%, Legal & Compliance 20%, Operational 15%) and deterministic `Go` / `Conditional Go` / `No-Go` verdict.
7. `trigger_proposal_export` — Export payload validation and metadata preparation.

---

## PyTorch + PEFT (LoRA) Domain & Complexity Pre-Classifier (`ml_training/`)

```bash
# 1. Generate 600 stratified synthetic project briefs
python ml_training/dataset/generate_dataset.py --count 600

# 2. Fine-tune dual-head LoRA classifier (DistilBERT or DeBERTa-v3-small)
python ml_training/train_lora.py --model-name distilbert-base-uncased --epochs 4

# 3. Compare Accuracy & Macro-F1 against zero-shot baseline
python ml_training/evaluate.py
```

---

## Testing, Linting & Ragas Evaluation

```bash
# Ruff lint check
ruff check backend mcp_server ml_training

# Unit tests (MCP math) + async FastAPI integration tests (SSE + exports)
pytest backend/tests -v

# Ragas faithfulness & context precision evaluation
python backend/tests/eval_ragas.py
```

---

## Oracle Cloud Infrastructure (OCI) Deployment

See [`infra/oci_deploy.md`](infra/oci_deploy.md) for the complete production deployment runbook covering **OCI Container Instances**, **OKE**, **OCI Database with PostgreSQL**, **OCI Object Storage**, and **OCI Vault**.
