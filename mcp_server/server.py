"""Standalone FastMCP server exposing ScopePilot AI deterministic & RAG tools."""

from __future__ import annotations

import argparse
import inspect
import logging
import os
import sys
from pathlib import Path
from typing import Any

# Ensure both monorepo root and backend are importable
_ROOT_DIR = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _ROOT_DIR / "backend"
for path in (_ROOT_DIR, _BACKEND_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from mcp.server.fastmcp import FastMCP

from mcp_server.tools.budget_tools import calculate_budget_sql, estimate_cloud_cost
from mcp_server.tools.export_tools import trigger_proposal_export
from mcp_server.tools.feasibility_tools import (
    calculate_roi_and_breakeven,
    run_sensitivity_analysis,
    score_feasibility_matrix,
)
from mcp_server.tools.rag_tools import search_past_projects

logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="ScopePilot-MCP",
    instructions=(
        "Deterministic financial modeling, SQL rate-card budgeting, cloud OpEx estimation, "
        "5-pillar feasibility scoring, hybrid Qdrant RAG search, and deliverable export tools."
    ),
)


@mcp.tool(name="search_past_projects")
def tool_search_past_projects(
    query: str,
    domain: str | None = None,
    complexity: str | None = None,
    region: str | None = None,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Search similar historical project blueprints via hybrid dense + BM25 Qdrant search."""
    return search_past_projects(
        query=query,
        domain=domain,
        complexity=complexity,
        region=region,
        limit=limit,
    )


@mcp.tool(name="calculate_budget_sql")
async def tool_calculate_budget_sql(
    option_key: str,
    region: str,
    role_hours: dict[str, int],
    contingency_percent: float = 15.0,
    monthly_users: int = 1_000,
    ai_enabled: bool = True,
    high_availability: bool = False,
) -> dict[str, Any]:
    """Deterministically calculate CapEx, monthly OpEx, and 3-Year TCO from SQL rate cards."""
    return await calculate_budget_sql(
        option_key=option_key,
        region=region,
        role_hours=role_hours,
        contingency_percent=contingency_percent,
        monthly_users=monthly_users,
        ai_enabled=ai_enabled,
        high_availability=high_availability,
    )


@mcp.tool(name="estimate_cloud_cost")
async def tool_estimate_cloud_cost(
    option_key: str = "balanced",
    monthly_users: int = 1_000,
    ai_enabled: bool = True,
    high_availability: bool = False,
) -> dict[str, Any]:
    """Deterministically estimate monthly and annual cloud OpEx."""
    return await estimate_cloud_cost(
        option_key=option_key,
        monthly_users=monthly_users,
        ai_enabled=ai_enabled,
        high_availability=high_availability,
    )


@mcp.tool(name="calculate_roi_and_breakeven")
def tool_calculate_roi_and_breakeven(
    capex_usd: float,
    monthly_opex_usd: float,
    expected_annual_benefit_usd: float,
    build_months: int = 4,
    discount_rate: float = 0.08,
) -> dict[str, Any]:
    """Deterministically compute ROI %, Payback Months, 3-Year TCO, NPV, IRR, and cashflow curve."""
    return calculate_roi_and_breakeven(
        capex_usd=capex_usd,
        monthly_opex_usd=monthly_opex_usd,
        expected_annual_benefit_usd=expected_annual_benefit_usd,
        build_months=build_months,
        discount_rate=discount_rate,
    )


@mcp.tool(name="run_sensitivity_analysis")
def tool_run_sensitivity_analysis(
    capex_usd: float,
    monthly_opex_usd: float,
    expected_annual_benefit_usd: float,
    base_build_months: int = 4,
    custom_cost_overrun_percent: float | None = None,
    custom_launch_delay_months: int | None = None,
    custom_benefit_variance_percent: float | None = None,
) -> dict[str, Any]:
    """Deterministically evaluate Best, Base, Worst, and Custom What-If sensitivity scenarios."""
    return run_sensitivity_analysis(
        capex_usd=capex_usd,
        monthly_opex_usd=monthly_opex_usd,
        expected_annual_benefit_usd=expected_annual_benefit_usd,
        base_build_months=base_build_months,
        custom_cost_overrun_percent=custom_cost_overrun_percent,
        custom_launch_delay_months=custom_launch_delay_months,
        custom_benefit_variance_percent=custom_benefit_variance_percent,
    )


@mcp.tool(name="score_feasibility_matrix")
def tool_score_feasibility_matrix(
    roi_percent: float,
    payback_months: float | None,
    complexity: str,
    integrations_count: int,
    compliance_count: int,
    timeline_weeks: int,
    budget_envelope_usd: float | None,
    capex_usd: float,
    pillar_notes: dict[str, dict[str, Any]] | None = None,
    requested_timeline_weeks: int | None = None,
    operational_risk_penalty: float = 0.0,
) -> dict[str, Any]:
    """Deterministically score the 5 feasibility pillars and derive Go / Conditional Go / No-Go."""
    return score_feasibility_matrix(
        roi_percent=roi_percent,
        payback_months=payback_months,
        complexity=complexity,
        integrations_count=integrations_count,
        compliance_count=compliance_count,
        timeline_weeks=timeline_weeks,
        budget_envelope_usd=budget_envelope_usd,
        capex_usd=capex_usd,
        pillar_notes=pillar_notes,
        requested_timeline_weeks=requested_timeline_weeks,
        operational_risk_penalty=operational_risk_penalty,
    )


@mcp.tool(name="trigger_proposal_export")
def tool_trigger_proposal_export(
    proposal_id: str,
    export_format: str = "pdf",
    project_title: str = "ScopePilot Advisory Proposal",
) -> dict[str, Any]:
    """Validate and prepare proposal export metadata for PDF, XLSX, or JSON downloads."""
    return trigger_proposal_export(
        proposal_id=proposal_id,
        export_format=export_format,
        project_title=project_title,
    )


TOOL_REGISTRY: dict[str, Any] = {
    "search_past_projects": tool_search_past_projects,
    "calculate_budget_sql": tool_calculate_budget_sql,
    "estimate_cloud_cost": tool_estimate_cloud_cost,
    "calculate_roi_and_breakeven": tool_calculate_roi_and_breakeven,
    "run_sensitivity_analysis": tool_run_sensitivity_analysis,
    "score_feasibility_matrix": tool_score_feasibility_matrix,
    "trigger_proposal_export": tool_trigger_proposal_export,
}


def build_http_app() -> Any:
    """Build combined FastAPI + FastMCP SSE HTTP ASGI application for container deployment."""
    from fastapi import FastAPI, HTTPException

    api = FastAPI(title="ScopePilot FastMCP Server", version="1.0.0")

    @api.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "healthy",
            "server": "ScopePilot-MCP",
            "tools": sorted(TOOL_REGISTRY.keys()),
        }

    @api.post("/tools/{tool_name}")
    async def invoke_tool(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        fn = TOOL_REGISTRY.get(tool_name)
        if fn is None:
            raise HTTPException(status_code=404, detail=f"Unknown MCP tool: {tool_name}")
        try:
            result = fn(**payload)
            if inspect.isawaitable(result):
                result = await result
            return {"tool": tool_name, "result": result}
        except TypeError as exc:
            raise HTTPException(status_code=422, detail=f"Invalid arguments: {exc}") from exc
        except Exception as exc:
            logger.exception("MCP tool '%s' execution error", tool_name)
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    # Mount standard FastMCP SSE transport under /mcp
    if hasattr(mcp, "sse_app"):
        api.mount("/mcp", mcp.sse_app())

    return api


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ScopePilot standalone FastMCP server.")
    parser.add_argument(
        "--transport",
        choices=["http", "sse", "stdio"],
        default=os.getenv("MCP_TRANSPORT", "http"),
        help="Transport mode: http (FastAPI + FastMCP SSE), sse (pure FastMCP SSE), or stdio.",
    )
    parser.add_argument("--host", default=os.getenv("MCP_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("MCP_PORT", "8001")))
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)
    if args.transport == "stdio":
        mcp.run(transport="stdio")
    elif args.transport == "sse":
        mcp.settings.host = args.host
        mcp.settings.port = args.port
        mcp.run(transport="sse")
    else:
        import uvicorn

        uvicorn.run(build_http_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
