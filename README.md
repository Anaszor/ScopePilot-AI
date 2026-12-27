# ScopePilot AI — Multi-Agent Advisory, Feasibility Study & Project Estimation Platform

[![Live App](https://img.shields.io/badge/Live%20App-scopepilot--studio.cloud.run-047857?style=for-the-badge)](https://scopepilot-studio.cloud.run)
[![Datasets](https://img.shields.io/badge/Empirical%20Datasets-17%20Sources%20%C2%B7%2011%2C427%20Rows-059669?style=for-the-badge)](docs/DATASETS_AND_EVIDENCE.md)
[![CI](https://github.com/Anaszor/ScopePilot-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/Anaszor/ScopePilot-AI/actions/workflows/ci.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/)
[![Angular](https://img.shields.io/badge/Angular-19%20Standalone-DD0031?style=for-the-badge&logo=angular&logoColor=white)](frontend/)
[![LangGraph](https://img.shields.io/badge/LangGraph-6%20Agents-111827?style=for-the-badge)](backend/app/agents/)
[![FastMCP](https://img.shields.io/badge/FastMCP-7%20Tools-0F766E?style=for-the-badge)](mcp_server/)

**ScopePilot AI** acts as an autonomous senior consulting team (*Solution Architect + Business Analyst + Financial Modeler + Risk Officer*). Describe any software, AI, or digital-transformation idea in plain language, refine constraints in an open-ended consulting conversation, and receive a board-ready executive study with:

- **3 Selectable Delivery Options** (`MVP`, `Balanced`, `Enterprise`) + **Build vs. Buy vs. Hybrid** comparison
- **Honest 5-Pillar Feasibility Verdict** (`Go`, `Conditional Go`, or **`No-Go`** when budget, timeline, or ROI fail)
- **Deterministic Financial Math** (Regional SQL Rate Cards, CapEx, Cloud OpEx, 3-Year TCO, ROI %, Break-Even Payback, Live What-If Sliders — *the LLM never invents numbers*)
- **Proactive Advisory Additions** (1–2 Week Quick Wins, Blind-Spot Gap Analysis, Cost Optimizations, Risks & Mitigations, and *"What must be changed to be feasible?"* remediation plans)
- **17 Real Open-Access Empirical Datasets + Evidence Registry** (**11,427 normalized benchmark records** backed by **65,000+ raw rows**: 9 PROMISE/SEACRAFT effort suites · 3 Kaggle risk/feasibility suites · Stack Overflow 2026 Survey + Kaggle 22.7k salaries · PROMISE_exp + Kaggle requirements · 1,200 deterministic Go/No-Go cases — see [**`docs/DATASETS_AND_EVIDENCE.md`**](docs/DATASETS_AND_EVIDENCE.md))
- **Enterprise Ownership & API Security** (IDOR-isolated sessions/proposals, Firebase Auth RBAC, OWASP headers, sliding-window rate limits, live Admin Security Audit Log)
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

### Step 6 — Explore & Download All 17 Empirical Datasets (6-Tab Explorer)
Click **Dataset** in the top navigation bar to open the **Empirical Benchmarks & Dataset Explorer (11,427 Normalized Records)**:
- **PROMISE Effort (1,030):** Browse 9 peer-reviewed historical IT project datasets (`China`, `Kitchenham/CSC`, `NASA93`, `Desharnais`, `COCOMO81`, `Maxwell`, `Miyazaki94`, `Albrecht`, `Kemerer`) with Zenodo DOIs and MENA/NA cost benchmarks.
- **Kaggle Risk (7,745):** Explore real project delivery risk & cost-feasibility evaluations across 3 bundled Kaggle suites (`ai_pm_delivery_risk`, `pm_risk_raw`, `eng_cost_feasibility`).
- **SO 2026 Rates (83):** Inspect empirical compensation & consulting hourly rates across 6 global regions (`MENA`, `North America`, `Western Europe`, `APAC`, `LATAM`, `Global`) derived from **30,903 Stack Overflow 2026 respondents** + **22,770 Kaggle salaries**.
- **Requirements (1,369):** Filter real Functional & Non-Functional requirements (`Security`, `Performance`, `Legal`, `Usability`, `Availability`, etc.) from `PROMISE_exp` & Kaggle.
- **Feasibility (1,200):** Filter **Go (450)** · **Conditional Go (402)** · **No-Go (348)** scenarios and click **Run →** on any row to test it live in chat.
- **Sources & DOIs:** Direct academic citations, licenses, Zenodo DOIs, and Kaggle links — with one-click **CSV / JSONL** downloads on every tab.

![Empirical Benchmarks & Feasibility Dataset Explorer](docs/screenshots/06-dataset-explorer.png)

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
| `GET` | `/api/dataset/catalog` | Returns the machine-readable manifest of all **17 empirical sources (11,427 normalized records)**, DOIs & citations |
| `GET` | `/api/dataset/benchmarks?dataset=effort\|risk\|rates\|requirements` | Queries **1,030 PROMISE effort projects**, **7,745 Kaggle risk/feasibility records**, **Stack Overflow 2026 rates**, and **PROMISE_exp requirements** |
| `GET` | `/api/dataset/summary` | Returns 1,200-row feasibility dataset distribution & filtered samples (`?verdict=No-Go&domain=...`) |
| `GET` | `/api/dataset/download?dataset=feasibility\|effort\|risk\|rates\|requirements\|kaggle_salaries\|kaggle_requirements&format=csv\|jsonl` | Downloads any bundled empirical or feasibility dataset as CSV or JSONL |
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

ScopePilot AI ships with **17 real, open-access empirical datasets** bundled directly in [`ml_training/dataset/`](ml_training/dataset/) (**11,427 normalized benchmark records** backed by **65,000+ raw rows**). See [**`docs/DATASETS_AND_EVIDENCE.md`**](docs/DATASETS_AND_EVIDENCE.md) for every academic DOI, Zenodo link, Kaggle link, license, and statistical summary.

| Bundled Corpus | Normalized Rows (Raw) | Provenance & Files |
|---|---:|---|
| **PROMISE / SEACRAFT Effort Benchmarks** (`China` 499 · `Kitchenham/CSC` 145 · `NASA93` 93 · `Desharnais` 81 · `COCOMO81` 63 · `Maxwell` 62 · `Miyazaki94` 48 · `Albrecht` 24 · `Kemerer` 15) | **1,030** *(1,030)* | Peer-Reviewed Research Data (Zenodo DOIs · [`effort_benchmarks.csv`](ml_training/dataset/benchmarks/effort_benchmarks.csv)) |
| **Kaggle Project Delivery Risk & Cost Feasibility** (`ai_pm_delivery_risk` 500 · `pm_risk_raw` 4,000 · `eng_cost_feasibility` 3,245) | **7,745** *(7,745)* | Bundled Kaggle Open Data ([`kaggle_risk_feasibility.csv`](ml_training/dataset/benchmarks/kaggle_risk_feasibility.csv)) |
| **Global Developer Compensation & Consulting Rates** (Stack Overflow 2026 `30,903` respondents / `12,806` salaries + Kaggle `22,770` software salaries) | **83** *(53,673)* | `StackExchange/Survey` 2026 ODbL 1.0 + Kaggle ([`stackoverflow_2026_rate_benchmarks.csv`](ml_training/dataset/benchmarks/stackoverflow_2026_rate_benchmarks.csv) · [`kaggle_salary_role_benchmarks.csv`](ml_training/dataset/benchmarks/kaggle_salary_role_benchmarks.csv)) |
| **Software Requirements & NFR Corpus** (`PROMISE_exp` 969 + Kaggle `goktuggelmis` 400 + raw `iamvaibhav100` 977) | **1,369** *(2,346)* | SBES 2019 CC BY-SA 3.0 + Kaggle ([`software_requirements_promise.csv`](ml_training/dataset/benchmarks/software_requirements_promise.csv) · [`kaggle_requirements_extra.csv`](ml_training/dataset/benchmarks/kaggle_requirements_extra.csv)) |
| **ScopePilot Feasibility Scenarios** (`450 Go` · `402 Conditional Go` · `348 No-Go`) | **1,200** *(1,200)* | Deterministic Engine Suite ([`scopepilot_feasibility_dataset.csv`](ml_training/dataset/scopepilot_feasibility_dataset.csv)) |
| **Total Bundled in GitHub** | **11,427** *(65,994)* | **17 Real Open-Access Sources + 1 Deterministic Suite** |

```bash
# 1. Re-run empirical PROMISE/SEACRAFT, Stack Overflow 2026 & Kaggle benchmark ingestion
python ml_training/dataset/ingest_kaggle.py
python ml_training/dataset/ingest_stackoverflow.py
python ml_training/dataset/ingest_benchmarks.py

# 2. Regenerate 1,200 stratified Go / Conditional Go / No-Go records (CSV + JSONL)
python ml_training/dataset/generate_dataset.py --count 1200

# 3. Fine-tune dual-head LoRA classifier (DistilBERT or DeBERTa-v3-small) & evaluate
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
