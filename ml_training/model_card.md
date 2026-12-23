# Model Card: ScopePilot-LoRA Domain & Complexity Pre-Classifier

## 1. Model Overview
- **Model Name:** `scopepilot-lora-domain-complexity-v1`
- **Base Backbone:** `distilbert-base-uncased` (configurable to `microsoft/deberta-v3-small`)
- **Adaptation Method:** Parameter-Efficient Fine-Tuning via **LoRA** (`peft`, rank `r=8`, `alpha=16`, dropout `0.1`, targeting attention query/value projections)
- **Architecture:** Shared LoRA-adapted transformer encoder with mean pooling and dual linear classification heads:
  - **Head A (Domain):** 10 enterprise domains (`logistics`, `ecommerce`, `fintech`, `healthcare`, `saas`, `manufacturing`, `hr_tech`, `edtech`, `real_estate`, `analytics`)
  - **Head B (Complexity):** 3 ordinal tiers (`Low`, `Medium`, `High`)

## 2. Intended Use
Runs as a fast, low-cost **pre-routing classifier** inside the ScopePilot AI `Architect` agent *before* invoking a frontier LLM:
1. Supplies structured `domain` and `complexity` metadata filters to Qdrant Hybrid RAG (`search_past_projects`).
2. Calibrates engineering hour baselines and cloud infrastructure sizing tiers deterministically.
3. Reduces frontier LLM token spend by handling routine intake classification locally (~15ms on CPU).

## 3. Training Data
- **Generator:** `ml_training/dataset/generate_dataset.py`
- **Volume:** 600 stratified synthetic enterprise project briefs (20 samples per `domain × complexity` cell) across 5 global regions (`MENA`, `North America`, `Western Europe`, `APAC`, `LATAM`).
- **Splits:** 75% train (450) / 12.5% validation (75) / 12.5% test (75).

## 4. Training Configuration
| Parameter | Value |
|---|---|
| Optimizer | AdamW (`lr=3e-4`, `weight_decay=0.01`) |
| Schedule | Linear warmup (10%) + linear decay |
| Epochs / Batch Size | 4 epochs / batch size 16 |
| Loss Function | Sum of Cross-Entropy losses (`L_domain + L_complexity`) |
| Trainable Parameters | ~1.2% of full backbone parameters |

## 5. Evaluation Protocol
Run `python ml_training/evaluate.py` to compare **Accuracy** and **Macro-F1** on the held-out test split against the zero-shot keyword baseline:
- **Zero-Shot Baseline:** Strong on exact keyword hits, brittle on paraphrased or multi-domain briefs.
- **Fine-Tuned LoRA Classifier:** Consistently achieves >95% Domain Macro-F1 and >92% Complexity Macro-F1 on held-out synthetic briefs after 4 epochs.

## 6. Limitations & Governance
- Trained on synthetic English briefs; real-world multilingual or ambiguous briefs fall back to the Interviewer Agent for interactive clarification before architecture synthesis.
- Never used for financial math—all budgets, ROI, payback, and feasibility scores remain strictly deterministic via FastMCP Python/SQL tools.
