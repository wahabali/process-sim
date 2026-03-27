"""
PDF report generator for process simulation results.
Uses fpdf2 to produce a clean A4 report.
"""
from __future__ import annotations

import io
from datetime import datetime
from typing import Optional

from agents.simulation_agent import SimulationResult
from process_mining.discovery import ProcessStats


def generate_report(
    stats: ProcessStats,
    analysis: str,
    simulation: Optional[SimulationResult] = None,
) -> bytes:
    """
    Generate a PDF report combining process stats, AI analysis, and simulation.
    Returns PDF as bytes.
    """
    try:
        from fpdf import FPDF
    except ImportError:
        raise ImportError("fpdf2 is required: pip install fpdf2")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # ── Header ────────────────────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(41, 128, 185)
    pdf.cell(0, 12, "process-sim", ln=True)

    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, "Process Intelligence Simulation Report", ln=True)

    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Process: {stats.process_name}", ln=True)
    pdf.ln(4)

    # Divider
    pdf.set_draw_color(41, 128, 185)
    pdf.set_line_width(0.8)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(6)

    # ── KPIs row ──────────────────────────────────────────────────────────────
    _section_title(pdf, "Process Overview")

    kpis = [
        ("Cases", str(stats.case_count)),
        ("Avg Cycle Time", f"{stats.avg_cycle_time_hours:.0f}h ({stats.avg_cycle_time_hours/24:.1f}d)"),
        ("Throughput", f"{stats.throughput_per_week:.1f}/week"),
        ("Rework Rate", f"{stats.rework_rate_pct:.1f}%"),
        ("Variants", str(stats.variant_count)),
        ("Top Bottleneck", stats.bottleneck_activity[:22]),
    ]

    col_w = 33
    for i, (label, value) in enumerate(kpis):
        x = 10 + (i % 3) * (col_w + 3)
        y = pdf.get_y() if i % 3 == 0 else pdf.get_y()
        if i % 3 == 0 and i > 0:
            pdf.ln(16)
        pdf.set_xy(x, pdf.get_y())
        pdf.set_fill_color(235, 245, 255)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(41, 128, 185)
        pdf.cell(col_w, 5, label, fill=True, ln=False)
        pdf.set_xy(x, pdf.get_y() + 5)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(col_w, 7, value, fill=False, ln=False)

    pdf.ln(18)

    # ── Activity table ────────────────────────────────────────────────────────
    _section_title(pdf, "Activity Performance")

    headers = ["Activity", "Events", "Avg Duration", "% Cycle", "Bottleneck"]
    col_widths = [70, 20, 30, 22, 25]

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(41, 128, 185)
    pdf.set_text_color(255, 255, 255)
    for h, w in zip(headers, col_widths):
        pdf.cell(w, 6, h, border=1, fill=True, align="C")
    pdf.ln()

    sorted_acts = sorted(
        stats.activity_stats.items(),
        key=lambda x: x[1].avg_duration_hours,
        reverse=True,
    )
    for i, (act, s) in enumerate(sorted_acts):
        fill = i % 2 == 0
        pdf.set_fill_color(245, 248, 252) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.set_text_color(30, 30, 30)
        pdf.set_font("Helvetica", "", 8)
        flag = " 🔴" if s.is_bottleneck else ""
        values = [
            act[:38] + flag,
            str(s.count),
            f"{s.avg_duration_hours:.1f}h",
            f"{s.pct_of_cycle_time:.1f}%",
            "YES" if s.is_bottleneck else "",
        ]
        aligns = ["L", "C", "C", "C", "C"]
        for v, w, a in zip(values, col_widths, aligns):
            pdf.cell(w, 5, v, border=1, fill=fill, align=a)
        pdf.ln()

    pdf.ln(6)

    # ── AI Analysis ───────────────────────────────────────────────────────────
    _section_title(pdf, "AI Bottleneck Analysis")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(40, 40, 40)
    # Strip markdown for PDF
    clean_analysis = _strip_markdown(analysis)
    pdf.multi_cell(0, 5, clean_analysis[:3000])
    pdf.ln(4)

    # ── Simulation results ────────────────────────────────────────────────────
    if simulation:
        pdf.add_page()
        _section_title(pdf, "What-If Simulation Results")

        pdf.set_font("Helvetica", "I", 10)
        pdf.set_text_color(80, 80, 80)
        pdf.multi_cell(0, 5, f'Scenario: "{simulation.user_query}"')
        pdf.ln(3)

        # Before / After comparison table
        rows = [
            ("Avg Cycle Time", f"{simulation.current_avg_cycle_time_hours:.1f}h",
             f"{simulation.projected_avg_cycle_time_hours:.1f}h",
             f"{simulation.cycle_time_change_pct:+.1f}%"),
            ("Throughput/week", f"{simulation.current_throughput_per_week:.1f}",
             f"{simulation.projected_throughput_per_week:.1f}",
             f"{((simulation.projected_throughput_per_week - simulation.current_throughput_per_week) / max(simulation.current_throughput_per_week, 0.1)) * 100:+.1f}%"),
            ("Primary Bottleneck", simulation.current_bottleneck[:25],
             simulation.new_bottleneck[:25], "→"),
            (f"{simulation.affected_activity[:20]} duration",
             f"{simulation.current_activity_avg_hours:.1f}h",
             f"{simulation.projected_activity_avg_hours:.1f}h",
             f"{((simulation.projected_activity_avg_hours - simulation.current_activity_avg_hours) / max(simulation.current_activity_avg_hours, 0.1)) * 100:+.1f}%"),
        ]

        headers2 = ["Metric", "Current", "Projected", "Change"]
        cw2 = [60, 40, 40, 40]
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_fill_color(41, 128, 185)
        pdf.set_text_color(255, 255, 255)
        for h, w in zip(headers2, cw2):
            pdf.cell(w, 6, h, border=1, fill=True, align="C")
        pdf.ln()

        for i, row in enumerate(rows):
            fill = i % 2 == 0
            pdf.set_fill_color(245, 248, 252) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.set_text_color(30, 30, 30)
            pdf.set_font("Helvetica", "", 8)
            for v, w in zip(row, cw2):
                pdf.cell(w, 5, v, border=1, fill=fill, align="C")
            pdf.ln()

        pdf.ln(5)

        # Financial impact
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(41, 128, 185)
        pdf.cell(0, 6, "Financial Impact", ln=True)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 5, f"Estimated annual savings: €{simulation.estimated_annual_savings_eur:,.0f}", ln=True)
        pdf.cell(0, 5, f"FTE impact: {simulation.fte_change:+.1f} FTE  (negative = savings)", ln=True)
        pdf.cell(0, 5, f"Confidence: {simulation.confidence_level}", ln=True)
        pdf.ln(4)

        # Key insights
        if simulation.key_insights:
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(41, 128, 185)
            pdf.cell(0, 6, "Key Insights", ln=True)
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(30, 30, 30)
            for insight in simulation.key_insights:
                pdf.multi_cell(0, 5, f"  • {insight}")

        if simulation.risks:
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(192, 57, 43)
            pdf.cell(0, 6, "Risks", ln=True)
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(30, 30, 30)
            for risk in simulation.risks:
                pdf.multi_cell(0, 5, f"  ⚠ {risk}")

        if simulation.recommendation:
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(39, 174, 96)
            pdf.cell(0, 6, "Recommendation", ln=True)
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(30, 30, 30)
            pdf.multi_cell(0, 5, simulation.recommendation)

    # ── Footer ────────────────────────────────────────────────────────────────
    pdf.set_y(-20)
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 5, "Generated by process-sim · github.com/wahabali/process-sim · Open-source AI process intelligence", align="C")

    return bytes(pdf.output())


def _section_title(pdf, title: str):
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(41, 128, 185)
    pdf.cell(0, 8, title, ln=True)
    pdf.set_text_color(30, 30, 30)


def _strip_markdown(text: str) -> str:
    """Remove basic markdown formatting for PDF output."""
    import re
    text = re.sub(r"#{1,6}\s*", "", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    text = re.sub(r"^\s*[-•]\s*", "• ", text, flags=re.MULTILINE)
    return text
