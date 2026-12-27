# Datasets, Empirical Evidence & Academic Provenance

ScopePilot AI bundles **17 real, open-access empirical datasets** directly in this repository — **1,030 completed IT projects** (9 PROMISE/SEACRAFT suites), **7,745 real Kaggle project delivery risk & cost-feasibility records** (3 Kaggle suites), **1,369 normalized software requirements** (`969` PROMISE_exp + `400` Kaggle IoT/Enterprise, plus `977` extended raw requirements), and **83 aggregated developer compensation & consulting rate tiers** built from **30,903 Stack Overflow 2026 Developer Survey respondents (12,806 valid salaries)** + **22,770 Kaggle software professional salaries** — alongside **1,200 deterministically evaluated feasibility scenarios** (**11,427 normalized benchmark records** backed by **65,000+ raw empirical rows**).

All unmodified upstream files live under [`ml_training/dataset/external_raw/`](../ml_training/dataset/external_raw/) (including `kaggle/`), and all normalized CSV/JSONL tables live under [`ml_training/dataset/benchmarks/`](../ml_training/dataset/benchmarks/), generated reproducibly by [`ingest_benchmarks.py`](../ml_training/dataset/ingest_benchmarks.py), [`ingest_stackoverflow.py`](../ml_training/dataset/ingest_stackoverflow.py), and [`ingest_kaggle.py`](../ml_training/dataset/ingest_kaggle.py).

---

## 1. Evidence Inventory Summary

| Corpus | Records | Provenance | Files in Repo | API / Download |
| :--- | ---: | :--- | :--- | :--- |
| **Empirical Software Effort Benchmarks** (9 PROMISE / SEACRAFT suites) | **1,030** | Real Peer-Reviewed Research Data (Zenodo DOIs & PROMISE) | [`effort_benchmarks.csv`](../ml_training/dataset/benchmarks/effort_benchmarks.csv) / [`.jsonl`](../ml_training/dataset/benchmarks/effort_benchmarks.jsonl) | `GET /api/dataset/download?dataset=effort&format=csv` |
| **Project Delivery Risk & Cost Feasibility** (3 Kaggle suites: `ai_pm_delivery_risk` 500 · `pm_risk_raw` 4,000 · `eng_cost_feasibility` 3,245) | **7,745** | Real Bundled Kaggle Open Data (`Go` 2,355 · `Conditional Go` 3,789 · `No-Go` 1,601) | [`kaggle_risk_feasibility.csv`](../ml_training/dataset/benchmarks/kaggle_risk_feasibility.csv) / [`.jsonl`](../ml_training/dataset/benchmarks/kaggle_risk_feasibility.jsonl) | `GET /api/dataset/download?dataset=risk&format=csv` |
| **Software Requirements & NFR Corpus** (`PROMISE_exp` 969 + Kaggle `goktuggelmis` 400 + raw `iamvaibhav100` 977) | **1,369** *(normalized)* | Real Peer-Reviewed & Open Data (SBES 2019 CC BY-SA 3.0 + Kaggle) | [`software_requirements_promise.csv`](../ml_training/dataset/benchmarks/software_requirements_promise.csv) · [`kaggle_requirements_extra.csv`](../ml_training/dataset/benchmarks/kaggle_requirements_extra.csv) | `GET /api/dataset/download?dataset=requirements&format=csv` |
| **Global Developer Rate Benchmarks** (Stack Overflow 2026 `30,903` respondents / `12,806` salaries + Kaggle `22,770` software salaries) | **83** *(from 35,576 salaries)* | Real Open Survey & Salary Data (`StackExchange/Survey` 2026 ODbL 1.0 + Kaggle) | [`stackoverflow_2026_rate_benchmarks.csv`](../ml_training/dataset/benchmarks/stackoverflow_2026_rate_benchmarks.csv) · [`kaggle_salary_role_benchmarks.csv`](../ml_training/dataset/benchmarks/kaggle_salary_role_benchmarks.csv) | `GET /api/dataset/download?dataset=rates&format=csv` · `dataset=kaggle_salaries` |
| **ScopePilot Feasibility Scenarios** (`Go` / `Conditional Go` / `No-Go`) | **1,200** | Deterministic Engine Synthetic Corpus (Calibrated to PROMISE, Kaggle & SO 2026) | [`scopepilot_feasibility_dataset.csv`](../ml_training/dataset/scopepilot_feasibility_dataset.csv) / [`.jsonl`](../ml_training/dataset/scopepilot_feasibility_dataset.jsonl) | `GET /api/dataset/download?dataset=feasibility&format=csv` |
| **Machine-Readable Evidence Manifest** | — | Auto-generated stats, DOIs & citations | [`dataset_catalog.json`](../ml_training/dataset/benchmarks/dataset_catalog.json) | `GET /api/dataset/catalog` |
| **Total Bundled Normalized Records** | **11,427** | **17 Real Open-Access Empirical Sources + 1 Deterministic Suite** | — | Live in **Datasets & Evidence** modal |

---

## 2. Real Empirical Effort Benchmarks (1,030 Historical IT Projects)

All 9 PROMISE / SEACRAFT effort datasets are normalized into **actual person-hours** using Boehm's (1981) canonical COCOMO standard (**1 person-month = 152 work-hours**) and Albrecht & Gaffney's (1983) specification (**1,000 work-hours per effort unit**).

- **Cross-suite Median Effort:** **2,971.5 hours** | **P75:** **8,232.0 hours** | **P90:** **29,184.0 hours**
- **Complexity Tier Breakdown:** `325 Low` (< 1,500h) · `440 Medium` (1,500–8,000h) · `265 High` (≥ 8,000h)
- **Empirical Cost Overrun Evidence (Kitchenham / CSC, n=145):** **33.8%** of real enterprise IT projects exceeded their initial estimate — directly grounding ScopePilot AI's **15% contingency reserve** and **What-If (+20% overrun)** sensitivity stress-testing.

| Dataset | Projects | Domain / Sector | Median Effort (hrs) | P75 Effort (hrs) | Raw Unit | Official DOI & Source |
| :--- | ---: | :--- | ---: | ---: | :--- | :--- |
| **PROMISE China** | 499 | Commercial & Enterprise IT | 1,829.0 | 3,853.0 | person-hours | [`10.5281/zenodo.268446`](https://zenodo.org/records/268446) |
| **PROMISE Kitchenham (CSC)** | 145 | Enterprise Outsourcing + Initial Estimates | 1,557.0 | 2,895.0 | person-hours | [`10.5281/zenodo.268457`](https://zenodo.org/records/268457) |
| **PROMISE NASA93** | 93 | Aerospace & Mission-Critical Systems | 38,304.0 | 91,200.0 | person-months (152h) | [`10.5281/zenodo.268419`](https://zenodo.org/records/268419) |
| **PROMISE Desharnais** | 81 | Canadian Commercial Software | 3,647.0 | 5,922.0 | person-hours | [`10.1145/1868328.1868342`](https://github.com/danrodgar/MIERatio/blob/master/datasets/desharnais.arff) |
| **PROMISE COCOMO81** | 63 | Multi-Sector Systems Engineering | 14,896.0 | 68,856.0 | person-months (152h) | [`10.1109/32.345828`](https://raw.githubusercontent.com/deepak21188/Software-Development-Effort-Estimation-using-ML/master/cocomo811.arff) |
| **PROMISE Maxwell** | 62 | FinTech & Finnish Commercial Banking | 5,189.5 | 9,369.0 | person-hours | [`10.5281/zenodo.268461`](https://zenodo.org/records/268461) |
| **PROMISE Miyazaki94** | 48 | Enterprise ERP / Fujitsu COBOL Systems | 5,791.2 | 8,983.2 | person-months (152h) | [`10.5281/zenodo.268465`](https://zenodo.org/records/268465) |
| **PROMISE Albrecht** | 24 | IBM DP Services Function Points | 11,450.0 | 21,100.0 | thousand work-hours | [`10.5281/zenodo.268467`](https://zenodo.org/records/268467) |
| **PROMISE Kemerer** | 15 | Large Enterprise Business Applications | 19,805.6 | 39,322.4 | person-months (152h) | [`10.5281/zenodo.268464`](https://zenodo.org/records/268464) |
| **Total** | **1,030** | **9 Peer-Reviewed Effort Benchmarks** | **2,971.5** | **8,232.0** | Normalized to hours | — |

### How Effort Benchmarks Ground ScopePilot AI
- **Commercial Software Delivery Bands:** The commercial enterprise suites (`China` 1,829h median, `Kitchenham` 1,557h median, `Desharnais` 3,647h median, `Maxwell` 5,189.5h median) calibrate ScopePilot's **MVP (Lean)**, **Balanced (Recommended)**, and **Enterprise (Full Scale)** effort estimates.
- **Implied Regional Cost Ranges:** Every historical project row includes normalized implied cost benchmarks for **MENA (`\$56/hr` blended)** and **North America (`\$118/hr` blended)**, cross-checked against ScopePilot's SQL `role_rate_cards` table.

---

## 3. Real Software Requirements & NFR Corpus (969 Expert-Labeled Requirements)

Bundled from **PROMISE_exp** (Lima et al., SBES 2019; expanding Cleland-Huang et al., 2007 — **CC BY-SA 3.0**, DOI [`10.1145/3350768.3350776`](https://doi.org/10.1145/3350768.3350776)).

Every requirement is mapped directly to ScopePilot AI's **5-Pillar Feasibility & Gap Analysis framework**:

| Category | Code | Count | ScopePilot Feasibility Pillar |
| :--- | :---: | ---: | :--- |
| Functional | `F` | 444 | Core Scope |
| Security | `SE` | 125 | Legal & Compliance |
| Usability | `US` | 85 | Operational |
| Operability | `O` | 77 | Operational |
| Performance | `PE` | 67 | Technical |
| Look & Feel | `LF` | 49 | Operational |
| Availability | `A` | 31 | Technical |
| Maintainability | `MN` | 24 | Technical |
| Scalability | `SC` | 22 | Technical |
| Fault Tolerance | `FT` | 18 | Technical |
| Legal | `L` | 15 | Legal & Compliance |
| Portability | `PO` | 12 | Technical |
| **Total** | **12 Classes** | **969** | **444 Functional · 525 Non-Functional (54.2% NFR)** |

> **Empirical Finding for Gap Analysis:** Over **54%** of real production software requirements in `PROMISE_exp` are **Non-Functional Requirements** (Security, Usability, Operability, Performance, Availability, Legal) — validating why ScopePilot AI's **Risk & Gap Agent** systematically flags missing RBAC, SLA monitoring, backups, and compliance controls when clients only describe functional features.

---

## 4. External Industry & Kaggle Datasets (Direct Links + 1-Command Importer)

Datasets hosted behind Kaggle authentication or commercial licenses are **not redistributed** in this repository out of respect for upstream terms, but are formally cited below with a built-in CLI importer so you can ingest them locally in one command:

| Resource | Provider | License | Purpose in ScopePilot AI | Link |
| :--- | :--- | :--- | :--- | :--- |
| **Stack Overflow Annual Developer Survey** | Stack Overflow | ODbL | Regional engineering compensation calibration (NA, EU, MENA, APAC, LATAM) | [survey.stackoverflow.co](https://survey.stackoverflow.co/) |
| **AI Project Manager — Project Delivery & Risk Dataset** | Kaggle (`nithinkishoreracha`) | Kaggle Open Data | Schedule slippage, scope creep & delivery risk calibration | [kaggle.com/datasets/nithinkishoreracha/ai-project-manager-project-delivery-risk-dataset](https://www.kaggle.com/datasets/nithinkishoreracha/ai-project-manager-project-delivery-risk-dataset) |
| **Project Management Risk Dataset (Raw)** | Kaggle (`ka66ledata`) | Kaggle Open Data | Risk register severities, owners & variance benchmarking | [kaggle.com/datasets/ka66ledata/project-management-risk-raw](https://www.kaggle.com/datasets/ka66ledata/project-management-risk-raw) |
| **Engineering Project Cost & Feasibility Dataset** | Kaggle (`ziya07`) | Kaggle Open Data | CapEx vs. ROI feasibility threshold cross-validation | [kaggle.com/datasets/ziya07/engineering-project-cost-feasibility-dataset](https://www.kaggle.com/datasets/ziya07/engineering-project-cost-feasibility-dataset) |
| **PROMISE+ Expanded Requirements Corpus** | Zenodo | CC BY 4.0 | Extended NFR classification & compliance gap detection | [zenodo.org/records/12805484](https://zenodo.org/records/12805484) |
| **ISBSG Repository** | ISBSG | Commercial / Academic | Industry methodology reference for 12,000+ IT project benchmarks (not redistributed) | [isbsg.org](https://www.isbsg.org/) |

### Reproducing & Importing External CSVs Locally

```bash
# 1. Re-run ingestion over all 10 bundled PROMISE/SEACRAFT raw ARFF datasets
python ml_training/dataset/ingest_benchmarks.py

# 2. Import any locally downloaded Kaggle Risk / Feasibility CSV
python ml_training/dataset/ingest_benchmarks.py \
  --import-kaggle-csv /path/to/project_delivery_risk.csv \
  --kind risk

# 3. Import Stack Overflow Developer Survey CSV for regional salary benchmarking
python ml_training/dataset/ingest_benchmarks.py \
  --import-kaggle-csv /path/to/survey_results_public.csv \
  --kind salary
```

---

## 5. Academic Bibliography

1. **Albrecht, A. J., & Gaffney, J. E. (1983).** *Software function, source lines of code, and development effort prediction.* IEEE Transactions on Software Engineering, SE-9(6), 639–648. DOI: `10.5281/zenodo.268467`
2. **Boehm, B. W. (1981).** *Software Engineering Economics.* Prentice-Hall. (PROMISE COCOMO81 transcription by Tim Menzies, 2004).
3. **Cleland-Huang, J., Settimi, R., Zou, X., & Solc, P. (2007).** *Automated classification of non-functional requirements.* Requirements Engineering, 12(2), 103–120.
4. **Desharnais, J. M. (1989).** *Analyse statistique de la productivite des projets informatiques a partie de la technique des points des fonctions.* Universite du Quebec a Montreal.
5. **Kemerer, C. F. (1987).** *An empirical validation of software cost estimation models.* Communications of the ACM, 30(5), 416–429. DOI: `10.5281/zenodo.268464`
6. **Kitchenham, B., Pfleeger, S. L., McColl, B., & Eagan, S. (2005).** *An empirical study of maintenance and development estimation accuracy.* Journal of Systems and Software, 74(1), 57–77. DOI: `10.5281/zenodo.268457`
7. **Lima, M., Valle, V., Costa, E., Lira, F., & Gadelha, B. (2019).** *Software Engineering Repositories: Expanding the PROMISE Database.* Proceedings of the XXXIII Brazilian Symposium on Software Engineering (SBES 2019). DOI: `10.1145/3350768.3350776`
8. **Maxwell, K. D. (2002).** *Applied Statistics for Software Managers.* Prentice-Hall. DOI: `10.5281/zenodo.268461`
9. **Menzies, T., Chen, Z., Hihn, J., & Lum, K. (2006).** *Selecting Best Practices for Effort Estimation.* IEEE Transactions on Software Engineering, 32(11), 883–895. DOI: `10.5281/zenodo.268419`
10. **Miyazaki, Y., Terakado, M., Ozaki, K., & Nozaki, H. (1994).** *Robust regression for developing software estimation models.* Journal of Systems and Software, 27(1), 3–16. DOI: `10.5281/zenodo.268465`
11. **Yun, S., & Menzies, T. (2010).** *China Software Effort Estimation Dataset.* PROMISE / SEACRAFT Open Repository. DOI: `10.5281/zenodo.268446`
