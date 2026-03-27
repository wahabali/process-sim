"""
What-If Simulation Agent — LangGraph implementation.

Graph: parse_change → extract_context → simulate_impact → format_output

- parse_change:     claude-haiku-4-5  — parse natural language query into structured change spec
- extract_context:  pure Python        — pull current metrics for the affected activity
- simulate_impact:  claude-sonnet-4-6  — reason about downstream impact with real numbers
- format_output:    pure Python        — assemble SimulationResult dataclass
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional, TypedDict
import anthropic
from langgraph.graph import StateGraph, END


# ── Data classes ──────────────────────────────────────────────────────────────

@dataclass
class SimulationResult:
    # Change description
    user_query: str
    affected_activity: str
    change_description: str
    change_type: str

    # Current state
    current_avg_cycle_time_hours: float
    current_throughput_per_week: float
    current_bottleneck: str
    current_activity_avg_hours: float

    # Projected state
    projected_avg_cycle_time_hours: float
    cycle_time_change_pct: float
    projected_throughput_per_week: float
    new_bottleneck: str
    projected_activity_avg_hours: float

    # Business impact
    estimated_annual_savings_eur: float
    fte_change: float

    # Insights
    key_insights: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    recommendation: str = ""
    confidence_level: str = "MEDIUM"
    methodology_note: str = ""


# ── LangGraph state ───────────────────────────────────────────────────────────

class SimulationState(TypedDict):
    user_query: str
    process_stats: dict
    parsed_change: Optional[dict]
    context_snapshot: Optional[dict]
    raw_simulation: Optional[dict]
    result: Optional[SimulationResult]
    error: Optional[str]


# ── Node 1: parse_change (Haiku — cheap) ─────────────────────────────────────

def parse_change_node(state: SimulationState) -> dict:
    """Parse natural language what-if query into a structured change spec."""
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    activities = list(state["process_stats"]["activity_stats"].keys())

    prompt = f"""Parse this process what-if query into a structured JSON change specification.

Query: "{state['user_query']}"

Activities in this process: {json.dumps(activities)}

Return ONLY a JSON object (no markdown, no explanation):
{{
  "affected_activity": "<exact activity name from the list, or best match>",
  "change_type": "<one of: add_resources, reduce_duration, automate, add_capacity, remove_step, add_parallel, reduce_rework>",
  "magnitude": <numeric value of the change>,
  "magnitude_unit": "<resources | hours | percent | steps>",
  "description": "<one sentence describing the change clearly>"
}}"""

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        # Strip markdown fences if present
        text = re.sub(r"```(?:json)?", "", text).strip().strip("`").strip()
        parsed = json.loads(text)
        return {"parsed_change": parsed}
    except Exception as e:
        return {
            "parsed_change": {
                "affected_activity": activities[0] if activities else "Unknown",
                "change_type": "reduce_duration",
                "magnitude": 50,
                "magnitude_unit": "percent",
                "description": state["user_query"],
            },
            "error": f"Parse error (using fallback): {e}",
        }


# ── Node 2: extract_context (pure Python) ────────────────────────────────────

def extract_context_node(state: SimulationState) -> dict:
    """Pull real metrics for the affected activity from process stats."""
    stats = state["process_stats"]
    change = state["parsed_change"] or {}
    target_act = change.get("affected_activity", "")

    # Fuzzy match if exact name not found
    act_stats = stats["activity_stats"]
    if target_act not in act_stats:
        for act in act_stats:
            if target_act.lower() in act.lower() or act.lower() in target_act.lower():
                target_act = act
                break

    activity_data = act_stats.get(target_act, {})

    # Find current primary bottleneck
    top_bottleneck = max(
        act_stats.items(),
        key=lambda x: x[1]["avg_duration_hours"],
        default=(stats.get("bottleneck_activity", "Unknown"), {}),
    )[0]

    # Top-5 activities by avg duration for context
    top5 = sorted(
        act_stats.items(), key=lambda x: x[1]["avg_duration_hours"], reverse=True
    )[:5]

    snapshot = {
        "target_activity": target_act,
        "activity_data": activity_data,
        "current_bottleneck": top_bottleneck,
        "avg_cycle_time_hours": stats["avg_cycle_time_hours"],
        "throughput_per_week": stats["throughput_per_week"],
        "rework_rate_pct": stats["rework_rate_pct"],
        "top5_activities_by_duration": {
            act: {
                "avg_hours": s["avg_duration_hours"],
                "pct_cycle": s["pct_of_cycle_time"],
                "is_bottleneck": s["is_bottleneck"],
            }
            for act, s in top5
        },
    }
    return {"context_snapshot": snapshot}


# ── Node 3: simulate_impact (Sonnet — main reasoning) ────────────────────────

def simulate_impact_node(state: SimulationState) -> dict:
    """Use Sonnet to reason about downstream process impact with real numbers."""
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    ctx = state["context_snapshot"]
    change = state["parsed_change"]
    stats = state["process_stats"]

    top5_str = "\n".join(
        f"  {act}: {d['avg_hours']:.1f}h ({d['pct_cycle']:.1f}% of cycle)"
        for act, d in ctx["top5_activities_by_duration"].items()
    )

    prompt = f"""You are a process improvement consultant with expertise in queuing theory and enterprise operations.

## Current Process: {stats['process_name']}
- Cases per week: {ctx['throughput_per_week']:.1f}
- Average cycle time: {ctx['avg_cycle_time_hours']:.1f} hours ({ctx['avg_cycle_time_hours']/24:.1f} days)
- Rework rate: {ctx['rework_rate_pct']:.1f}%
- Primary bottleneck: {ctx['current_bottleneck']}

## Top 5 Activities by Duration:
{top5_str}

## Proposed Change:
Activity: {ctx['target_activity']}
Change type: {change.get('change_type')}
Magnitude: {change.get('magnitude')} {change.get('magnitude_unit')}
Description: {change.get('description')}

## Current Activity Metrics:
- Average duration: {ctx['activity_data'].get('avg_duration_hours', 0):.1f} hours
- Is current bottleneck: {ctx['activity_data'].get('is_bottleneck', False)}
- Accounts for {ctx['activity_data'].get('pct_of_cycle_time', 0):.1f}% of total cycle time

## Task:
Simulate the impact of this change. Use queuing theory principles:
- If reducing bottleneck duration → cycle time improves non-linearly (bottleneck removal often yields 15-35% improvement)
- If adding resources → reduces waiting time for that step proportionally, but beware of coordination overhead
- If automating → typically 60-80% duration reduction for that step, but adds setup/exception handling time
- Consider which activity becomes the NEW bottleneck after the change

Return ONLY a JSON object (no markdown):
{{
  "projected_avg_cycle_time_hours": <float>,
  "cycle_time_change_pct": <float, negative = improvement>,
  "projected_throughput_change_pct": <float, positive = improvement>,
  "projected_activity_avg_hours": <float, new duration for the changed activity>,
  "new_bottleneck_activity": "<activity that becomes the new bottleneck>",
  "fte_change": <float, negative = savings, e.g. -0.5 means half an FTE saved>,
  "estimated_annual_savings_eur": <float, realistic estimate based on 1 FTE ≈ €80,000/year>,
  "key_insights": ["<insight 1>", "<insight 2>", "<insight 3>"],
  "risks": ["<risk 1>", "<risk 2>"],
  "recommendation": "<one paragraph actionable recommendation>",
  "confidence_level": "<HIGH|MEDIUM|LOW>",
  "methodology_note": "<1 sentence on the reasoning method used>"
}}"""

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        text = re.sub(r"```(?:json)?", "", text).strip().strip("`").strip()
        raw = json.loads(text)
        return {"raw_simulation": raw}
    except Exception as e:
        return {
            "raw_simulation": {},
            "error": str(e),
        }


# ── Node 4: format_output (pure Python) ──────────────────────────────────────

def format_output_node(state: SimulationState) -> dict:
    """Assemble the final SimulationResult from raw simulation data."""
    raw = state.get("raw_simulation") or {}
    ctx = state.get("context_snapshot") or {}
    change = state.get("parsed_change") or {}
    stats = state.get("process_stats") or {}

    current_cycle = ctx.get("avg_cycle_time_hours", 0)
    projected_cycle = raw.get(
        "projected_avg_cycle_time_hours",
        current_cycle * (1 + raw.get("cycle_time_change_pct", 0) / 100),
    )
    change_pct = raw.get(
        "cycle_time_change_pct",
        ((projected_cycle - current_cycle) / current_cycle * 100) if current_cycle else 0,
    )
    throughput_change = raw.get("projected_throughput_change_pct", -change_pct * 0.8)
    projected_throughput = ctx.get("throughput_per_week", 0) * (1 + throughput_change / 100)

    result = SimulationResult(
        user_query=state.get("user_query", ""),
        affected_activity=ctx.get("target_activity", change.get("affected_activity", "")),
        change_description=change.get("description", state.get("user_query", "")),
        change_type=change.get("change_type", ""),
        current_avg_cycle_time_hours=current_cycle,
        current_throughput_per_week=ctx.get("throughput_per_week", 0),
        current_bottleneck=ctx.get("current_bottleneck", ""),
        current_activity_avg_hours=ctx.get("activity_data", {}).get("avg_duration_hours", 0),
        projected_avg_cycle_time_hours=projected_cycle,
        cycle_time_change_pct=change_pct,
        projected_throughput_per_week=projected_throughput,
        new_bottleneck=raw.get("new_bottleneck_activity", ctx.get("current_bottleneck", "")),
        projected_activity_avg_hours=raw.get("projected_activity_avg_hours", 0),
        estimated_annual_savings_eur=raw.get("estimated_annual_savings_eur", 0),
        fte_change=raw.get("fte_change", 0),
        key_insights=raw.get("key_insights", []),
        risks=raw.get("risks", []),
        recommendation=raw.get("recommendation", ""),
        confidence_level=raw.get("confidence_level", "MEDIUM"),
        methodology_note=raw.get("methodology_note", ""),
    )
    return {"result": result}


# ── Build graph ───────────────────────────────────────────────────────────────

def build_simulation_graph():
    graph = StateGraph(SimulationState)
    graph.add_node("parse_change", parse_change_node)
    graph.add_node("extract_context", extract_context_node)
    graph.add_node("simulate_impact", simulate_impact_node)
    graph.add_node("format_output", format_output_node)

    graph.set_entry_point("parse_change")
    graph.add_edge("parse_change", "extract_context")
    graph.add_edge("extract_context", "simulate_impact")
    graph.add_edge("simulate_impact", "format_output")
    graph.add_edge("format_output", END)

    return graph.compile()


def run_simulation(user_query: str, process_stats: dict) -> SimulationResult:
    """Run the full simulation graph and return the result."""
    _enable_tracing_if_configured()

    graph = build_simulation_graph()
    final_state = graph.invoke({
        "user_query": user_query,
        "process_stats": process_stats,
        "parsed_change": None,
        "context_snapshot": None,
        "raw_simulation": None,
        "result": None,
        "error": None,
    })
    return final_state["result"]


def _enable_tracing_if_configured():
    """Enable LangSmith tracing if LANGSMITH_API_KEY is set."""
    if os.environ.get("LANGSMITH_API_KEY") and os.environ.get("LANGSMITH_TRACING") == "true":
        os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
        os.environ.setdefault("LANGCHAIN_PROJECT", os.environ.get("LANGSMITH_PROJECT", "process-sim"))
        os.environ.setdefault("LANGCHAIN_API_KEY", os.environ["LANGSMITH_API_KEY"])
