"""Dataset Explorer & Download API exposing ScopePilot's 1,200-row feasibility dataset."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

router = APIRouter(prefix="/api/dataset", tags=["Dataset"])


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
        if (path / "scopepilot_feasibility_dataset.jsonl").is_file():
            return path
    return candidates[0]


def _load_records() -> list[dict[str, Any]]:
    jsonl_path = _resolve_dataset_dir() / "scopepilot_feasibility_dataset.jsonl"
    if not jsonl_path.is_file():
        return []
    records: list[dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


@router.get("/summary")
async def get_dataset_summary(
    verdict: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
) -> dict[str, Any]:
    """Return dataset statistics, verdict/domain distributions, and filtered sample rows."""
    records = _load_records()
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
    format: str = Query(default="csv", pattern="^(csv|jsonl)$"),
) -> FileResponse:
    """Download the complete 1,200-row ScopePilot feasibility dataset as CSV or JSONL."""
    dataset_dir = _resolve_dataset_dir()
    filename = (
        "scopepilot_feasibility_dataset.csv"
        if format == "csv"
        else "scopepilot_feasibility_dataset.jsonl"
    )
    target = dataset_dir / filename
    if not target.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dataset file not generated yet. Run ml_training/dataset/generate_dataset.py.",
        )
    media_type = "text/csv; charset=utf-8" if format == "csv" else "application/x-ndjson"
    return FileResponse(path=target, media_type=media_type, filename=filename)
