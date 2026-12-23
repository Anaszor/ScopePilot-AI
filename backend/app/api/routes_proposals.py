"""Proposal listing, detail retrieval, and live What-If sensitivity analysis routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Proposal
from app.db.session import get_db
from app.schemas.proposal import (
    PaybackPoint,
    ProposalReport,
    ProposalSummaryDTO,
    SensitivityRequest,
    SensitivityResponse,
    SensitivityScenario,
)
from app.services.mcp_client import get_mcp_client

router = APIRouter(prefix="/api/proposals", tags=["Proposals"])


@router.get("", response_model=list[ProposalSummaryDTO])
async def list_proposals(db: AsyncSession = Depends(get_db)) -> list[ProposalSummaryDTO]:
    """List generated ScopePilot advisory proposals ordered by newest first."""
    res = await db.execute(select(Proposal).order_by(desc(Proposal.created_at)).limit(50))
    rows = res.scalars().all()
    return [
        ProposalSummaryDTO(
            proposal_id=row.id,
            session_id=row.session_id,
            project_title=row.project_title,
            domain=row.domain,
            complexity=row.complexity,
            verdict=row.verdict,  # type: ignore[arg-type]
            overall_score=row.overall_score,
            recommended_capex_usd=row.recommended_capex_usd,
            roi_percent=row.roi_percent,
            payback_months=row.payback_months,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/{proposal_id}", response_model=ProposalReport)
async def get_proposal(
    proposal_id: str, db: AsyncSession = Depends(get_db)
) -> ProposalReport:
    """Return the complete ProposalReport JSON for a given proposal ID."""
    res = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Proposal '{proposal_id}' not found.")
    return ProposalReport(**row.report_json)


@router.post("/{proposal_id}/sensitivity", response_model=SensitivityResponse)
async def recalculate_sensitivity(
    proposal_id: str,
    payload: SensitivityRequest,
    db: AsyncSession = Depends(get_db),
) -> SensitivityResponse:
    """Re-run deterministic What-If sensitivity math via MCP tools for interactive UI sliders."""
    res = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Proposal '{proposal_id}' not found.")

    report = ProposalReport(**row.report_json)
    opt_key = payload.option_key or report.recommended_option_key
    option = next(
        (o for o in report.delivery_options if o.option_key == opt_key),
        report.delivery_options[0],
    )

    build_months = max(2, round(option.timeline_weeks / 4.3))
    mcp = get_mcp_client()
    result = await mcp.call_tool(
        "run_sensitivity_analysis",
        {
            "capex_usd": option.budget.total_capex_usd,
            "monthly_opex_usd": option.budget.total_monthly_opex_usd,
            "expected_annual_benefit_usd": report.financials.expected_annual_benefit_usd,
            "base_build_months": build_months,
            "custom_cost_overrun_percent": payload.cost_overrun_percent,
            "custom_launch_delay_months": payload.launch_delay_months,
            "custom_benefit_variance_percent": payload.benefit_variance_percent,
        },
    )

    return SensitivityResponse(
        proposal_id=proposal_id,
        option_key=option.option_key,
        custom_scenario=SensitivityScenario(**result["custom_scenario"]),
        standard_scenarios=[SensitivityScenario(**s) for s in result["scenarios"]],
        updated_cashflow_curve=[PaybackPoint(**pt) for pt in result["cashflow_curve"]],
    )
