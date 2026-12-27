"""Dataset & Empirical Evidence Explorer API.

Exposes ScopePilot's 3,271 bundled records across 11 empirical sources + synthetic suite:
1. Empirical Software Effort Benchmarks (1,030 real historical IT projects across 9 PROMISE/SEACRAFT suites)
2. Software Requirements & NFR Corpus (969 real expert-labeled requirements from PROMISE_exp)
3. Stack Overflow 2026 Regional Developer Compensation & Consulting Rate Benchmarks (72 Region x Role tiers from 12,806 valid salaries / 30,903 respondents)
4. ScopePilot Deterministic Feasibility Dataset (1,200 Go / Conditional Go / No-Go scenarios)
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

router = APIRouter(prefix="/api/dataset", tags=["Dataset"])

_DOWNLOAD_ALLOWLIST: dict[tuple[str, str], tuple[str, str]] = {
    ("feasibility", "csv"): ("scopepilot_feasibility_dataset.csv", "scopepilot_feasibility_dataset.csv"),
    ("feasibility", "jsonl"): ("scopepilot_feasibility_dataset.jsonl", "scopepilot_feasibility_dataset.jsonl"),
    ("effort", "csv"): ("benchmarks/effort_benchmarks.csv", "scopepilot_promise_effort_benchmarks.csv"),
    ("effort", "jsonl"): ("benchmarks/effort_benchmarks.jsonl", "scopepilot_promise_effort_benchmarks.jsonl"),
    ("requirements", "csv"): (
        "benchmarks/software_requirements_promise.csv",
        "scopepilot_promise_exp_requirements.csv",
    ),
    ("requirements", "jsonl"): (
        "benchmarks/software_requirements_promise.jsonl",
        "scopepilot_promise_exp_requirements.jsonl",
    ),
    ("rates", "csv"): (
        "benchmarks/stackoverflow_2026_rate_benchmarks.csv",
        "scopepilot_stackoverflow_2026_rates.csv",
    ),
    ("rates", "jsonl"): (
        "benchmarks/stackoverflow_2026_rate_benchmarks.jsonl",
        "scopepilot_stackoverflow_2026_rates.jsonl",
    ),
}


def _resolve_dataset_dir() -> Path:
    env_dir = os.getenv("DATASET_DIR", "").strip()
    if env_dir and Path(env_dir).is_dir():
        return Path(env_dir)
    candidates = [
        Path(__file__).resolve().parents[3] / "ml_training" / "dataset",
        Path.cwd() / "ml_training" / "dataset",
        Path.cwd() / "dataset",
    ]
    for path in candidates:
        if (path / "scopepilot_feasibility_dataset.jsonl").is_file() or (
            path / "benchmarks" / "dataset_catalog.json"
        ).is_file():
            return path
    return candidates[0]


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


@router.get("/catalog")
async def get_dataset_catalog() -> dict[str, Any]:
    """Return the complete empirical evidence catalog, DOIs, academic citations, and external links."""
    catalog_path = _resolve_dataset_dir() / "benchmarks" / "dataset_catalog.json"
    if not catalog_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dataset catalog not generated yet. Run ml_training/dataset/ingest_benchmarks.py.",
        )
    return json.loads(catalog_path.read_text(encoding="utf-8"))


@router.get("/benchmarks")
async def get_empirical_benchmarks(
    dataset: str = Query(default="effort", pattern="^(effort|requirements|rates)$"),
    source: str | None = Query(default=None),
    category: str | None = Query(default=None),
    region: str | None = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
) -> dict[str, Any]:
    """Return real PROMISE effort projects, PROMISE_exp requirements, or Stack Overflow 2026 rates."""
    dataset_dir = _resolve_dataset_dir()
    if dataset == "effort":
        records = _load_jsonl(dataset_dir / "benchmarks" / "effort_benchmarks.jsonl")
        source_counts = Counter(str(r.get("source_dataset", "unknown")) for r in records)
        filtered = records
        if source and source.lower() != "all":
            filtered = [
                r for r in filtered if str(r.get("source_dataset", "")).lower() == source.lower()
            ]
        return {
            "dataset": "effort",
            "total_records": len(records),
            "filtered_count": len(filtered),
            "filter_distribution": dict(sorted(source_counts.items(), key=lambda x: -x[1])),
            "samples": filtered[:limit],
        }

    if dataset == "rates":
        records = _load_jsonl(
            dataset_dir / "benchmarks" / "stackoverflow_2026_rate_benchmarks.jsonl"
        )
        region_counts = Counter(str(r.get("region", "Global")) for r in records)
        filtered = records
        if region and region.lower() != "all":
            filtered = [
                r for r in filtered if str(r.get("region", "")).lower() == region.lower()
            ]
        return {
            "dataset": "rates",
            "total_records": len(records),
            "filtered_count": len(filtered),
            "filter_distribution": dict(region_counts),
            "samples": filtered[:limit],
        }

    records = _load_jsonl(dataset_dir / "benchmarks" / "software_requirements_promise.jsonl")
    cat_counts = Counter(str(r.get("category_name", "Unknown")) for r in records)
    filtered = records
    if category and category.lower() != "all":
        filtered = [
            r for r in filtered if str(r.get("category_name", "")).lower() == category.lower()
        ]
    return {
        "dataset": "requirements",
        "total_records": len(records),
        "filtered_count": len(filtered),
        "filter_distribution": dict(sorted(cat_counts.items(), key=lambda x: -x[1])),
        "samples": filtered[:limit],
    }


@router.get("/summary")
async def get_dataset_summary(
    verdict: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
) -> dict[str, Any]:
    """Return feasibility dataset statistics, verdict/domain distributions, and filtered sample rows."""
    records = _load_jsonl(_resolve_dataset_dir() / "scopepilot_feasibility_dataset.jsonl")
    verdict_counts = Counter(r.get("verdict", "Unknown") for r in records)
    domain_counts = Counter(r.get("domain", "unknown") for r in records)
    region_counts = Counter(r.get("region", "unknown") for r in records)

    filtered = records
    if verdict and verdict.lower() != "all":
        filtered = [r for r in filtered if str(r.get("verdict", "")).lower() == verdict.lower()]
    if domain and domain.lower() != "all":
        filtered = [r for r in filtered if str(r.get("domain", "")).lower() == domain.lower()]

    return {
        "total_records": len(records),
        "filtered_count": len(filtered),
        "verdict_distribution": dict(verdict_counts),
        "domain_distribution": dict(sorted(domain_counts.items())),
        "region_distribution": dict(sorted(region_counts.items())),
        "available_formats": ["csv", "jsonl"],
        "samples": filtered[:limit],
    }


@router.get("/download")
async def download_dataset(
    dataset: str = Query(default="feasibility", pattern="^(feasibility|effort|requirements|rates)$"),
    format: str = Query(default="csv", pattern="^(csv|jsonl)$"),
) -> FileResponse:
    """Download any bundled dataset (feasibility, effort, requirements, or Stack Overflow 2026 rates)."""
    dataset_dir = _resolve_dataset_dir()
    rel_path, download_name = _DOWNLOAD_ALLOWLIST[(dataset, format)]
    target = (dataset_dir / rel_path).resolve()
    if not target.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dataset file not generated yet. Run ml_training/dataset/ingest_benchmarks.py.",
        )
    media_type = "text/csv; charset=utf-8" if format == "csv" else "application/x-ndjson"
    return FileResponse(path=target, media_type=media_type, filename=download_name)
