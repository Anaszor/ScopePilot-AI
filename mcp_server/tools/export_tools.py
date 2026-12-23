"""MCP tool to prepare and validate proposal deliverable exports (PDF, XLSX, JSON)."""

from __future__ import annotations

from datetime import datetime
from typing import Any


def trigger_proposal_export(
    proposal_id: str,
    export_format: str = "pdf",
    project_title: str = "ScopePilot Advisory Proposal",
) -> dict[str, Any]:
    """Return validated export metadata and download endpoint for a generated proposal."""
    fmt = export_format.lower().strip()
    if fmt not in {"pdf", "xlsx", "json"}:
        raise ValueError(f"Unsupported export format '{export_format}'. Expected pdf, xlsx, or json.")

    safe_slug = "".join(ch if ch.isalnum() else "_" for ch in project_title.lower()).strip("_")[:48]
    safe_slug = safe_slug or "scopepilot_proposal"
    media_types = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "json": "application/json",
    }

    return {
        "proposal_id": proposal_id,
        "format": fmt,
        "filename": f"{safe_slug}_{proposal_id[:8]}.{fmt}",
        "media_type": media_types[fmt],
        "download_url": f"/api/proposals/{proposal_id}/export?format={fmt}",
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "status": "ready",
    }
