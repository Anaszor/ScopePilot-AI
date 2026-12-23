"""Proposal deliverable export endpoints: Executive PDF, multi-sheet Excel (.xlsx), and JSON."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Proposal
from app.db.session import get_db
from app.schemas.proposal import ProposalReport
from app.services.export_excel import generate_proposal_excel
from app.services.export_pdf import generate_proposal_pdf
from app.services.mcp_client import get_mcp_client

router = APIRouter(prefix="/api/proposals", tags=["Export"])


@router.get("/{proposal_id}/export")
async def export_proposal(
    proposal_id: str,
    format: Literal["pdf", "xlsx", "json"] = Query(default="pdf"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Export an advisory proposal as a styled PDF report, multi-sheet Excel workbook, or JSON."""
    res = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Proposal '{proposal_id}' not found.")

    report = ProposalReport(**row.report_json)
    mcp = get_mcp_client()
    export_meta = await mcp.call_tool(
        "trigger_proposal_export",
        {
            "proposal_id": proposal_id,
            "export_format": format,
            "project_title": report.project_title,
        },
    )
    filename = export_meta["filename"]

    if format == "json":
        return JSONResponse(
            content=report.model_dump(mode="json"),
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    if format == "pdf":
        pdf_bytes = generate_proposal_pdf(report)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    xlsx_bytes = generate_proposal_excel(report)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
