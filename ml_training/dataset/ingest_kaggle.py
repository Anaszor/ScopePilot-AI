"""Normalize all 6 downloaded Kaggle public datasets into ScopePilot benchmark tables.

Reads unmodified Kaggle CSVs under ``ml_training/dataset/external_raw/kaggle/`` and outputs:
1. ``benchmarks/kaggle_risk_feasibility.{csv,jsonl}`` — 7,745 unified project delivery risk
   and cost-feasibility records (nithinkishoreracha + ka66ledata + ziya07).
2. ``benchmarks/kaggle_salary_role_benchmarks.{csv,jsonl}`` — aggregated role compensation
   table across 22,770 real software professional salaries (whenamancodes).
3. ``benchmarks/kaggle_requirements_extra.{csv,jsonl}`` — 400 modern IoT & enterprise
   functional vs. non-functional requirements (goktuggelmis).
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

INR_TO_USD = 1.0 / 84.0
CONSULTING_HOURS_PER_YEAR = 1920.0
CONSULTING_MULTIPLIER = 1.65

KAGGLE_SOURCES: dict[str, dict[str, str]] = {
    "ai_pm_delivery_risk": {
        "name": "AI Project Manager — Project Delivery Risk Dataset (Kaggle)",
        "url": "https://www.kaggle.com/datasets/nithinkishoreracha/ai-project-manager-project-delivery-risk-dataset",
        "license": "Kaggle Community Open Data",
        "provider": "Kaggle (nithinkishoreracha)",
    },
    "pm_risk_raw": {
        "name": "Project Management Risk Prediction Dataset (Kaggle)",
        "url": "https://www.kaggle.com/datasets/ka66ledata/project-management-risk-raw",
        "license": "Kaggle Community Open Data",
        "provider": "Kaggle (ka66ledata)",
    },
    "eng_cost_feasibility": {
        "name": "Engineering Project Cost & Feasibility Dataset (Kaggle)",
        "url": "https://www.kaggle.com/datasets/ziya07/engineering-project-cost-feasibility-dataset",
        "license": "Kaggle Community Open Data",
        "provider": "Kaggle (ziya07)",
    },
    "sw_professional_salary": {
        "name": "22,770 Software Professional Salary Dataset (Kaggle)",
        "url": "https://www.kaggle.com/datasets/whenamancodes/software-professional-salary-dataset",
        "license": "Kaggle Community Open Data",
        "provider": "Kaggle (whenamancodes)",
    },
    "sw_req_vaibhav": {
        "name": "Software Requirements Extended FR/NFR Dataset (Kaggle)",
        "url": "https://www.kaggle.com/datasets/iamvaibhav100/software-requirements-dataset",
        "license": "Kaggle Community Open Data",
        "provider": "Kaggle (iamvaibhav100)",
    },
    "sw_req_goktug": {
        "name": "Software Requirements Text Classification — IoT & Enterprise (Kaggle)",
        "url": "https://www.kaggle.com/datasets/goktuggelmis/software-requirements",
        "license": "Kaggle Community Open Data",
        "provider": "Kaggle (goktuggelmis)",
    },
}


def _to_float(val: str | None) -> float | None:
    if not val:
        return None
    cleaned = val.strip().replace(",", "").replace("$", "").replace("%", "")
    if not cleaned or cleaned.lower() in {"na", "nan", "null", "none"}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((len(sorted_vals) - 1) * pct))))
    return sorted_vals[idx]


def _write_csv_and_jsonl(records: list[dict[str, Any]], base_path: Path) -> None:
    if not records:
        return
    base_path.parent.mkdir(parents=True, exist_ok=True)
    with base_path.with_suffix(".jsonl").open("w", encoding="utf-8") as jfh:
        for rec in records:
            jfh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with base_path.with_suffix(".csv").open("w", encoding="utf-8", newline="") as cfh:
        writer = csv.DictWriter(cfh, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)


def ingest_kaggle_risk_and_feasibility(kaggle_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Unify all 3 Kaggle risk & feasibility CSVs into a single 7,745-row benchmark table."""
    records: list[dict[str, Any]] = []
    source_counts: Counter[str] = Counter()
    verdict_counts: Counter[str] = Counter()

    # 1. AI Project Manager — Project Delivery Risk (500 rows)
    p1 = kaggle_dir / "ai_pm_delivery_risk" / "project_delivery_risk_500.csv"
    if p1.is_file():
        meta = KAGGLE_SOURCES["ai_pm_delivery_risk"]
        with p1.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            for idx, row in enumerate(csv.DictReader(fh), start=1):
                risk = (row.get("Delivery_Risk") or "Medium").strip()
                sched_var = _to_float(row.get("Schedule_Variance_Pct")) or 0.0
                bud_var = _to_float(row.get("Budget_Variance_Pct")) or 0.0
                planned_days = _to_float(row.get("Planned_Duration_Days")) or 90.0
                team_sz = _to_float(row.get("Team_Size")) or 8.0
                est_budget = round(team_sz * (planned_days / 30.0) * 140.0 * 56.0, 0)
                mapped_verdict = (
                    "No-Go" if risk.lower() in {"high", "critical"} and (bud_var > 15 or sched_var > 20)
                    else ("Conditional Go" if risk.lower() in {"high", "medium"} else "Go")
                )
                source_counts["ai_pm_delivery_risk"] += 1
                verdict_counts[mapped_verdict] += 1
                records.append(
                    {
                        "record_id": f"KAG-AIPM-{idx:04d}",
                        "source_dataset": "ai_pm_delivery_risk",
                        "source_record_id": (row.get("Project_ID") or str(idx)).strip(),
                        "project_type": (row.get("Project_Type") or "Software Delivery").strip(),
                        "team_size": int(team_sz),
                        "budget_usd": est_budget,
                        "duration_months": round(planned_days / 30.4375, 1),
                        "complexity_indicator": f"{row.get('Requirements_Count', '0')} reqs · {row.get('Requirements_Change', '0')} changes",
                        "variance_pct": round(max(sched_var, bud_var), 1),
                        "original_label": f"{risk} Delivery Risk",
                        "mapped_verdict": mapped_verdict,
                        "source_url": meta["url"],
                    }
                )

    # 2. Project Management Risk Prediction (4,000 rows)
    p2 = kaggle_dir / "pm_risk_raw" / "project_risk_raw_dataset.csv"
    if p2.is_file():
        meta = KAGGLE_SOURCES["pm_risk_raw"]
        with p2.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            for idx, row in enumerate(csv.DictReader(fh), start=1):
                risk = (row.get("Risk_Level") or "Medium").strip()
                budget = _to_float(row.get("Project_Budget_USD")) or 0.0
                dur = _to_float(row.get("Estimated_Timeline_Months")) or 0.0
                team_sz = int(_to_float(row.get("Team_Size")) or 0)
                cplx = _to_float(row.get("Complexity_Score")) or 5.0
                util = _to_float(row.get("Budget_Utilization_Rate")) or 1.0
                variance_pct = round((util - 1.0) * 100.0, 1)
                low_r = risk.lower()
                mapped_verdict = (
                    "No-Go" if low_r == "critical"
                    else ("Conditional Go" if low_r in {"high", "medium"} else "Go")
                )
                source_counts["pm_risk_raw"] += 1
                verdict_counts[mapped_verdict] += 1
                records.append(
                    {
                        "record_id": f"KAG-PMR-{idx:04d}",
                        "source_dataset": "pm_risk_raw",
                        "source_record_id": (row.get("Project_ID") or str(idx)).strip(),
                        "project_type": f"{(row.get('Project_Type') or 'IT').strip()} ({(row.get('Methodology_Used') or 'Agile').strip()})",
                        "team_size": team_sz,
                        "budget_usd": round(budget, 0),
                        "duration_months": round(dur, 1),
                        "complexity_indicator": f"Complexity {cplx:.1f}/10",
                        "variance_pct": variance_pct,
                        "original_label": f"{risk} Risk",
                        "mapped_verdict": mapped_verdict,
                        "source_url": meta["url"],
                    }
                )

    # 3. Engineering Project Cost Feasibility (3,245 rows)
    p3 = kaggle_dir / "eng_cost_feasibility" / "Engineering_Cost_Feasibility_Dataset.csv"
    if p3.is_file():
        meta = KAGGLE_SOURCES["eng_cost_feasibility"]
        with p3.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            for idx, row in enumerate(csv.DictReader(fh), start=1):
                label = (row.get("Feasibility_Label") or "").strip()
                budget = _to_float(row.get("Estimated_Cost_USD")) or 0.0
                days = _to_float(row.get("Time_Estimate_Days")) or 180.0
                dev_pct = _to_float(row.get("Historical_Cost_Deviation_%")) or 0.0
                risk_score = _to_float(row.get("Risk_Assessment_Score")) or 50.0
                low_l = label.lower()
                if "infeasible" in low_l or "not" in low_l or "no" in low_l:
                    mapped_verdict = "No-Go"
                elif "conditional" in low_l or "moderate" in low_l or risk_score >= 65:
                    mapped_verdict = "Conditional Go"
                else:
                    mapped_verdict = "Go"
                source_counts["eng_cost_feasibility"] += 1
                verdict_counts[mapped_verdict] += 1
                records.append(
                    {
                        "record_id": f"KAG-ENG-{idx:04d}",
                        "source_dataset": "eng_cost_feasibility",
                        "source_record_id": (row.get("Project_ID") or str(idx)).strip(),
                        "project_type": f"{(row.get('Project_Name') or 'Engineering').strip()} ({(row.get('Project_Type') or 'Infra').strip()})",
                        "team_size": None,
                        "budget_usd": round(budget, 0),
                        "duration_months": round(days / 30.4375, 1),
                        "complexity_indicator": f"{(row.get('Scope_Complexity') or 'Medium').strip()} · Risk {risk_score:.0f}/100",
                        "variance_pct": round(dev_pct, 1),
                        "original_label": label or "Evaluated",
                        "mapped_verdict": mapped_verdict,
                        "source_url": meta["url"],
                    }
                )

    stats = {
        "total_records": len(records),
        "source_distribution": dict(source_counts),
        "mapped_verdict_distribution": dict(verdict_counts),
    }
    return records, stats


def ingest_kaggle_salaries(kaggle_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Aggregate 22,770 real software professional salary records by engineering role."""
    p = kaggle_dir / "sw_professional_salary" / "Salary_Dataset_with_Extra_Features.csv"
    if not p.is_file():
        return [], {}

    meta = KAGGLE_SOURCES["sw_professional_salary"]
    by_role: dict[str, list[float]] = defaultdict(list)
    role_locs: dict[str, Counter[str]] = defaultdict(Counter)
    total_raw = 0

    with p.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        for row in csv.DictReader(fh):
            total_raw += 1
            sal_inr = _to_float(row.get("Salary"))
            if sal_inr is None or not (50_000 <= sal_inr <= 50_000_000):
                continue
            role = (row.get("Job Roles") or "Other").strip()
            loc = (row.get("Location") or "Unknown").strip()
            by_role[role].append(sal_inr)
            role_locs[role][loc] += 1

    records: list[dict[str, Any]] = []
    for idx, (role, vals) in enumerate(sorted(by_role.items(), key=lambda x: -len(x[1])), start=1):
        sorted_inr = sorted(vals)
        med_inr = round(statistics.median(sorted_inr), 0)
        med_usd = round(med_inr * INR_TO_USD, 0)
        p25_usd = round(_percentile(sorted_inr, 0.25) * INR_TO_USD, 0)
        p75_usd = round(_percentile(sorted_inr, 0.75) * INR_TO_USD, 0)
        base_hr = round(med_usd / CONSULTING_HOURS_PER_YEAR, 1)
        consult_hr = round(base_hr * CONSULTING_MULTIPLIER, 0)
        top_cities = ", ".join(c for c, _ in role_locs[role].most_common(3))
        records.append(
            {
                "salary_id": f"KAG-SAL-{idx:02d}",
                "role": role,
                "sample_size": len(sorted_inr),
                "median_annual_inr": med_inr,
                "median_annual_usd": med_usd,
                "p25_annual_usd": p25_usd,
                "p75_annual_usd": p75_usd,
                "implied_base_hourly_usd": base_hr,
                "implied_consulting_rate_usd": consult_hr,
                "top_locations": top_cities,
                "source_dataset": "sw_professional_salary",
                "source_url": meta["url"],
            }
        )

    return records, {
        "total_raw_salary_rows": total_raw,
        "aggregated_roles": len(records),
        "url": meta["url"],
    }


def ingest_kaggle_requirements(kaggle_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Normalize 400 modern IoT/Enterprise Functional vs. Non-Functional requirements."""
    p = kaggle_dir / "sw_req_goktug" / "Dataset.csv"
    if not p.is_file():
        return [], {}

    meta = KAGGLE_SOURCES["sw_req_goktug"]
    records: list[dict[str, Any]] = []
    with p.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        for idx, row in enumerate(csv.DictReader(fh), start=1):
            req_type = (row.get("Requirement Type") or "Functional").strip()
            is_nfr = "non" in req_type.lower()
            records.append(
                {
                    "req_id": f"KAG-REQ-{idx:04d}",
                    "scenario": (row.get("Scenario") or "").strip(),
                    "requirement_text": (row.get("Requirement") or "").strip(),
                    "category_name": "Non-Functional" if is_nfr else "Functional",
                    "is_nfr": is_nfr,
                    "author_source": (row.get("Author") or "Human").strip(),
                    "source_dataset": "sw_req_goktug",
                    "source_url": meta["url"],
                }
            )
    return records, {"total_records": len(records), "url": meta["url"]}


def run_kaggle_ingestion(dataset_dir: Path) -> dict[str, Any]:
    kaggle_dir = dataset_dir / "external_raw" / "kaggle"
    out_dir = dataset_dir / "benchmarks"
    out_dir.mkdir(parents=True, exist_ok=True)

    risk_records, risk_stats = ingest_kaggle_risk_and_feasibility(kaggle_dir)
    sal_records, sal_stats = ingest_kaggle_salaries(kaggle_dir)
    req_records, req_stats = ingest_kaggle_requirements(kaggle_dir)

    _write_csv_and_jsonl(risk_records, out_dir / "kaggle_risk_feasibility")
    _write_csv_and_jsonl(sal_records, out_dir / "kaggle_salary_role_benchmarks")
    _write_csv_and_jsonl(req_records, out_dir / "kaggle_requirements_extra")

    return {
        "risk_feasibility": risk_stats,
        "salary_roles": sal_stats,
        "requirements_extra": req_stats,
    }


def main() -> None:
    dataset_dir = Path(__file__).resolve().parent
    summary = run_kaggle_ingestion(dataset_dir)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
