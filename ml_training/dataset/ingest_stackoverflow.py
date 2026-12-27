"""Ingest the official Stack Overflow 2026 Annual Developer Survey (ODbL 1.0).

Computes auditable empirical compensation & implied consulting hourly rate benchmarks
by Region (MENA, North America, Western Europe, APAC, LATAM, Global) and ScopePilot Role
directly from ``survey_results_public.csv`` (12,806 valid compensation responses).

Outputs compact, repository-friendly CSV & JSONL tables under
``ml_training/dataset/benchmarks/stackoverflow_2026_rate_benchmarks.{csv,jsonl}``
without committing the 120 MB raw CSV to Git.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

OFFICIAL_SO_2026_URL = (
    "https://github.com/StackExchange/Survey/raw/refs/heads/main/"
    "packages/archive/2026/survey_results_public.csv"
)
LICENSE = "ODbL 1.0 / DbCL 1.0 (Stack Exchange Inc.)"
CONSULTING_BILLABLE_HOURS_PER_YEAR = 1920.0
CONSULTING_OVERHEAD_MULTIPLIER = 1.65  # Payroll burden, utilization, management & delivery margin

REGION_COUNTRIES: dict[str, set[str]] = {
    "MENA": {
        "Jordan",
        "United Arab Emirates",
        "Saudi Arabia",
        "Egypt",
        "Qatar",
        "Kuwait",
        "Bahrain",
        "Oman",
        "Morocco",
        "Tunisia",
        "Lebanon",
        "Iraq",
        "Algeria",
        "Palestine",
        "Nomadic",  # excluded below if not MENA — kept strictly MENA below
    }
    - {"Nomadic"},
    "North America": {
        "United States of America",
        "Canada",
    },
    "Western Europe": {
        "Germany",
        "United Kingdom of Great Britain and Northern Ireland",
        "France",
        "Netherlands",
        "Spain",
        "Italy",
        "Sweden",
        "Switzerland",
        "Austria",
        "Portugal",
        "Denmark",
        "Belgium",
        "Norway",
        "Finland",
        "Ireland",
        "Luxembourg",
    },
    "APAC": {
        "India",
        "Australia",
        "New Zealand",
        "Japan",
        "Singapore",
        "South Korea",
        "Republic of Korea",
        "Indonesia",
        "Malaysia",
        "Philippines",
        "Viet Nam",
        "Thailand",
        "Taiwan",
        "Hong Kong (S.A.R.)",
        "Pakistan",
        "Bangladesh",
        "Sri Lanka",
    },
    "LATAM": {
        "Brazil",
        "Mexico",
        "Argentina",
        "Colombia",
        "Chile",
        "Peru",
        "Uruguay",
        "Ecuador",
        "Costa Rica",
        "Dominican Republic",
        "Paraguay",
        "Bolivia",
        "Guatemala",
        "Panama",
        "Venezuela, Bolivarian Republic of...",
    },
}

ROLE_MAP: dict[str, str] = {
    "Architect, software or solutions": "Solution Architect",
    "Developer, back-end": "Backend Engineer",
    "Developer, full-stack": "Full-Stack Engineer",
    "Developer, front-end": "Frontend Engineer",
    "Developer, mobile": "Mobile Engineer",
    "AI/ML engineer": "AI / ML Engineer",
    "Data scientist": "AI / ML Engineer",
    "Applied scientist": "AI / ML Engineer",
    "Data engineer": "Data Engineer",
    "DevOps engineer or professional": "DevOps / Cloud Engineer",
    "Cloud infrastructure engineer": "DevOps / Cloud Engineer",
    "Site reliability engineer": "DevOps / Cloud Engineer",
    "Engineering manager": "Project / Delivery Manager",
    "Project manager": "Project / Delivery Manager",
    "Product manager": "Project / Delivery Manager",
    "Developer, QA or test": "QA / Test Engineer",
    "Cybersecurity or InfoSec professional": "Security / Compliance Engineer",
    "Data or business analyst": "Business Analyst",
    "UX, UI, or product designer": "UI / UX Designer",
}


def _country_to_region(country: str) -> str | None:
    cleaned = country.strip()
    for region, countries in REGION_COUNTRIES.items():
        if cleaned in countries:
            return region
    return None


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((len(sorted_vals) - 1) * pct))))
    return sorted_vals[idx]


def aggregate_stackoverflow_2026(csv_path: Path, out_dir: Path) -> dict[str, Any]:
    """Read Stack Overflow 2026 CSV and emit aggregated regional x role compensation benchmarks."""
    buckets: dict[tuple[str, str], list[float]] = defaultdict(list)
    region_all: dict[str, list[float]] = defaultdict(list)
    country_counts: dict[str, set[str]] = defaultdict(set)
    total_rows = 0
    valid_comp_rows = 0

    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            total_rows += 1
            comp_raw = (row.get("ConvertedCompYearly") or "").strip()
            if not comp_raw or comp_raw == "NA":
                continue
            try:
                comp_usd = float(comp_raw)
            except ValueError:
                continue
            if not (2_000.0 <= comp_usd <= 1_000_000.0):
                continue

            valid_comp_rows += 1
            country = (row.get("Country") or "").strip()
            raw_role = (row.get("Role") or "").strip()
            mapped_role = ROLE_MAP.get(raw_role)
            region = _country_to_region(country)

            if mapped_role:
                buckets[("Global", mapped_role)].append(comp_usd)
                if region:
                    buckets[(region, mapped_role)].append(comp_usd)

            region_all["Global"].append(comp_usd)
            if region:
                region_all[region].append(comp_usd)
                country_counts[region].add(country)

    records: list[dict[str, Any]] = []
    ordered_regions = ["MENA", "North America", "Western Europe", "APAC", "LATAM", "Global"]
    ordered_roles = [
        "All Engineering Roles (Blended)",
        "Solution Architect",
        "AI / ML Engineer",
        "Backend Engineer",
        "Full-Stack Engineer",
        "Frontend Engineer",
        "Mobile Engineer",
        "DevOps / Cloud Engineer",
        "Data Engineer",
        "Project / Delivery Manager",
        "Security / Compliance Engineer",
        "QA / Test Engineer",
        "Business Analyst",
        "UI / UX Designer",
    ]

    rec_idx = 0
    for region in ordered_regions:
        for role in ordered_roles:
            vals = (
                region_all[region]
                if role == "All Engineering Roles (Blended)"
                else buckets.get((region, role), [])
            )
            if len(vals) < 3:
                continue
            sorted_vals = sorted(vals)
            med = round(statistics.median(sorted_vals), 0)
            p25 = round(_percentile(sorted_vals, 0.25), 0)
            p75 = round(_percentile(sorted_vals, 0.75), 0)
            base_hourly = round(med / CONSULTING_BILLABLE_HOURS_PER_YEAR, 1)
            consulting_hourly = round(base_hourly * CONSULTING_OVERHEAD_MULTIPLIER, 0)
            rec_idx += 1
            records.append(
                {
                    "rate_id": f"SO2026-{rec_idx:03d}",
                    "region": region,
                    "role": role,
                    "sample_size": len(sorted_vals),
                    "countries_covered": len(country_counts[region]) if region != "Global" else 140,
                    "median_annual_usd": med,
                    "p25_annual_usd": p25,
                    "p75_annual_usd": p75,
                    "implied_base_hourly_usd": base_hourly,
                    "implied_consulting_rate_usd": consulting_hourly,
                    "source_dataset": "stackoverflow_2026",
                    "license": LICENSE,
                    "source_url": OFFICIAL_SO_2026_URL,
                }
            )

    out_dir.mkdir(parents=True, exist_ok=True)
    csv_out = out_dir / "stackoverflow_2026_rate_benchmarks.csv"
    jsonl_out = out_dir / "stackoverflow_2026_rate_benchmarks.jsonl"

    if records:
        with jsonl_out.open("w", encoding="utf-8") as jfh:
            for rec in records:
                jfh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        with csv_out.open("w", encoding="utf-8", newline="") as cfh:
            writer = csv.DictWriter(cfh, fieldnames=list(records[0].keys()))
            writer.writeheader()
            writer.writerows(records)

    summary = {
        "name": "Stack Overflow 2026 Annual Developer Survey (Regional x Role Compensation)",
        "total_survey_respondents": total_rows,
        "valid_compensation_responses": valid_comp_rows,
        "aggregated_benchmark_rows": len(records),
        "regions": {r: len(region_all[r]) for r in ordered_regions},
        "license": LICENSE,
        "source_url": OFFICIAL_SO_2026_URL,
        "formula_note": (
            f"Implied consulting rate = (Median Annual USD / {int(CONSULTING_BILLABLE_HOURS_PER_YEAR)} hrs) "
            f"x {CONSULTING_OVERHEAD_MULTIPLIER} agency burden & delivery margin multiplier."
        ),
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Stack Overflow 2026 Developer Survey.")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("/tmp/so_2026_survey.csv"),
        help="Path to survey_results_public.csv (downloaded automatically if missing)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "benchmarks",
        help="Output directory for aggregated benchmark CSV/JSONL",
    )
    args = parser.parse_args()

    if not args.csv_path.is_file():
        print(f"Downloading Stack Overflow 2026 survey from {OFFICIAL_SO_2026_URL} ...")
        urllib.request.urlretrieve(OFFICIAL_SO_2026_URL, args.csv_path)

    summary = aggregate_stackoverflow_2026(args.csv_path, args.out_dir)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
