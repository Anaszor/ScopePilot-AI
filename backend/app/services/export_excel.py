"""Styled multi-sheet Excel (.xlsx) advisory workbook generator powered by OpenPyXL."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.schemas.proposal import ProposalReport

HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
ZEBRA_FILL = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
BODY_FONT = Font(name="Calibri", size=10, color="1E293B")
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)

CURRENCY_FMT = "$#,##0"
PERCENT_FMT = "0.0%"


def _style_table(ws: Worksheet, header_row: int, max_row: int, max_col: int) -> None:
    for col in range(1, max_col + 1):
        cell = ws.cell(row=header_row, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    for row in range(header_row + 1, max_row + 1):
        fill = ZEBRA_FILL if row % 2 == 0 else None
        for col in range(1, max_col + 1):
            cell = ws.cell(row=row, column=col)
            cell.font = BODY_FONT
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = THIN_BORDER
            if fill is not None:
                cell.fill = fill


def _auto_fit_columns(ws: Worksheet, max_width: int = 48) -> None:
    for col_cells in ws.columns:
        max_len = 12
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            val = str(cell.value or "")
            longest_line = max((len(line) for line in val.splitlines()), default=0)
            max_len = max(max_len, min(max_width, longest_line + 4))
        ws.column_dimensions[col_letter].width = max_len


def generate_proposal_excel(report: ProposalReport) -> bytes:
    """Build a 7-sheet formatted Excel workbook for the executive advisory report."""
    wb = Workbook()

    # 1. Overview Sheet
    ws_over = wb.active
    assert ws_over is not None
    ws_over.title = "Overview"
    ws_over["A1"] = f"ScopePilot AI — Executive Advisory Report: {report.project_title}"
    ws_over["A1"].font = TITLE_FONT
    ws_over.merge_cells("A1:D1")

    overview_rows = [
        ("Metric", "Value", "Context"),
        ("Proposal ID", report.proposal_id, f"Generated {report.created_at.strftime('%Y-%m-%d %H:%M UTC')}"),
        ("Domain / Complexity", f"{report.discovery_context.domain} ({report.discovery_context.complexity})", f"Region: {report.discovery_context.region}"),
        ("Feasibility Verdict", report.feasibility.verdict, f"Weighted Score: {report.feasibility.overall_score:.1f} / 100"),
        ("Recommended Option", report.recommended_option_key.upper(), f"Build vs Buy: {report.build_vs_buy.recommended_strategy}"),
        ("Recommended CapEx (USD)", report.financials.capex_usd, "Deterministic SQL rate-card total incl. contingency"),
        ("Monthly OpEx (USD)", report.financials.monthly_opex_usd, "Cloud infrastructure + support & maintenance"),
        ("3-Year TCO (USD)", report.financials.three_year_tco_usd, "CapEx + 36 months operational spend"),
        ("Expected Annual Benefit (USD)", report.financials.expected_annual_benefit_usd, "Estimated annual operational efficiency / value lift"),
        ("Net 3-Year Value (USD)", report.financials.net_three_year_value_usd, "3-Year gross benefits minus 3-Year TCO"),
        ("3-Year ROI", report.financials.roi_percent / 100.0, "Deterministic return on 3-year total investment"),
        ("Payback Period (Months)", report.financials.payback_months or "36+", "Break-even month including adoption ramp"),
        ("Executive Summary", report.executive_summary, report.feasibility.verdict_justification),
    ]
    for r_idx, row_vals in enumerate(overview_rows, start=3):
        for c_idx, val in enumerate(row_vals, start=1):
            ws_over.cell(row=r_idx, column=c_idx, value=val)
    _style_table(ws_over, 3, 3 + len(overview_rows) - 1, 3)
    for row_num in (8, 9, 10, 11, 12):
        ws_over.cell(row=row_num, column=2).number_format = CURRENCY_FMT
    ws_over.cell(row=13, column=2).number_format = PERCENT_FMT
    _auto_fit_columns(ws_over, max_width=64)

    # 2. Delivery Options & Build vs Buy Sheet
    ws_opts = wb.create_sheet("Options")
    opt_headers = [
        "Option",
        "Recommended",
        "Timeline (Weeks)",
        "Team Size",
        "Engineering CapEx",
        "Contingency",
        "Total CapEx",
        "Monthly OpEx",
        "3-Year TCO",
        "Architecture Summary",
    ]
    ws_opts.append(opt_headers)
    for opt in report.delivery_options:
        ws_opts.append(
            [
                opt.name,
                "Yes" if opt.recommended else "No",
                opt.timeline_weeks,
                opt.team_size,
                opt.budget.engineering_capex_usd,
                opt.budget.contingency_usd,
                opt.budget.total_capex_usd,
                opt.budget.total_monthly_opex_usd,
                opt.budget.three_year_tco_usd,
                opt.architecture_summary,
            ]
        )
    _style_table(ws_opts, 1, 1 + len(report.delivery_options), len(opt_headers))
    for r in range(2, 2 + len(report.delivery_options)):
        for c in (5, 6, 7, 8, 9):
            ws_opts.cell(row=r, column=c).number_format = CURRENCY_FMT

    bvb_start = 3 + len(report.delivery_options)
    ws_opts.cell(row=bvb_start, column=1, value="Build vs. Buy vs. Hybrid Comparison").font = TITLE_FONT
    bvb_headers = ["Strategy", "3-Yr Est. Cost", "Time-to-Value (Wks)", "Summary", "Pros", "Cons", "Best When"]
    for c_idx, h in enumerate(bvb_headers, start=1):
        ws_opts.cell(row=bvb_start + 1, column=c_idx, value=h)
    for idx, item in enumerate(report.build_vs_buy.options, start=bvb_start + 2):
        ws_opts.cell(row=idx, column=1, value=item.strategy)
        ws_opts.cell(row=idx, column=2, value=item.estimated_3yr_cost_usd).number_format = CURRENCY_FMT
        ws_opts.cell(row=idx, column=3, value=item.time_to_value_weeks)
        ws_opts.cell(row=idx, column=4, value=item.summary)
        ws_opts.cell(row=idx, column=5, value="; ".join(item.pros))
        ws_opts.cell(row=idx, column=6, value="; ".join(item.cons))
        ws_opts.cell(row=idx, column=7, value=item.best_when)
    _style_table(ws_opts, bvb_start + 1, bvb_start + 1 + len(report.build_vs_buy.options), len(bvb_headers))
    _auto_fit_columns(ws_opts)

    # 3. Budget Breakdown Sheet
    ws_bud = wb.create_sheet("Budget Breakdown")
    rec_opt = next(
        (o for o in report.delivery_options if o.option_key == report.recommended_option_key),
        report.delivery_options[0],
    )
    bud_headers = ["Role", "Region", "Hourly Rate (USD)", "Hours", "Subtotal (USD)"]
    ws_bud.append(bud_headers)
    for r_idx, role in enumerate(rec_opt.budget.roles, start=2):
        ws_bud.append(
            [
                role.role,
                role.region,
                role.hourly_rate_usd,
                role.hours,
                f"=C{r_idx}*D{r_idx}",
            ]
        )
    last_role_row = 1 + len(rec_opt.budget.roles)
    ws_bud.append(["Engineering Subtotal", "", "", f"=SUM(D2:D{last_role_row})", f"=SUM(E2:E{last_role_row})"])
    ws_bud.append(
        [
            f"Contingency ({rec_opt.budget.contingency_percent:.0f}%)",
            "",
            "",
            "",
            rec_opt.budget.contingency_usd,
        ]
    )
    ws_bud.append(["Total CapEx (USD)", "", "", "", rec_opt.budget.total_capex_usd])
    _style_table(ws_bud, 1, last_role_row + 3, len(bud_headers))
    for r in range(2, last_role_row + 4):
        ws_bud.cell(row=r, column=3).number_format = CURRENCY_FMT
        ws_bud.cell(row=r, column=5).number_format = CURRENCY_FMT
    _auto_fit_columns(ws_bud)

    # 4. Feasibility Scorecard Sheet
    ws_feas = wb.create_sheet("Feasibility Scorecard")
    feas_headers = ["Pillar", "Score (/100)", "Weight", "Weighted Score", "Status", "Summary", "Mitigation Focus"]
    ws_feas.append(feas_headers)
    for pillar in report.feasibility.pillars:
        ws_feas.append(
            [
                pillar.pillar,
                pillar.score,
                pillar.weight,
                pillar.weighted_score,
                pillar.status,
                pillar.summary,
                pillar.mitigation_focus,
            ]
        )
    ws_feas.append(
        [
            "OVERALL VERDICT",
            report.feasibility.overall_score,
            1.0,
            report.feasibility.overall_score,
            report.feasibility.verdict,
            report.feasibility.verdict_justification,
            "; ".join(report.feasibility.conditions_for_success),
        ]
    )
    _style_table(ws_feas, 1, 2 + len(report.feasibility.pillars), len(feas_headers))
    for r in range(2, 3 + len(report.feasibility.pillars)):
        ws_feas.cell(row=r, column=3).number_format = PERCENT_FMT
    _auto_fit_columns(ws_feas)

    # 5. Timeline Sheet
    ws_time = wb.create_sheet("Timeline")
    time_headers = [
        "Phase #",
        "Phase Name",
        "Start Week",
        "End Week",
        "Duration (Wks)",
        "Deliverables",
        "Exit Criteria",
        "Critical Path Risk",
    ]
    ws_time.append(time_headers)
    for phase in report.roadmap:
        ws_time.append(
            [
                phase.phase_number,
                phase.name,
                phase.start_week,
                phase.end_week,
                phase.duration_weeks,
                "\n".join(f"- {d}" for d in phase.deliverables),
                phase.exit_criteria,
                phase.critical_path_risk,
            ]
        )
    _style_table(ws_time, 1, 1 + len(report.roadmap), len(time_headers))
    _auto_fit_columns(ws_time)

    # 6. Risks, Gaps & Quick Wins Sheet
    ws_risk = wb.create_sheet("Risks")
    risk_headers = ["ID", "Category", "Risk Description", "Likelihood", "Impact", "Severity", "Mitigation", "Owner"]
    ws_risk.append(risk_headers)
    for risk in report.risks:
        ws_risk.append(
            [
                risk.id,
                risk.category,
                risk.risk,
                risk.likelihood,
                risk.impact,
                risk.severity,
                risk.mitigation,
                risk.owner,
            ]
        )
    _style_table(ws_risk, 1, 1 + len(report.risks), len(risk_headers))

    gap_start = 3 + len(report.risks)
    ws_risk.cell(row=gap_start, column=1, value="Gap Analysis (Client Blind Spots)").font = TITLE_FONT
    gap_headers = ["Category", "Gap Title", "Severity", "Why Missing Hurts", "Recommended Action"]
    for c_idx, h in enumerate(gap_headers, start=1):
        ws_risk.cell(row=gap_start + 1, column=c_idx, value=h)
    for r_offset, gap in enumerate(report.gap_analysis, start=gap_start + 2):
        ws_risk.cell(row=r_offset, column=1, value=gap.category)
        ws_risk.cell(row=r_offset, column=2, value=gap.title)
        ws_risk.cell(row=r_offset, column=3, value=gap.severity)
        ws_risk.cell(row=r_offset, column=4, value=gap.why_missing_hurts)
        ws_risk.cell(row=r_offset, column=5, value=gap.recommended_action)
    _style_table(ws_risk, gap_start + 1, gap_start + 1 + len(report.gap_analysis), len(gap_headers))
    _auto_fit_columns(ws_risk)

    # 7. Sensitivity Scenarios Sheet
    ws_sens = wb.create_sheet("Sensitivity Scenarios")
    sens_headers = [
        "Scenario",
        "Cost Overrun %",
        "Launch Delay (Mo)",
        "Benefit Variance %",
        "Adjusted CapEx",
        "Adjusted 3-Yr TCO",
        "Adjusted Net 3-Yr Value",
        "Adjusted ROI",
        "Payback (Mo)",
        "Verdict Impact",
    ]
    ws_sens.append(sens_headers)
    for sc in report.sensitivity_scenarios:
        ws_sens.append(
            [
                sc.scenario_name,
                sc.cost_overrun_percent / 100.0,
                sc.launch_delay_months,
                sc.benefit_variance_percent / 100.0,
                sc.adjusted_capex_usd,
                sc.adjusted_three_year_tco_usd,
                sc.adjusted_net_three_year_value_usd,
                sc.adjusted_roi_percent / 100.0,
                sc.adjusted_payback_months if sc.adjusted_payback_months is not None else "36+",
                sc.verdict_impact,
            ]
        )
    _style_table(ws_sens, 1, 1 + len(report.sensitivity_scenarios), len(sens_headers))
    for r in range(2, 2 + len(report.sensitivity_scenarios)):
        ws_sens.cell(row=r, column=2).number_format = PERCENT_FMT
        ws_sens.cell(row=r, column=4).number_format = PERCENT_FMT
        ws_sens.cell(row=r, column=5).number_format = CURRENCY_FMT
        ws_sens.cell(row=r, column=6).number_format = CURRENCY_FMT
        ws_sens.cell(row=r, column=7).number_format = CURRENCY_FMT
        ws_sens.cell(row=r, column=8).number_format = PERCENT_FMT
    _auto_fit_columns(ws_sens)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
