# ScopePilot AI — Multi-Agent Advisory, Feasibility Study & Project Estimation Platform

[![Live App](https://img.shields.io/badge/Live%20App-scopepilot--studio.cloud.run-047857?style=for-the-badge)](https://scopepilot-studio.cloud.run)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/)
[![Angular](https://img.shields.io/badge/Angular-19%20Standalone-DD0031?style=for-the-badge&logo=angular&logoColor=white)](frontend/)
[![LangGraph](https://img.shields.io/badge/LangGraph-6%20Agents-111827?style=for-the-badge)](backend/app/agents/)
[![FastMCP](https://img.shields.io/badge/FastMCP-7%20Tools-0F766E?style=for-the-badge)](mcp_server/)

**ScopePilot AI** acts as an autonomous senior consulting team (*Solution Architect + Business Analyst + Financial Modeler + Risk Officer*). Describe any software, AI, or digital-transformation idea in plain language, refine constraints in an open-ended consulting conversation, and receive a board-ready executive study with:

- **3 Selectable Delivery Options** (`MVP`, `Balanced`, `Enterprise`) + **Build vs. Buy vs. Hybrid** comparison
- **Honest 5-Pillar Feasibility Verdict** (`Go`, `Conditional Go`, or **`No-Go`** when budget, timeline, or ROI fail)
- **Deterministic Financial Math** (Regional SQL Rate Cards, CapEx, Cloud OpEx, 3-Year TCO, ROI %, Break-Even Payback, Live What-If Sliders — *the LLM never invents numbers*)
- **Proactive Advisory Additions** (1–2 Week Quick Wins, Blind-Spot Gap Analysis, Cost Optimizations, Risks & Mitigations, and *"What must be changed to be feasible?"* remediation plans)
- **1,200-Row Ground-Truth Feasibility Dataset** (`450 Go` · `402 Conditional Go` · `348 No-Go`) downloadable in CSV & JSONL
- **Board-Ready Exports & Cloud Sync** (Executive PDF Report, 7-Sheet Excel `.xlsx`, JSON, Firebase Auth RBAC & Firestore persistence)

> **Try it live right now:** **[https://scopepilot-studio.cloud.run](https://scopepilot-studio.cloud.run)** *(no installation or API key required — optionally connect your own Gemini, OpenAI, or Claude key inside the app).*

---

## End-to-End Workflow

### 1. User Journey Through the Live App

```mermaid
flowchart LR
    A["1. Open Live URL<br/>scopepilot-studio.cloud.run"] --> B{"Sign In or Guest"}
    B -- "Google Sign-In (RBAC)" --> C["Workspace + Firestore Sync<br/>Admin / Consultant / Client"]
    B -- "Explore as Guest" --> C
    C --> D["2. Open-Ended Chat<br/>Describe Idea or Pick Example"]
    D --> E{"Scope Complete?"}
    E -- "Needs Context" --> F["Domain-Tailored Open Questions<br/>Type Freely or Insert Examples"]
    F --> D
    E -- "Ready / Generate Now" --> G["3. 6-Agent LangGraph Pipeline<br/>Live SSE Trace"]
    G --> H["4. Interactive Proposal Dashboard<br/>Go / Conditional Go / No-Go"]
    H --> I["5. Follow-Up, What-If & Exports<br/>Ask How to Fix No-Go · Re-Ask · PDF / XLSX"]
```

### 2. Multi-Agent LangGraph Orchestration (with Critic Retry Loop)

```mermaid
flowchart LR
    START((User Message)) --> INT["1. Interviewer & Advisor<br/>Open Q&A · Discovery · Re-Ask"]
    INT -- "Needs Clarification" --> CLARIFY(["Return Domain-Tailored Questions"])
    INT -- "Follow-Up / Fix No-Go" --> REPLY(["Grounded Advisory Reply"])
    INT -- "Ready / Constraint Update" --> ARCH["2. Architect Agent<br/>LoRA/Heuristic + Qdrant Hybrid RAG"]
    ARCH --> EST["3. Estimator Agent<br/>MCP SQL Budgets & Cloud OpEx"]
    EST --> FEAS["4. Feasibility Agent<br/>MCP ROI, Sensitivity & 5-Pillar Score"]
    FEAS --> RISK["5. Risk & Gap Agent<br/>Quick Wins, Gaps, Assumptions, Risks"]
    RISK --> CRIT["6. Critic QA Agent<br/>Math & Consistency Audit"]
    CRIT -- "Defect Found (max 2 retries)" --> EST
    CRIT -- "Audit Passed" --> DONE(["Persisted Proposal + PDF / XLSX / Firestore"])
```

---

## Walkthrough: How to Use ScopePilot AI Online

Follow these 6 steps at **[https://scopepilot-studio.cloud.run](https://scopepilot-studio.cloud.run)**:

### Step 1 — Sign In (RBAC) or Enter as Guest
Open the live URL to land on the dedicated **Executive Login Page**:
- Click **Continue with Google** to sign in via Firebase Auth (`Admin`, `Consultant`, and `Client` roles backed by Cloud Firestore security rules, unlocking permanent cloud proposal history and the Admin Rate-Card Console).
- Or click **Explore Workspace as Guest** to start scoping immediately without signing in.

![ScopePilot AI Login Page](docs/screenshots/01-login-page.png)

---

### Step 2 — Start an Open-Ended Scoping Conversation
You arrive at the split-screen workspace (**Conversation** on the left, **Proposal Studio** on the right):
- **Type freely** in the composer in your own words (e.g., *"We want a clinic booking platform for 8 clinics in Jordan with a $120k budget"*), or click any **Example** prompt—including the **`No-Go Test`** (*Enterprise ERP on $15k in 3 Weeks*).
- Optionally switch **Currency** (`USD`, `JOD`, `SAR`, `AED`, `EUR`), toggle **Light / Dark** sub-theme, pick a **Region** rate card, or click **Connect AI** to attach your own **Google Gemini**, **OpenAI**, or **Anthropic Claude** key (kept only in your browser and passed over HTTPS headers).
- Click **Run Sample Warehouse Study →** on the right for an instant one-click walkthrough.

![ScopePilot AI Split-Screen Workspace](docs/screenshots/02-workspace-home.png)

---

### Step 3 — Inspect the Proposal, Select Options & Challenge Constraints
As the 6 LangGraph agents execute, watch every tool call stream live in the collapsible **Agent Trace** drawer on the left:
- Review the **Executive Verdict Banner** (`Go`, `Conditional Go`, or `No-Go`), overall score, and active strategy.
- Click any **Delivery Option** card (**MVP**, **Balanced**, **Enterprise**) to update the top KPI cards immediately, or click **Budget →** to inspect its full labor and cloud cost breakdown.
- Scroll down to select between **Build**, **Buy**, and **Hybrid** cards and review matched **Qdrant Hybrid RAG** reference blueprints.
- **Keep conversing naturally on the left:**
  - Ask *"What must be changed to be feasible?"* on a `No-Go` study to get exact break-even ROI, budget, and timeline targets.
  - Type tighter numbers (e.g., *"What if my budget is $20,000 and deadline is 3 weeks?"*) to recalculate live.
  - Click **Re-Ask** (or type *"new project"*) anytime to reset discovery inside the same chat.

![Executive Proposal Overview & Selectable Delivery Options](docs/screenshots/03-proposal-overview.png)

---

### Step 4 — Evaluate the 5-Pillar Feasibility Matrix
Switch to the **5-Pillar Feasibility** tab to inspect deterministic scoring across all five consulting pillars:
- **Financial (25%)**, **Technical (20%)**, **Schedule (20%)**, **Legal & Compliance (20%)**, and **Operational (15%)**.
- Interactive **Radar Chart** and **Weighted Contribution Bar Chart** automatically adapt to Light/Dark mode.
- Review **Verdict Conditions for Success** and individual pillar summaries, key factors, and mitigation focus.

![5-Pillar Feasibility Radar and Weighted Score Charts](docs/screenshots/04-feasibility-charts.png)

---

### Step 5 — Stress-Test Budget, ROI & What-If Scenarios (and Export)
Switch to the **Budget, ROI & What-If** tab (and **Roadmap, Gaps & Risks** tab):
- Toggle between **MVP**, **Balanced**, and **Enterprise** to inspect the **Role CapEx Distribution** doughnut chart, regional SQL rate-card labor table, and monthly **Cloud & Support OpEx**.
- Drag the **Interactive What-If Sliders** (*CapEx Overrun / Savings*, *Launch Delay*, *Annual Benefit Variance*) to recalculate deterministic Best / Base / Worst / Custom ROI and watch the **36-Month Cumulative Cost vs. Benefit Curve** update live via MCP.
- Use the top-right **Export Bar** to **Save to Cloud (Firestore)** or download an **Executive PDF Report**, **7-Sheet Excel Workbook (`.xlsx`)**, or **JSON**.

![Budget, ROI Curve & Interactive What-If Simulator](docs/screenshots/05-budget-roi-whatif.png)

---

### Step 6 — Explore & Download the 1,200-Row Feasibility Dataset
Click **Dataset** in the top navigation bar to open the **ScopePilot Feasibility Dataset Explorer**:
- Filter all **1,200 ground-truth cases** by verdict: **All (1,200)** · **Go (450)** · **Conditional Go (402)** · **No-Go (348)**.
- Click **Run →** on any row to immediately test that exact brief inside ScopePilot's multi-agent pipeline.
- Click **Download CSV** or **Download JSONL** to use the dataset for LoRA fine-tuning, benchmarking, or analytics.

![1,200-Row Consulting Feasibility Dataset Explorer](docs/screenshots/06-dataset-explorer.png)

---

## Honest `Go` / `Conditional Go` / `No-Go` Decision Rules

All scoring executes deterministically in [`mcp_server/tools/feasibility_tools.py`](mcp_server/tools/feasibility_tools.py):

| Verdict | Deterministic Criteria |
|---|---|
| **Go** | Overall score `>= 76/100`, no pillar `< 62/100`, 3-Year ROI `>= 25%`, and no fatal budget/timeline blocker |
| **Conditional Go** | Overall score `>= 56/100`, no pillar `< 42/100`, positive ROI, and manageable scope/integration conditions |
| **No-Go (Not Feasible)** | Triggered automatically if **3-Year ROI `< 0%`**, CapEx exceeds **2× stated budget**, requested deadline is **< 45%** of the engineering baseline, or any pillar drops **< 38/100** |

---

## System Architecture

```mermaid
flowchart TB
    UI["Angular 19 Standalone + Signals + Tailwind + Chart.js"]
    FB["Firebase Auth (Google RBAC) + Cloud Firestore"]
    API["FastAPI Backend + SSE Streaming"]
    LG["LangGraph 6-Agent StateGraph"]
    ROUTER["Hybrid LLM Router<br/>Gemini / OpenAI / Anthropic / Ollama / Built-In"]
    LORA["PyTorch PEFT LoRA Classifier + 1,200-Row Dataset"]
    MCP["Standalone FastMCP Server (7 Deterministic Tools)"]
    QDR[("Qdrant Hybrid Search<br/>Dense + BM25 Sparse")]
    PG[("PostgreSQL 16 / SQLite Async<br/>Sessions · Rate Cards · Cloud Tiers")]
    EXP["ReportLab PDF + OpenPyXL 7-Sheet Excel"]

    UI -- "Google Sign-In & Cloud Save" --> FB
    UI -- "POST /api/chat (SSE) · What-If · Dataset API" --> API
    API --> LG
    LG --> ROUTER
    LG --> LORA
    LG -- "Deterministic Tool Calls" --> MCP
    MCP --> QDR
    MCP --> PG
    API --> PG
    API --> EXP
```

---

## Local Quickstart

### Option 1: Docker Compose (Full Stack — Zero API Keys Needed)
`DEMO_MODE=true` is enabled by default so PostgreSQL 16 (host port `5433` to avoid local `5432` conflicts), Qdrant, FastMCP, FastAPI, and Angular Nginx run end-to-end immediately:

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up --build
```

- **Angular Dashboard:** `http://localhost:8080`
- **FastAPI OpenAPI Docs:** `http://localhost:8000/docs`
- **Standalone FastMCP Health:** `http://localhost:8001/health`
- **Qdrant Dashboard:** `http://localhost:6333/dashboard`

### Option 2: Local Development (Python + Angular)

**Backend:**
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e "./backend[dev]"
export DEMO_MODE=true
export DATABASE_URL="sqlite+aiosqlite:///./scopepilot.db"
uvicorn app.main:app --app-dir backend --reload --port 8000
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
# Serves http://localhost:4200 with proxy to http://127.0.0.1:8000/api
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Checks Database, Qdrant, FastMCP, active LLM provider, and embedding backend |
| `POST` | `/api/chat` | SSE stream (`session`, `trace`, `message`, `clarification`, `proposal`, `done`, `error`) driving the 6-agent LangGraph pipeline |
| `POST` | `/api/llm/test` | Validates user-provided Gemini, OpenAI, Anthropic, or Ollama credentials over HTTPS headers |
| `GET` | `/api/sessions` | Lists caller-owned advisory sessions (IDOR-isolated; Admins see all) |
| `GET` / `DELETE` | `/api/sessions/{session_id}` | Reads or deletes a caller-owned session, messages, and latest proposal |
| `GET` | `/api/proposals` | Lists caller-owned persisted executive proposals |
| `GET` / `DELETE` | `/api/proposals/{proposal_id}` | Fetches or deletes a caller-owned `ProposalReport` |
| `POST` | `/api/proposals/{proposal_id}/sensitivity` | Recalculates deterministic What-If ROI, payback, and 36-month cashflow curve via MCP |
| `GET` | `/api/proposals/{proposal_id}/export?format=pdf\|xlsx\|json` | Downloads Executive PDF, 7-sheet Excel workbook, or JSON (ownership verified) |
| `GET` | `/api/dataset/catalog` | Returns the machine-readable manifest of all **3,199 bundled records**, DOIs, citations & external resources |
| `GET` | `/api/dataset/benchmarks?dataset=effort\|requirements` | Queries **1,030 real PROMISE/SEACRAFT historical projects** and **969 PROMISE_exp requirements** |
| `GET` | `/api/dataset/summary` | Returns 1,200-row feasibility dataset distribution & filtered samples (`?verdict=No-Go&domain=...`) |
| `GET` | `/api/dataset/download?dataset=feasibility\|effort\|requirements&format=csv\|jsonl` | Downloads any bundled dataset (feasibility, real effort benchmarks, or real requirements) as CSV or JSONL |
| `GET` / `PUT` | `/api/settings/defaults`, `/api/admin/*`, `/api/admin/audit-log` | Workspace defaults, RBAC user roles, SQL rate-card editor, and live Security Audit Log (Admin only) |

---

## Standalone FastMCP Tool Catalog (`mcp_server/server.py`)

1. `search_past_projects` — Hybrid Qdrant search (dense embeddings + BM25 sparse RRF) filtered by `domain`, `complexity`, and `region`.
2. `calculate_budget_sql` — Deterministic regional role rate-card CapEx, contingency, support OpEx, and 3-Year TCO calculation.
3. `estimate_cloud_cost` — Deterministic monthly/annual cloud OpEx across MVP, Balanced, and Enterprise tiers.
4. `calculate_roi_and_breakeven` — Deterministic 3-Year TCO, Net 3-Year Value, ROI %, Break-Even payback months, NPV, IRR, and 36-month cashflow curve.
5. `run_sensitivity_analysis` — Best Case, Base Case, Worst Case, and Custom What-If stress testing.
6. `score_feasibility_matrix` — Weighted 5-pillar scoring and deterministic `Go` / `Conditional Go` / `No-Go` verdict.
7. `trigger_proposal_export` — Export payload validation and metadata preparation.

---

## Empirical Benchmarks, Evidence & PyTorch LoRA (`docs/DATASETS_AND_EVIDENCE.md` & `ml_training/`)

ScopePilot AI ships with **3,199 verified benchmark records** backed by **10 peer-reviewed open-access PROMISE / SEACRAFT research datasets** plus a **1,200-row deterministic feasibility suite**. See [**`docs/DATASETS_AND_EVIDENCE.md`**](docs/DATASETS_AND_EVIDENCE.md) for full academic DOIs, statistical summaries, licenses, and external Kaggle / Stack Overflow Developer Survey resources.

| Bundled Corpus | Records | Provenance |
|---|---|---|
| **Empirical Software Effort Benchmarks** (`China` 499 · `Kitchenham/CSC` 145 · `NASA93` 93 · `Desharnais` 81 · `COCOMO81` 63 · `Maxwell` 62 · `Miyazaki94` 48 · `Albrecht` 24 · `Kemerer` 15) | **1,030** | Real Peer-Reviewed Research Data (Zenodo DOIs & PROMISE) |
| **Software Requirements & NFR Corpus** (`PROMISE_exp`: 444 Functional + 525 Non-Functional across 11 NFR classes) | **969** | Real Peer-Reviewed Research Data (SBES 2019 · CC BY-SA 3.0) |
| **ScopePilot Feasibility Scenarios** (`450 Go` · `402 Conditional Go` · `348 No-Go`) | **1,200** | Deterministic Engine Synthetic Corpus |

```bash
# 1. Re-run empirical PROMISE/SEACRAFT benchmark ingestion (produces CSV, JSONL & dataset_catalog.json)
python ml_training/dataset/ingest_benchmarks.py

# 2. Optional: Import locally downloaded Kaggle Risk or Stack Overflow Survey CSVs
python ml_training/dataset/ingest_benchmarks.py --import-kaggle-csv /path/to/file.csv --kind risk

# 3. Regenerate 1,200 stratified Go / Conditional Go / No-Go records (CSV + JSONL)
python ml_training/dataset/generate_dataset.py --count 1200

# 4. Fine-tune dual-head LoRA classifier (DistilBERT or DeBERTa-v3-small) & evaluate
python ml_training/train_lora.py --model-name distilbert-base-uncased --epochs 4
python ml_training/evaluate.py
```

---

## Testing, Linting & Evaluation

```bash
# Ruff lint check
ruff check --config ruff.toml backend mcp_server ml_training

# Unit tests (MCP math) + async FastAPI integration tests (SSE, No-Go, re-ask, RBAC, dataset & exports)
pytest backend/tests -v

# Angular typecheck & production build
cd frontend && npm run typecheck && npm run build

# Ragas faithfulness & context precision evaluation
python backend/tests/eval_ragas.py
```

---

## Cloud Deployment & Engineering Standards

- **Live Deployment:** Hosted on **Google Cloud Run** (`europe-west2`) with **Firebase Authentication** and **Cloud Firestore** (`firestore.rules` audited).
- **Oracle Cloud Infrastructure (OCI):** See [`infra/oci_deploy.md`](infra/oci_deploy.md) for the complete OCI deployment guide (Container Instances, OKE, PostgreSQL, Object Storage, and OCI Vault).
- **Python Coding Standards:** See [`docs/PYTHON_CODING_STANDARD.md`](docs/PYTHON_CODING_STANDARD.md).
