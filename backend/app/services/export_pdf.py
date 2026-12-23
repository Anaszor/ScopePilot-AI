"""Executive Advisory PDF report generator powered by ReportLab."""

from __future__ import annotations

import re
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.proposal import ProposalReport

NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
ACCENT = colors.HexColor("#1D4ED8")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
GO_GREEN = colors.HexColor("#15803D")
WARN_AMBER = colors.HexColor("#B45309")
NOGO_RED = colors.HexColor("#B91C1C")


def _clean_md(text: str) -> str:
    """Convert basic markdown bold markers into ReportLab XML bold tags safely."""
    safe = escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)


def _verdict_color(verdict: str) -> colors.Color:
    if verdict == "Go":
        return GO_GREEN
    if verdict == "Conditional Go":
        return WARN_AMBER
    return NOGO_RED


def generate_proposal_pdf(report: ProposalReport) -> bytes:
    """Render a clean, executive-grade PDF advisory report from a ProposalReport."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title=f"ScopePilot AI — {report.project_title}",
        author="ScopePilot AI Multi-Agent Advisory Platform",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SPTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=19,
        leading=23,
        textColor=colors.white,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "SPSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#CBD5E1"),
    )
    h2_style = ParagraphStyle(
        "SPH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "SPBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=13.5,
        textColor=SLATE,
        spaceAfter=5,
    )
    cell_style = ParagraphStyle(
        "SPCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=11,
        textColor=SLATE,
    )
    cell_bold = ParagraphStyle(
        "SPCellBold",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=NAVY,
    )

    story: list[object] = []

    # Cover Header Banner
    header_data = [
        [
            Paragraph(f"ScopePilot AI Executive Advisory Report<br/>{escape(report.project_title)}", title_style),
        ],
        [
            Paragraph(
                f"Domain: {escape(report.discovery_context.domain.replace('_', ' ').title())}  |  "
                f"Complexity: {escape(report.discovery_context.complexity)}  |  "
                f"Region: {escape(report.discovery_context.region)}  |  "
                f"Generated: {report.created_at.strftime('%Y-%m-%d %H:%M UTC')}",
                subtitle_style,
            )
        ],
    ]
    header_table = Table(header_data, colWidths=[17.8 * cm])
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 12),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 0.4 * cm))

    # Verdict & KPI Summary Strip
    verdict_col = _verdict_color(report.feasibility.verdict)
    payback_str = (
        f"{report.financials.payback_months:.1f} mo"
        if report.financials.payback_months is not None
        else "36+ mo"
    )
    kpi_data = [
        [
            Paragraph("<b>VERDICT</b>", cell_style),
            Paragraph("<b>FEASIBILITY</b>", cell_style),
            Paragraph("<b>RECOMMENDED CAPEX</b>", cell_style),
            Paragraph("<b>3-YEAR ROI</b>", cell_style),
            Paragraph("<b>PAYBACK</b>", cell_style),
        ],
        [
            Paragraph(
                f'<font color="{verdict_col.hexval()}"><b>{escape(report.feasibility.verdict)}</b></font>',
                ParagraphStyle("KPIVal", parent=body_style, fontSize=11, fontName="Helvetica-Bold"),
            ),
            Paragraph(f"<b>{report.feasibility.overall_score:.1f} / 100</b>", cell_bold),
            Paragraph(f"<b>${report.financials.capex_usd:,.0f}</b>", cell_bold),
            Paragraph(f"<b>{report.financials.roi_percent:.1f}%</b>", cell_bold),
            Paragraph(f"<b>{payback_str}</b>", cell_bold),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[3.5 * cm, 3.2 * cm, 4.3 * cm, 3.4 * cm, 3.4 * cm])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 0.35 * cm))

    # 1. Executive Summary
    story.append(Paragraph("1. Executive Summary", h2_style))
    story.append(Paragraph(_clean_md(report.executive_summary), body_style))
    story.append(Paragraph(_clean_md(report.feasibility.verdict_justification), body_style))

    # 2. Delivery Options Comparison
    story.append(Paragraph("2. Strategic Delivery Options", h2_style))
    opt_rows = [
        [
            Paragraph("<b>Option</b>", cell_bold),
            Paragraph("<b>Timeline</b>", cell_bold),
            Paragraph("<b>Team</b>", cell_bold),
            Paragraph("<b>CapEx (USD)</b>", cell_bold),
            Paragraph("<b>Monthly OpEx</b>", cell_bold),
            Paragraph("<b>3-Year TCO</b>", cell_bold),
        ]
    ]
    for opt in report.delivery_options:
        label = f"{opt.name} *" if opt.recommended else opt.name
        opt_rows.append(
            [
                Paragraph(escape(label), cell_bold if opt.recommended else cell_style),
                Paragraph(f"{opt.timeline_weeks} wks", cell_style),
                Paragraph(f"{opt.team_size} FTE", cell_style),
                Paragraph(f"${opt.budget.total_capex_usd:,.0f}", cell_style),
                Paragraph(f"${opt.budget.total_monthly_opex_usd:,.0f}/mo", cell_style),
                Paragraph(f"${opt.budget.three_year_tco_usd:,.0f}", cell_style),
            ]
        )
    opt_table = Table(opt_rows, colWidths=[5.1 * cm, 2.0 * cm, 1.8 * cm, 2.9 * cm, 3.0 * cm, 3.0 * cm])
    opt_table.setStyle(_standard_table_style())
    story.append(opt_table)
    story.append(Spacer(1, 0.25 * cm))

    # 3. Build vs Buy vs Hybrid
    story.append(
        Paragraph(
            f"3. Build vs. Buy vs. Hybrid (Recommended: {escape(report.build_vs_buy.recommended_strategy)})",
            h2_style,
        )
    )
    story.append(Paragraph(_clean_md(report.build_vs_buy.rationale), body_style))
    bvb_rows = [
        [
            Paragraph("<b>Strategy</b>", cell_bold),
            Paragraph("<b>3-Yr Cost</b>", cell_bold),
            Paragraph("<b>Time-to-Value</b>", cell_bold),
            Paragraph("<b>Key Pros & Tradeoffs</b>", cell_bold),
        ]
    ]
    for item in report.build_vs_buy.options:
        bvb_rows.append(
            [
                Paragraph(escape(item.strategy), cell_bold),
                Paragraph(f"${item.estimated_3yr_cost_usd:,.0f}", cell_style),
                Paragraph(f"{item.time_to_value_weeks} wks", cell_style),
                Paragraph(
                    f"<b>Pros:</b> {escape('; '.join(item.pros[:2]))}<br/>"
                    f"<b>Cons:</b> {escape('; '.join(item.cons[:2]))}",
                    cell_style,
                ),
            ]
        )
    bvb_table = Table(bvb_rows, colWidths=[2.4 * cm, 2.7 * cm, 2.5 * cm, 10.2 * cm])
    bvb_table.setStyle(_standard_table_style())
    story.append(bvb_table)

    # 4. 5-Pillar Feasibility Scorecard
    story.append(Paragraph("4. 5-Pillar Feasibility Study", h2_style))
    feas_rows = [
        [
            Paragraph("<b>Pillar</b>", cell_bold),
            Paragraph("<b>Score</b>", cell_bold),
            Paragraph("<b>Weight</b>", cell_bold),
            Paragraph("<b>Status</b>", cell_bold),
            Paragraph("<b>Executive Assessment</b>", cell_bold),
        ]
    ]
    for pillar in report.feasibility.pillars:
        feas_rows.append(
            [
                Paragraph(escape(pillar.pillar), cell_bold),
                Paragraph(f"{pillar.score:.1f}/100", cell_style),
                Paragraph(f"{int(pillar.weight * 100)}%", cell_style),
                Paragraph(escape(pillar.status), cell_style),
                Paragraph(escape(pillar.summary), cell_style),
            ]
        )
    feas_table = Table(feas_rows, colWidths=[3.3 * cm, 2.0 * cm, 1.7 * cm, 2.1 * cm, 8.7 * cm])
    feas_table.setStyle(_standard_table_style())
    story.append(feas_table)

    # 5. Sensitivity Analysis
    story.append(Paragraph("5. Financial Sensitivity Analysis (What-If Scenarios)", h2_style))
    sens_rows = [
        [
            Paragraph("<b>Scenario</b>", cell_bold),
            Paragraph("<b>Overrun / Delay / Benefit</b>", cell_bold),
            Paragraph("<b>Adj. CapEx</b>", cell_bold),
            Paragraph("<b>3-Yr Net Value</b>", cell_bold),
            Paragraph("<b>Adj. ROI</b>", cell_bold),
            Paragraph("<b>Payback</b>", cell_bold),
        ]
    ]
    for sc in report.sensitivity_scenarios:
        pb = f"{sc.adjusted_payback_months:.1f} mo" if sc.adjusted_payback_months else "36+ mo"
        sens_rows.append(
            [
                Paragraph(escape(sc.scenario_name), cell_bold),
                Paragraph(
                    f"{sc.cost_overrun_percent:+.0f}% / +{sc.launch_delay_months}m / {sc.benefit_variance_percent:+.0f}%",
                    cell_style,
                ),
                Paragraph(f"${sc.adjusted_capex_usd:,.0f}", cell_style),
                Paragraph(f"${sc.adjusted_net_three_year_value_usd:,.0f}", cell_style),
                Paragraph(f"{sc.adjusted_roi_percent:.1f}%", cell_style),
                Paragraph(pb, cell_style),
            ]
        )
    sens_table = Table(sens_rows, colWidths=[2.8 * cm, 4.1 * cm, 2.8 * cm, 3.1 * cm, 2.5 * cm, 2.5 * cm])
    sens_table.setStyle(_standard_table_style())
    story.append(sens_table)

    # 6. Quick Wins & Cost Optimizations
    story.append(Paragraph("6. Quick Wins (1-2 Weeks) & Cost Optimizations", h2_style))
    for qw in report.quick_wins:
        story.append(
            Paragraph(
                f"• <b>{escape(qw.title)}</b> ({qw.timeframe_weeks} wk, ${qw.estimated_cost_usd:,.0f} — "
                f"{escape(qw.owner)}): {escape(qw.expected_impact)}",
                body_style,
            )
        )
    for co in report.cost_optimizations:
        story.append(
            Paragraph(
                f"• <b>Cost Lever — {escape(co.title)}</b> (Est. Savings: ${co.estimated_savings_usd:,.0f}): "
                f"{escape(co.approach)}",
                body_style,
            )
        )

    # 7. Gap Analysis & Risks Register
    story.append(Paragraph("7. Gap Analysis & Key Risks Register", h2_style))
    risk_rows = [
        [
            Paragraph("<b>ID / Area</b>", cell_bold),
            Paragraph("<b>Risk / Gap</b>", cell_bold),
            Paragraph("<b>Severity</b>", cell_bold),
            Paragraph("<b>Mitigation / Action</b>", cell_bold),
            Paragraph("<b>Owner</b>", cell_bold),
        ]
    ]
    for risk in report.risks:
        risk_rows.append(
            [
                Paragraph(f"{escape(risk.id)}<br/>{escape(risk.category)}", cell_bold),
                Paragraph(escape(risk.risk), cell_style),
                Paragraph(escape(risk.severity), cell_bold),
                Paragraph(escape(risk.mitigation), cell_style),
                Paragraph(escape(risk.owner), cell_style),
            ]
        )
    for gap in report.gap_analysis[:3]:
        risk_rows.append(
            [
                Paragraph(f"GAP<br/>{escape(gap.category)}", cell_bold),
                Paragraph(escape(gap.title), cell_style),
                Paragraph(escape(gap.severity), cell_bold),
                Paragraph(escape(gap.recommended_action), cell_style),
                Paragraph("Delivery Lead", cell_style),
            ]
        )
    risk_table = Table(risk_rows, colWidths=[2.6 * cm, 4.9 * cm, 2.0 * cm, 5.8 * cm, 2.5 * cm])
    risk_table.setStyle(_standard_table_style())
    story.append(risk_table)

    doc.build(story)
    return buffer.getvalue()


def _standard_table_style() -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
    )
