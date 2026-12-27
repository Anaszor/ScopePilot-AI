"""Generate a 1,200-row Consulting Feasibility & Project Scoping Dataset (JSONL + CSV).

Every record pairs a realistic client project brief with deterministic ground-truth labels
computed via ScopePilot's financial ROI and 5-pillar feasibility scoring engine—explicitly
covering Go (~40%), Conditional Go (~33%), and No-Go / Not Feasible (~27%) scenarios.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path
from typing import Any

# Ensure monorepo root is importable for deterministic ground-truth labeling
_ROOT_DIR = Path(__file__).resolve().parents[2]
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from mcp_server.tools.feasibility_tools import (
    calculate_roi_and_breakeven,
    score_feasibility_matrix,
)

DOMAINS: dict[str, list[str]] = {
    "logistics": [
        "multi-warehouse inventory and order fulfillment platform",
        "barcode-driven pick-pack-ship warehouse management system",
        "distribution center stock tracking and dispatch console",
        "3PL parcel consolidation and reorder alerting hub",
    ],
    "ecommerce": [
        "B2B wholesale ordering portal with tiered pricing",
        "omnichannel D2C storefront with dynamic promotions",
        "headless commerce platform with invoice reconciliation",
        "marketplace vendor onboarding and checkout engine",
    ],
    "fintech": [
        "regulated digital wallet with QR merchant settlements",
        "cross-border B2B payment orchestration and ledger core",
        "automated SME lending origination and credit scoring portal",
        "treasury reconciliation and AML compliance dashboard",
    ],
    "healthcare": [
        "multi-clinic patient portal with online appointment scheduling",
        "telemedicine video consultation and e-prescription platform",
        "clinical intake and HL7 FHIR lab results hub",
        "rehabilitation therapy scheduling and billing workspace",
    ],
    "saas": [
        "multi-tenant B2B subscription workflow automation platform",
        "enterprise client approval portal with RBAC and webhooks",
        "self-serve SaaS CRM and usage-based billing console",
        "team operations workspace with audit logs and API keys",
    ],
    "manufacturing": [
        "smart factory MES tracking shift handovers and OEE",
        "shop-floor quality inspection and defect capture suite",
        "predictive maintenance dashboard connected to PLC sensors",
        "spare-parts inventory and CMMS work-order dispatcher",
    ],
    "hr_tech": [
        "employee self-service portal for leave and shift rostering",
        "regional payroll calculation and WPS export platform",
        "digital onboarding and biometric attendance sync hub",
        "performance appraisal and recruitment tracking suite",
    ],
    "edtech": [
        "corporate LMS with adaptive quizzes and certifications",
        "interactive course portal with AI RAG study assistant",
        "cohort training tracker with video streaming analytics",
        "professional accreditation and exam administration hub",
    ],
    "real_estate": [
        "property portfolio and lease renewal management suite",
        "tenant maintenance ticketing portal with vendor SLAs",
        "automated rent invoicing and owner statement dashboard",
        "commercial facility inspection and occupancy tracker",
    ],
    "analytics": [
        "executive KPI lakehouse and self-service BI portal",
        "governed natural-language-to-SQL finance copilot",
        "cross-department ERP and CRM revenue reporting hub",
        "automated anomaly alerting and board reporting suite",
    ],
    "retail": [
        "multi-branch retail POS and automated stock replenishment hub",
        "omnichannel loyalty and cashier settlement platform",
        "franchise inventory visibility and promotion engine",
    ],
    "supply_chain": [
        "cold-chain fleet telemetry and customs clearance control tower",
        "freight booking, route optimization, and carrier audit suite",
        "supplier quality portal and inbound ASN tracker",
    ],
}

REGIONS: dict[str, float] = {
    "MENA": 0.92,
    "North America": 1.38,
    "Western Europe": 1.18,
    "APAC": 0.78,
    "LATAM": 0.84,
}

OPENERS = [
    "We want to build a",
    "Our company needs a modern",
    "Looking to replace spreadsheets with a",
    "Planning to launch a scalable",
    "We are scoping an initiative for a",
    "Leadership requested a feasibility study for a",
]

# Archetypes explicitly ensure balanced real-world Go, Conditional Go, and No-Go coverage
SCENARIO_ARCHETYPES: list[dict[str, Any]] = [
    {
        "tag": "strong_fit",
        "weight": 40,
        "users_range": (250, 4500),
        "budget_ratio_range": (1.05, 1.45),
        "timeline_ratio_range": (0.95, 1.30),
        "benefit_mult_range": (1.45, 2.30),
        "ops_penalty": 0.0,
        "note": "well-funded executive sponsor with clear ROI and realistic timeline",
    },
    {
        "tag": "tight_conditional",
        "weight": 32,
        "users_range": (80, 900),
        "budget_ratio_range": (0.72, 0.96),
        "timeline_ratio_range": (0.68, 0.92),
        "benefit_mult_range": (0.95, 1.30),
        "ops_penalty": 6.0,
        "note": "tight budget or multi-system integration scope needing phased gating",
    },
    {
        "tag": "underfunded_nogo",
        "weight": 12,
        "users_range": (20, 300),
        "budget_ratio_range": (0.12, 0.38),
        "timeline_ratio_range": (0.75, 1.10),
        "benefit_mult_range": (0.55, 1.05),
        "ops_penalty": 8.0,
        "note": "severely underfunded budget envelope compared to engineering CapEx",
    },
    {
        "tag": "impossible_deadline_nogo",
        "weight": 8,
        "users_range": (100, 1500),
        "budget_ratio_range": (0.85, 1.20),
        "timeline_ratio_range": (0.15, 0.35),
        "benefit_mult_range": (1.00, 1.50),
        "ops_penalty": 10.0,
        "note": "unrealistic hard deadline far below minimum engineering baseline",
    },
    {
        "tag": "negative_roi_nogo",
        "weight": 8,
        "users_range": (5, 25),
        "budget_ratio_range": (0.70, 1.15),
        "timeline_ratio_range": (0.80, 1.15),
        "benefit_mult_range": (0.15, 0.38),
        "ops_penalty": 18.0,
        "note": "tiny user base or minimal revenue impact yielding negative 3-year ROI",
    },
]

BASE_CAPEX_BY_COMPLEXITY = {"Low": 82_000.0, "Medium": 152_000.0, "High": 255_000.0}
BASE_OPEX_BY_COMPLEXITY = {"Low": 1_650.0, "Medium": 3_400.0, "High": 6_200.0}
BASE_WEEKS_BY_COMPLEXITY = {"Low": 10, "Medium": 16, "High": 24}

CSV_COLUMNS = [
    "id",
    "split",
    "text",
    "domain",
    "complexity",
    "region",
    "estimated_users",
    "platforms",
    "integrations_count",
    "compliance_count",
    "stated_budget_usd",
    "requested_timeline_weeks",
    "estimated_capex_usd",
    "monthly_opex_usd",
    "expected_annual_benefit_usd",
    "roi_percent",
    "payback_months",
    "financial_score",
    "technical_score",
    "operational_score",
    "schedule_score",
    "legal_score",
    "overall_score",
    "verdict",
    "verdict_reason",
]


def _pick_archetype(rng: random.Random) -> dict[str, Any]:
    weights = [a["weight"] for a in SCENARIO_ARCHETYPES]
    return rng.choices(SCENARIO_ARCHETYPES, weights=weights, k=1)[0]


def generate_dataset(
    output_path: Path,
    count: int = 1200,
    seed: int = 42,
    csv_output_path: Path | None = None,
    legacy_briefs_path: Path | None = None,
) -> dict[str, Any]:
    """Generate `count` realistic feasibility records with deterministic Go/Conditional Go/No-Go labels."""
    rng = random.Random(seed)
    domain_keys = sorted(DOMAINS.keys())
    complexity_keys = ["Low", "Medium", "High"]
    region_keys = list(REGIONS.keys())

    records: list[dict[str, Any]] = []
    verdict_counts: dict[str, int] = {"Go": 0, "Conditional Go": 0, "No-Go": 0}

    for idx in range(1, count + 1):
        domain = domain_keys[(idx - 1) % len(domain_keys)]
        complexity = complexity_keys[((idx - 1) // len(domain_keys)) % len(complexity_keys)]
        region = rng.choice(region_keys)
        archetype = _pick_archetype(rng)

        region_mult = REGIONS[region]
        integrations_count = (
            rng.randint(0, 1)
            if complexity == "Low"
            else (rng.randint(2, 3) if complexity == "Medium" else rng.randint(4, 6))
        )
        compliance_count = (
            1
            if complexity == "Low"
            else (rng.randint(1, 2) if complexity == "Medium" else rng.randint(2, 4))
        )
        platforms = (
            "Web Application"
            if complexity == "Low"
            else (
                "Web + Mobile App"
                if complexity == "Medium"
                else "Web + Mobile App + Partner APIs"
            )
        )

        est_capex = round(
            BASE_CAPEX_BY_COMPLEXITY[complexity] * region_mult * rng.uniform(0.92, 1.12), -2
        )
        monthly_opex = round(
            BASE_OPEX_BY_COMPLEXITY[complexity] * rng.uniform(0.88, 1.18), -1
        )
        base_weeks = BASE_WEEKS_BY_COMPLEXITY[complexity]

        est_users = rng.randint(*archetype["users_range"])
        stated_budget = round(est_capex * rng.uniform(*archetype["budget_ratio_range"]), -2)
        requested_weeks = max(2, round(base_weeks * rng.uniform(*archetype["timeline_ratio_range"])))
        expected_benefit = round(est_capex * rng.uniform(*archetype["benefit_mult_range"]), -2)

        build_months = max(2, round(base_weeks / 4.3))
        fin = calculate_roi_and_breakeven(
            capex_usd=est_capex,
            monthly_opex_usd=monthly_opex,
            expected_annual_benefit_usd=expected_benefit,
            build_months=build_months,
        )
        feas = score_feasibility_matrix(
            roi_percent=float(fin["roi_percent"]),
            payback_months=fin["payback_months"],
            complexity=complexity,
            integrations_count=integrations_count,
            compliance_count=compliance_count,
            timeline_weeks=base_weeks,
            budget_envelope_usd=stated_budget,
            capex_usd=est_capex,
            requested_timeline_weeks=requested_weeks,
            operational_risk_penalty=float(archetype["ops_penalty"]),
        )
        pillar_map = {p["pillar"]: float(p["score"]) for p in feas["pillars"]}
        verdict = str(feas["verdict"])
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1

        opener = rng.choice(OPENERS)
        idea = rng.choice(DOMAINS[domain])
        text = (
            f"{opener} {idea} for ~{est_users:,} users on {platforms} in {region} "
            f"with {integrations_count} external integration(s) and {compliance_count} compliance control(s). "
            f"Stated budget: ${stated_budget:,.0f}; target deadline: {requested_weeks} weeks; "
            f"expected annual benefit: ${expected_benefit:,.0f}."
        )

        records.append(
            {
                "id": f"SP-{idx:04d}",
                "text": text,
                "domain": domain,
                "complexity": complexity,
                "region": region,
                "estimated_users": est_users,
                "platforms": platforms,
                "integrations_count": integrations_count,
                "compliance_count": compliance_count,
                "stated_budget_usd": stated_budget,
                "requested_timeline_weeks": requested_weeks,
                "estimated_capex_usd": est_capex,
                "monthly_opex_usd": monthly_opex,
                "expected_annual_benefit_usd": expected_benefit,
                "roi_percent": float(fin["roi_percent"]),
                "payback_months": fin["payback_months"],
                "financial_score": pillar_map["Financial"],
                "technical_score": pillar_map["Technical"],
                "operational_score": pillar_map["Operational"],
                "schedule_score": pillar_map["Schedule"],
                "legal_score": pillar_map["Legal & Compliance"],
                "overall_score": float(feas["overall_score"]),
                "verdict": verdict,
                "verdict_reason": str(feas["verdict_justification"]),
            }
        )

    rng.shuffle(records)
    n_total = len(records)
    n_train = int(n_total * 0.75)
    n_val = int(n_total * 0.125)
    for i, rec in enumerate(records):
        if i < n_train:
            rec["split"] = "train"
        elif i < n_train + n_val:
            rec["split"] = "val"
        else:
            rec["split"] = "test"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")

    if csv_output_path is not None:
        with csv_output_path.open("w", encoding="utf-8", newline="") as cfh:
            writer = csv.DictWriter(cfh, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for rec in records:
                writer.writerow({k: rec.get(k, "") for k in CSV_COLUMNS})

    if legacy_briefs_path is not None:
        with legacy_briefs_path.open("w", encoding="utf-8") as lfh:
            for rec in records:
                lfh.write(
                    json.dumps(
                        {
                            "id": rec["id"],
                            "text": rec["text"],
                            "domain": rec["domain"],
                            "complexity": rec["complexity"],
                            "region": rec["region"],
                            "verdict": rec["verdict"],
                            "split": rec["split"],
                        }
                    )
                    + "\n"
                )

    return {
        "total": n_total,
        "train": n_train,
        "val": n_val,
        "test": n_total - n_train - n_val,
        "verdicts": verdict_counts,
    }


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Generate 1,200-row ScopePilot Consulting Feasibility Dataset (JSONL + CSV)."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=base_dir / "scopepilot_feasibility_dataset.jsonl",
    )
    parser.add_argument(
        "--csv-output",
        type=Path,
        default=base_dir / "scopepilot_feasibility_dataset.csv",
    )
    parser.add_argument(
        "--briefs-output",
        type=Path,
        default=base_dir / "project_briefs.jsonl",
    )
    parser.add_argument("--count", type=int, default=1200)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    stats = generate_dataset(
        output_path=args.output,
        count=args.count,
        seed=args.seed,
        csv_output_path=args.csv_output,
        legacy_briefs_path=args.briefs_output,
    )
    print(f"Generated ScopePilot feasibility dataset: {json.dumps(stats, indent=2)}")


if __name__ == "__main__":
    main()
