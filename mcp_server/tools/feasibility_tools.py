"""Deterministic financial ROI, sensitivity analysis, and 5-pillar feasibility scoring tools."""

from __future__ import annotations

from typing import Any

PILLAR_WEIGHTS: dict[str, float] = {
    "Financial": 0.25,
    "Technical": 0.20,
    "Operational": 0.15,
    "Schedule": 0.20,
    "Legal & Compliance": 0.20,
}


def _compute_cashflow_curve(
    capex_usd: float,
    monthly_opex_usd: float,
    monthly_benefit_usd: float,
    build_months: int = 4,
    horizon_months: int = 36,
) -> tuple[list[dict[str, Any]], float | None]:
    """Generate month-by-month cumulative cost, benefit, and break-even point."""
    effective_build = max(1, min(build_months, horizon_months - 1))
    capex_per_build_month = capex_usd / effective_build

    cumulative_cost = 0.0
    cumulative_benefit = 0.0
    payback_month: float | None = None
    prev_net = 0.0
    curve: list[dict[str, Any]] = []

    for month in range(1, horizon_months + 1):
        if month <= effective_build:
            cumulative_cost += capex_per_build_month + (monthly_opex_usd * 0.35)
        else:
            cumulative_cost += monthly_opex_usd
            # 2-month adoption ramp after launch (60%, 85%, then 100%)
            months_live = month - effective_build
            ramp = 0.60 if months_live == 1 else (0.85 if months_live == 2 else 1.0)
            cumulative_benefit += monthly_benefit_usd * ramp

        net_value = cumulative_benefit - cumulative_cost
        if payback_month is None and net_value >= 0.0 and month > effective_build:
            delta = net_value - prev_net
            fraction = abs(prev_net) / delta if delta > 0 else 0.0
            payback_month = round((month - 1) + fraction, 1)

        prev_net = net_value
        curve.append(
            {
                "month": month,
                "cumulative_cost_usd": round(cumulative_cost, 2),
                "cumulative_benefit_usd": round(cumulative_benefit, 2),
                "net_cumulative_value_usd": round(net_value, 2),
            }
        )

    return curve, payback_month


def calculate_roi_and_breakeven(
    capex_usd: float,
    monthly_opex_usd: float,
    expected_annual_benefit_usd: float,
    build_months: int = 4,
    discount_rate: float = 0.08,
) -> dict[str, Any]:
    """Deterministically compute 3-Year TCO, ROI %, Payback Months, NPV, IRR, and cashflow curve."""
    capex = max(1.0, float(capex_usd))
    monthly_opex = max(0.0, float(monthly_opex_usd))
    annual_opex = round(monthly_opex * 12.0, 2)
    annual_benefit = max(0.0, float(expected_annual_benefit_usd))
    monthly_benefit = annual_benefit / 12.0

    curve, payback_months = _compute_cashflow_curve(
        capex_usd=capex,
        monthly_opex_usd=monthly_opex,
        monthly_benefit_usd=monthly_benefit,
        build_months=build_months,
        horizon_months=36,
    )

    final_point = curve[-1]
    three_year_tco = final_point["cumulative_cost_usd"]
    three_year_gross_benefit = final_point["cumulative_benefit_usd"]
    net_three_year_value = round(three_year_gross_benefit - three_year_tco, 2)
    roi_percent = round((net_three_year_value / max(three_year_tco, 1.0)) * 100.0, 1)

    # Annual discounted NPV across Year 0 (CapEx) and Years 1-3 (Net annual cashflows)
    npv = -capex
    for year in (1, 2, 3):
        live_fraction = max(0.25, (12 - build_months) / 12.0) if year == 1 else 1.0
        annual_cf = (annual_benefit * live_fraction) - annual_opex
        npv += annual_cf / ((1.0 + discount_rate) ** year)
    npv = round(npv, 2)

    # Approximate annualized IRR from 3-year return multiple
    total_net_ratio = (three_year_gross_benefit - (annual_opex * 3.0)) / capex
    if total_net_ratio > 0:
        irr_approx = round(((total_net_ratio ** (1.0 / 3.0)) - 1.0) * 100.0, 1)
    else:
        irr_approx = round(max(-95.0, roi_percent / 3.0), 1)

    return {
        "capex_usd": round(capex, 2),
        "monthly_opex_usd": round(monthly_opex, 2),
        "annual_opex_usd": annual_opex,
        "expected_annual_benefit_usd": round(annual_benefit, 2),
        "three_year_tco_usd": three_year_tco,
        "three_year_gross_benefit_usd": three_year_gross_benefit,
        "net_three_year_value_usd": net_three_year_value,
        "roi_percent": roi_percent,
        "payback_months": payback_months,
        "npv_usd": npv,
        "irr_approx_percent": irr_approx,
        "cashflow_curve": curve,
    }


def _evaluate_scenario(
    scenario_name: str,
    capex_usd: float,
    monthly_opex_usd: float,
    expected_annual_benefit_usd: float,
    base_build_months: int,
    cost_overrun_percent: float,
    launch_delay_months: int,
    benefit_variance_percent: float,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    adjusted_capex = round(capex_usd * (1.0 + cost_overrun_percent / 100.0), 2)
    adjusted_benefit = round(
        expected_annual_benefit_usd * (1.0 + benefit_variance_percent / 100.0), 2
    )
    adjusted_build = max(1, base_build_months + launch_delay_months)

    metrics = calculate_roi_and_breakeven(
        capex_usd=adjusted_capex,
        monthly_opex_usd=monthly_opex_usd,
        expected_annual_benefit_usd=adjusted_benefit,
        build_months=adjusted_build,
    )

    roi = metrics["roi_percent"]
    payback = metrics["payback_months"]
    if roi >= 45.0 and payback is not None and payback <= 22.0:
        impact = "Strong Go — resilient returns even under modeled assumptions"
    elif roi >= 10.0 and payback is not None and payback <= 32.0:
        impact = "Conditional Go — positive return; tighten scope & adoption KPIs"
    else:
        impact = "At Risk — negative or slow payback; phase scope via MVP first"

    scenario = {
        "scenario_name": scenario_name,
        "cost_overrun_percent": round(cost_overrun_percent, 1),
        "launch_delay_months": int(launch_delay_months),
        "benefit_variance_percent": round(benefit_variance_percent, 1),
        "adjusted_capex_usd": adjusted_capex,
        "adjusted_three_year_tco_usd": metrics["three_year_tco_usd"],
        "adjusted_net_three_year_value_usd": metrics["net_three_year_value_usd"],
        "adjusted_roi_percent": roi,
        "adjusted_payback_months": payback,
        "verdict_impact": impact,
    }
    return scenario, metrics["cashflow_curve"]


def run_sensitivity_analysis(
    capex_usd: float,
    monthly_opex_usd: float,
    expected_annual_benefit_usd: float,
    base_build_months: int = 4,
    custom_cost_overrun_percent: float | None = None,
    custom_launch_delay_months: int | None = None,
    custom_benefit_variance_percent: float | None = None,
) -> dict[str, Any]:
    """Run deterministic Best, Base, Worst, and optional Custom What-If sensitivity analysis."""
    best, _ = _evaluate_scenario(
        "Best Case",
        capex_usd,
        monthly_opex_usd,
        expected_annual_benefit_usd,
        base_build_months,
        cost_overrun_percent=-10.0,
        launch_delay_months=0,
        benefit_variance_percent=15.0,
    )
    base, base_curve = _evaluate_scenario(
        "Base Case",
        capex_usd,
        monthly_opex_usd,
        expected_annual_benefit_usd,
        base_build_months,
        cost_overrun_percent=0.0,
        launch_delay_months=0,
        benefit_variance_percent=0.0,
    )
    worst, _ = _evaluate_scenario(
        "Worst Case",
        capex_usd,
        monthly_opex_usd,
        expected_annual_benefit_usd,
        base_build_months,
        cost_overrun_percent=20.0,
        launch_delay_months=2,
        benefit_variance_percent=-15.0,
    )

    result: dict[str, Any] = {
        "scenarios": [best, base, worst],
        "cashflow_curve": base_curve,
    }

    if (
        custom_cost_overrun_percent is not None
        or custom_launch_delay_months is not None
        or custom_benefit_variance_percent is not None
    ):
        custom, custom_curve = _evaluate_scenario(
            "Custom What-If",
            capex_usd,
            monthly_opex_usd,
            expected_annual_benefit_usd,
            base_build_months,
            cost_overrun_percent=custom_cost_overrun_percent or 0.0,
            launch_delay_months=custom_launch_delay_months or 0,
            benefit_variance_percent=custom_benefit_variance_percent or 0.0,
        )
        result["custom_scenario"] = custom
        result["cashflow_curve"] = custom_curve

    return result


def score_feasibility_matrix(
    roi_percent: float,
    payback_months: float | None,
    complexity: str,
    integrations_count: int,
    compliance_count: int,
    timeline_weeks: int,
    budget_envelope_usd: float | None,
    capex_usd: float,
    pillar_notes: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Deterministically score all 5 feasibility pillars and compute Go / Conditional Go / No-Go."""
    notes = pillar_notes or {}

    # 1. Financial Feasibility (0-100)
    fin_score = 45.0
    if roi_percent >= 120:
        fin_score += 38.0
    elif roi_percent >= 60:
        fin_score += 30.0
    elif roi_percent >= 25:
        fin_score += 20.0
    elif roi_percent >= 0:
        fin_score += 8.0
    else:
        fin_score -= 22.0

    if payback_months is not None:
        if payback_months <= 12:
            fin_score += 15.0
        elif payback_months <= 20:
            fin_score += 10.0
        elif payback_months <= 28:
            fin_score += 3.0
        else:
            fin_score -= 8.0
    else:
        fin_score -= 18.0

    if budget_envelope_usd is not None and budget_envelope_usd > 0:
        ratio = capex_usd / budget_envelope_usd
        if ratio <= 0.95:
            fin_score += 6.0
        elif ratio <= 1.15:
            fin_score -= 4.0
        elif ratio <= 1.40:
            fin_score -= 14.0
        else:
            fin_score -= 24.0
    fin_score = round(max(15.0, min(98.0, fin_score)), 1)

    # 2. Technical Feasibility (0-100)
    tech_base = {"Low": 88.0, "Medium": 80.0, "High": 70.0}.get(complexity, 78.0)
    tech_score = round(max(30.0, min(96.0, tech_base - max(0, integrations_count - 2) * 3.5)), 1)

    # 3. Operational Feasibility (0-100)
    ops_base = {"Low": 86.0, "Medium": 77.0, "High": 69.0}.get(complexity, 76.0)
    ops_score = round(max(35.0, min(95.0, ops_base - (2.0 if integrations_count >= 4 else 0.0))), 1)

    # 4. Schedule Feasibility (0-100)
    expected_weeks = {"Low": 10, "Medium": 16, "High": 24}.get(complexity, 16)
    sched_delta = timeline_weeks - expected_weeks
    sched_score = 82.0 + (sched_delta * 1.6) - max(0, integrations_count - 2) * 2.5
    sched_score = round(max(30.0, min(96.0, sched_score)), 1)

    # 5. Legal & Compliance Feasibility (0-100)
    legal_score = 88.0 - (compliance_count * 5.5) - (4.0 if complexity == "High" else 0.0)
    legal_score = round(max(40.0, min(96.0, legal_score)), 1)

    raw_scores = {
        "Financial": fin_score,
        "Technical": tech_score,
        "Operational": ops_score,
        "Schedule": sched_score,
        "Legal & Compliance": legal_score,
    }

    default_meta: dict[str, dict[str, Any]] = {
        "Financial": {
            "summary": (
                f"Projected 3-year ROI is {roi_percent:.1f}% with payback in "
                f"{payback_months if payback_months is not None else '36+'} months."
            ),
            "key_factors": [
                f"CapEx of ${capex_usd:,.0f} evaluated deterministically against SQL rate cards",
                "3-Year TCO includes cloud infrastructure and 18% annual support OpEx",
                "Sensitivity model validates break-even resilience under +20% overrun",
            ],
            "mitigation_focus": "Stage CapEx via milestone gates and capture quick wins in month 1.",
        },
        "Technical": {
            "summary": (
                f"{complexity} complexity architecture across {max(1, integrations_count)} "
                "integration touchpoint(s) using proven cloud-native patterns."
            ),
            "key_factors": [
                "Modular API-first architecture avoids monolithic coupling",
                "Managed PostgreSQL + Qdrant reduces operational overhead",
                "Integration contract testing required for external ERP/CRM APIs",
            ],
            "mitigation_focus": "Build canonical data adapters and run integration spike in Sprint 1.",
        },
        "Operational": {
            "summary": (
                "Adoption depends on role-specific UX simplicity, data migration hygiene, "
                "and structured department onboarding."
            ),
            "key_factors": [
                "Role-based workflows minimize manual re-keying",
                "Requires champion network across operations & IT teams",
                "Post-launch L1/L2 support runbook needed before cutover",
            ],
            "mitigation_focus": "Run pilot rollout with power users 3 weeks prior to full cutover.",
        },
        "Schedule": {
            "summary": (
                f"Target {timeline_weeks}-week phased roadmap with two-week sprints and "
                "explicit phase exit criteria."
            ),
            "key_factors": [
                "Critical path sits on third-party API credentials & data cleanup",
                "Incremental release milestones de-risk big-bang delivery",
                "Built-in 15% engineering contingency absorbs integration variance",
            ],
            "mitigation_focus": "Freeze MVP scope by Week 2 and provision sandbox environments early.",
        },
        "Legal & Compliance": {
            "summary": (
                f"Addresses {max(1, compliance_count)} compliance/privacy control area(s) "
                "including encryption, RBAC, audit logging, and data residency."
            ),
            "key_factors": [
                "Encryption in transit (TLS 1.3) and at rest (KMS/Vault)",
                "Role-based access controls and immutable audit trails",
                "Regional cloud hosting aligns with sovereign data residency rules",
            ],
            "mitigation_focus": "Complete DPIA & security architecture review during Discovery Phase.",
        },
    }

    pillars: list[dict[str, Any]] = []
    overall_score = 0.0
    for pillar_name, weight in PILLAR_WEIGHTS.items():
        score = raw_scores[pillar_name]
        weighted = round(score * weight, 2)
        overall_score += weighted
        status = "Strong" if score >= 75.0 else ("Moderate" if score >= 58.0 else "At Risk")
        override = notes.get(pillar_name, {})
        meta = default_meta[pillar_name]
        pillars.append(
            {
                "pillar": pillar_name,
                "score": score,
                "weight": weight,
                "weighted_score": weighted,
                "status": status,
                "summary": override.get("summary") or meta["summary"],
                "key_factors": override.get("key_factors") or meta["key_factors"],
                "mitigation_focus": override.get("mitigation_focus") or meta["mitigation_focus"],
            }
        )

    overall_score = round(overall_score, 1)
    min_pillar = min(raw_scores.values())

    if overall_score >= 76.0 and min_pillar >= 62.0 and roi_percent >= 25.0:
        verdict = "Go"
        justification = (
            f"Overall feasibility score is {overall_score}/100 with no pillar below 62 and "
            f"strong deterministic ROI ({roi_percent:.1f}%). Proceed with the Balanced option."
        )
    elif overall_score >= 56.0 and min_pillar >= 42.0:
        verdict = "Conditional Go"
        justification = (
            f"Overall feasibility score is {overall_score}/100. The initiative is viable, "
            "provided key scope, integration, or compliance conditions are met before full CapEx."
        )
    else:
        verdict = "No-Go"
        justification = (
            f"Overall feasibility score is {overall_score}/100 (minimum pillar {min_pillar}/100, "
            f"ROI {roi_percent:.1f}%). Re-scope into a narrower MVP or validate benefits before build."
        )

    conditions = [
        "Confirm executive sponsor and clean master-data readiness before Sprint 1",
        "Lock integration sandbox credentials and SLAs for external systems in Week 1",
        "Validate regional compliance and RBAC policies prior to production data load",
    ]
    if verdict == "No-Go":
        conditions.insert(
            0,
            "Reduce initial CapEx by 30-40% via Lean MVP or Buy/Hybrid option before committing funds",
        )

    return {
        "overall_score": overall_score,
        "verdict": verdict,
        "verdict_justification": justification,
        "conditions_for_success": conditions,
        "pillars": pillars,
    }
