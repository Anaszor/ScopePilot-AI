"""Unit tests verifying deterministic financial, budget, sensitivity, RAG, and feasibility MCP tools."""

from __future__ import annotations

import pytest

from mcp_server.tools.budget_tools import calculate_budget_sql, estimate_cloud_cost
from mcp_server.tools.export_tools import trigger_proposal_export
from mcp_server.tools.feasibility_tools import (
    calculate_roi_and_breakeven,
    run_sensitivity_analysis,
    score_feasibility_matrix,
)
from mcp_server.tools.rag_tools import search_past_projects


@pytest.mark.asyncio
async def test_calculate_budget_sql_deterministic_math() -> None:
    role_hours = {
        "Solution Architect": 100,
        "Backend Engineer": 300,
        "Frontend Engineer": 200,
    }
    result = await calculate_budget_sql(
        option_key="balanced",
        region="MENA",
        role_hours=role_hours,
        contingency_percent=15.0,
        monthly_users=500,
    )

    # MENA rates: Architect 115, Backend 82, Frontend 75 -> 11500 + 24600 + 15000 = 51100
    assert result["region"] == "MENA"
    assert result["engineering_capex_usd"] == 51_100.0
    assert result["contingency_usd"] == round(51_100.0 * 0.15, 2)
    assert result["total_capex_usd"] == round(51_100.0 * 1.15, 2)
    assert result["three_year_tco_usd"] == round(
        result["total_capex_usd"] + result["total_monthly_opex_usd"] * 36.0, 2
    )


@pytest.mark.asyncio
async def test_regional_rate_differences() -> None:
    hours = {"Backend Engineer": 200}
    na_budget = await calculate_budget_sql("mvp", "North America", hours, contingency_percent=10.0)
    mena_budget = await calculate_budget_sql("mvp", "MENA", hours, contingency_percent=10.0)
    apac_budget = await calculate_budget_sql("mvp", "APAC", hours, contingency_percent=10.0)

    assert na_budget["total_capex_usd"] > mena_budget["total_capex_usd"] > apac_budget["total_capex_usd"]


@pytest.mark.asyncio
async def test_estimate_cloud_cost_scales_with_tier_and_users() -> None:
    mvp = await estimate_cloud_cost("mvp", monthly_users=200, ai_enabled=False)
    balanced = await estimate_cloud_cost("balanced", monthly_users=5_000, ai_enabled=True)
    enterprise = await estimate_cloud_cost("enterprise", monthly_users=120_000, ai_enabled=True)

    assert mvp["total_monthly_opex_usd"] < balanced["total_monthly_opex_usd"] < enterprise["total_monthly_opex_usd"]
    assert balanced["annual_opex_usd"] == round(balanced["total_monthly_opex_usd"] * 12.0, 2)


def test_calculate_roi_and_breakeven_accuracy() -> None:
    metrics = calculate_roi_and_breakeven(
        capex_usd=150_000.0,
        monthly_opex_usd=3_500.0,
        expected_annual_benefit_usd=240_000.0,
        build_months=4,
    )

    assert len(metrics["cashflow_curve"]) == 36
    assert metrics["roi_percent"] > 50.0
    assert metrics["payback_months"] is not None
    assert 6.0 <= metrics["payback_months"] <= 24.0
    assert metrics["net_three_year_value_usd"] == round(
        metrics["three_year_gross_benefit_usd"] - metrics["three_year_tco_usd"], 2
    )


def test_sensitivity_analysis_monotonic_best_base_worst() -> None:
    res = run_sensitivity_analysis(
        capex_usd=160_000.0,
        monthly_opex_usd=3_200.0,
        expected_annual_benefit_usd=260_000.0,
        base_build_months=4,
        custom_cost_overrun_percent=10.0,
        custom_launch_delay_months=1,
        custom_benefit_variance_percent=-5.0,
    )

    scenarios = {s["scenario_name"]: s for s in res["scenarios"]}
    assert scenarios["Best Case"]["adjusted_roi_percent"] > scenarios["Base Case"]["adjusted_roi_percent"]
    assert scenarios["Base Case"]["adjusted_roi_percent"] > scenarios["Worst Case"]["adjusted_roi_percent"]
    assert res["custom_scenario"]["scenario_name"] == "Custom What-If"
    assert len(res["cashflow_curve"]) == 36


def test_score_feasibility_matrix_verdicts() -> None:
    strong = score_feasibility_matrix(
        roi_percent=140.0,
        payback_months=11.0,
        complexity="Low",
        integrations_count=1,
        compliance_count=1,
        timeline_weeks=12,
        budget_envelope_usd=180_000.0,
        capex_usd=110_000.0,
    )
    assert strong["verdict"] == "Go"
    assert len(strong["pillars"]) == 5
    assert strong["overall_score"] >= 76.0

    weak = score_feasibility_matrix(
        roi_percent=-25.0,
        payback_months=None,
        complexity="High",
        integrations_count=6,
        compliance_count=4,
        timeline_weeks=12,
        budget_envelope_usd=80_000.0,
        capex_usd=300_000.0,
    )
    assert weak["verdict"] in {"Conditional Go", "No-Go"}
    assert weak["overall_score"] < strong["overall_score"]


def test_hybrid_rag_search_blueprints() -> None:
    matches = search_past_projects(
        query="warehouse inventory order fulfillment barcode scanner ERP",
        domain="logistics",
        limit=3,
    )
    assert len(matches) >= 1
    assert matches[0]["blueprint_id"] == "BP-001"
    assert 0.0 <= matches[0]["relevance_score"] <= 1.0


def test_trigger_proposal_export_validation() -> None:
    meta = trigger_proposal_export("prop-12345678", "xlsx", "Warehouse OMS")
    assert meta["format"] == "xlsx"
    assert meta["filename"].endswith(".xlsx")
    with pytest.raises(ValueError):
        trigger_proposal_export("prop-12345678", "docx", "Invalid")
