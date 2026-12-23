"""Generate 600 synthetic enterprise project briefs for LoRA domain & complexity classification."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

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
}

COMPLEXITY_PROFILES: dict[str, list[str]] = {
    "Low": [
        "for a small team of 35 internal staff on a single web dashboard with CSV import and basic login",
        "as a lean standalone MVP targeting 50 users in 10 weeks with no legacy ERP integrations",
        "covering 1 branch (~40 users) using standard web workflows and simple email alerts",
        "with straightforward CRUD forms, basic PDF reports, and a 2-month fast launch target",
    ],
    "Medium": [
        "serving 300 operational users across 4 sites with web + mobile PWA, Odoo ERP sync, and RBAC",
        "requiring bi-directional CRM and payment gateway webhooks, audit logging, and GDPR/PDPL controls",
        "for 800 regional users needing role dashboards, automated notifications, and hybrid AI search",
        "with 2 external API integrations, historical data migration, and a 4-5 month phased rollout",
    ],
    "High": [
        "at enterprise scale (15,000+ users) with multi-region active-standby HA, SAP ERP, IoT telemetry, and strict sovereign compliance",
        "requiring real-time event streaming, PCI-DSS / HIPAA encryption, zero-trust SSO/SCIM, and 99.95% SLA",
        "integrating 5+ legacy core systems, real-time fraud/anomaly ML pipelines, and multi-entity multi-currency governance",
        "across 20 facilities with offline edge sync, custom regulatory audit exports, and disaster recovery under 15 minutes",
    ],
}

REGIONS = ["MENA", "North America", "Western Europe", "APAC", "LATAM"]
OPENERS = [
    "We want to build a",
    "Our company needs a modern",
    "Looking to replace spreadsheets with a",
    "Planning to launch a scalable",
    "We are scoping an initiative for a",
    "Leadership requested a feasibility study for a",
]


def generate_dataset(output_path: Path, count: int = 600, seed: int = 42) -> dict[str, int]:
    """Generate `count` balanced synthetic briefs across 10 domains x 3 complexities."""
    rng = random.Random(seed)
    domain_keys = sorted(DOMAINS.keys())
    complexity_keys = ["Low", "Medium", "High"]

    records: list[dict[str, str]] = []
    per_cell = count // (len(domain_keys) * len(complexity_keys))
    remainder = count % (len(domain_keys) * len(complexity_keys))

    idx = 0
    for domain in domain_keys:
        for complexity in complexity_keys:
            cell_total = per_cell + (1 if remainder > 0 else 0)
            if remainder > 0:
                remainder -= 1
            for _ in range(cell_total):
                idx += 1
                opener = rng.choice(OPENERS)
                idea = rng.choice(DOMAINS[domain])
                profile = rng.choice(COMPLEXITY_PROFILES[complexity])
                region = rng.choice(REGIONS)
                text = f"{opener} {idea} {profile}. Operating region: {region}."
                records.append(
                    {
                        "id": f"BRIEF-{idx:04d}",
                        "text": text,
                        "domain": domain,
                        "complexity": complexity,
                        "region": region,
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

    return {
        "total": n_total,
        "train": n_train,
        "val": n_val,
        "test": n_total - n_train - n_val,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic ScopePilot project briefs JSONL.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "project_briefs.jsonl",
    )
    parser.add_argument("--count", type=int, default=600)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    stats = generate_dataset(args.output, count=args.count, seed=args.seed)
    print(f"Generated synthetic dataset at {args.output}: {json.dumps(stats)}")


if __name__ == "__main__":
    main()
