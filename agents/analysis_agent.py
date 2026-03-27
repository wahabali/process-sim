"""
AI Bottleneck Analysis Agent.
Single-call Anthropic API agent that produces a structured consultant-style
analysis of process bottlenecks from ProcessStats.
"""
from __future__ import annotations

import json
import os
import anthropic


SYSTEM_PROMPT = """You are a senior process mining consultant and enterprise transformation expert.
You analyse business process data and deliver clear, actionable insights to executives and process owners.

Your analysis must:
- Identify the top 3 bottlenecks with specific numbers (hours, percentages)
- Explain the business impact in plain language (not technical jargon)
- Provide concrete, actionable recommendations
- Mention rework loops if present and their cost
- Suggest which automation or AI opportunity would have highest ROI

Format your response as structured markdown with these sections:
1. Executive Summary (2-3 sentences)
2. Top 3 Bottlenecks (with data)
3. Root Cause Hypotheses
4. Recommended Actions (prioritised)
5. AI/Automation Opportunities

Be specific. Use the numbers from the data. Do not give generic advice."""


def run_analysis(stats_dict: dict) -> str:
    """
    Run bottleneck analysis on a process stats dict.
    Returns markdown-formatted analysis string.
    """
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    # Build a focused data summary for the prompt
    act_summary = []
    for act, s in sorted(
        stats_dict["activity_stats"].items(),
        key=lambda x: x[1]["avg_duration_hours"],
        reverse=True,
    ):
        bottleneck_flag = " 🔴 BOTTLENECK" if s["is_bottleneck"] else ""
        rework_flag = f" ♻️ rework: {s['rework_count']} cases" if s["rework_count"] > 0 else ""
        act_summary.append(
            f"- **{act}**{bottleneck_flag}{rework_flag}: avg {s['avg_duration_hours']:.1f}h "
            f"({s['pct_of_cycle_time']:.1f}% of cycle time), {s['count']} events"
        )

    user_message = f"""Analyse this {stats_dict['process_name']} process:

**Process Overview**
- Cases: {stats_dict['case_count']}
- Average cycle time: {stats_dict['avg_cycle_time_hours']:.1f} hours ({stats_dict['avg_cycle_time_hours']/24:.1f} days)
- Median cycle time: {stats_dict['median_cycle_time_hours']:.1f} hours
- Throughput: {stats_dict['throughput_per_week']:.1f} cases/week
- Rework rate: {stats_dict['rework_rate_pct']:.1f}% of cases
- Process variants: {stats_dict['variant_count']}

**Activity Timing (sorted by duration, longest first)**
{chr(10).join(act_summary)}

Provide your analysis."""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1800,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    return response.content[0].text
