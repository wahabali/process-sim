"""
Process discovery and statistics from event log DataFrames.
Uses pandas for statistics (always works) and pm4py for formal process discovery.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import pandas as pd
import numpy as np


@dataclass
class ActivityStats:
    count: int
    avg_duration_hours: float
    median_duration_hours: float
    max_duration_hours: float
    std_hours: float
    pct_of_cycle_time: float
    is_bottleneck: bool
    resources: list[str] = field(default_factory=list)
    rework_count: int = 0


@dataclass
class ProcessStats:
    case_count: int
    activity_count: int
    total_events: int
    avg_cycle_time_hours: float
    median_cycle_time_hours: float
    min_cycle_time_hours: float
    max_cycle_time_hours: float
    variant_count: int
    top_variants: dict
    activity_stats: dict[str, ActivityStats]
    bottleneck_activity: str
    throughput_per_week: float
    rework_rate_pct: float
    process_name: str = "Unnamed Process"


def analyze_event_log(df: pd.DataFrame, process_name: str = "Process") -> ProcessStats:
    """
    Derive process statistics from an event log DataFrame.

    Expected columns: case_id, activity, timestamp
    Optional columns: resource, cost
    """
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values(["case_id", "timestamp"]).reset_index(drop=True)

    # ── Case-level cycle times ────────────────────────────────────────────────
    case_bounds = df.groupby("case_id")["timestamp"].agg(["min", "max"])
    case_bounds["duration_hours"] = (
        (case_bounds["max"] - case_bounds["min"]).dt.total_seconds() / 3600
    )

    avg_cycle = float(case_bounds["duration_hours"].mean())
    median_cycle = float(case_bounds["duration_hours"].median())
    min_cycle = float(case_bounds["duration_hours"].min())
    max_cycle = float(case_bounds["duration_hours"].max())

    # ── Throughput ────────────────────────────────────────────────────────────
    total_days = (df["timestamp"].max() - df["timestamp"].min()).days or 1
    throughput_per_week = (len(case_bounds) / total_days) * 7

    # ── Activity-level timing (wait time to next activity) ────────────────────
    df["next_ts"] = df.groupby("case_id")["timestamp"].shift(-1)
    df["wait_hours"] = (df["next_ts"] - df["timestamp"]).dt.total_seconds() / 3600
    df["wait_hours"] = df["wait_hours"].clip(lower=0)

    activity_stats: dict[str, ActivityStats] = {}
    for activity, grp in df.groupby("activity"):
        valid = grp["wait_hours"].dropna()
        resources = (
            grp["resource"].dropna().unique().tolist()
            if "resource" in grp.columns
            else []
        )
        activity_stats[str(activity)] = ActivityStats(
            count=len(grp),
            avg_duration_hours=float(valid.mean()) if len(valid) else 0.0,
            median_duration_hours=float(valid.median()) if len(valid) else 0.0,
            max_duration_hours=float(valid.max()) if len(valid) else 0.0,
            std_hours=float(valid.std()) if len(valid) > 1 else 0.0,
            pct_of_cycle_time=(float(valid.mean()) / avg_cycle * 100) if avg_cycle > 0 and len(valid) else 0.0,
            is_bottleneck=False,
            resources=resources,
        )

    # Mark top-3 bottlenecks by avg duration
    sorted_acts = sorted(
        activity_stats.items(), key=lambda x: x[1].avg_duration_hours, reverse=True
    )
    bottleneck_activity = sorted_acts[0][0] if sorted_acts else ""
    for i, (act, _) in enumerate(sorted_acts[:3]):
        activity_stats[act].is_bottleneck = True

    # ── Rework detection (activity appearing >1x in a case) ──────────────────
    act_counts = df.groupby(["case_id", "activity"]).size().reset_index(name="cnt")
    rework_cases = act_counts[act_counts["cnt"] > 1]["case_id"].nunique()
    rework_rate_pct = (rework_cases / len(case_bounds) * 100) if len(case_bounds) else 0.0

    # Update rework counts per activity
    for _, row in act_counts[act_counts["cnt"] > 1].iterrows():
        act = str(row["activity"])
        if act in activity_stats:
            activity_stats[act].rework_count += int(row["cnt"]) - 1

    # ── Process variants ──────────────────────────────────────────────────────
    variants = (
        df.groupby("case_id")["activity"]
        .apply(lambda x: " → ".join(x))
        .value_counts()
    )

    return ProcessStats(
        case_count=len(case_bounds),
        activity_count=df["activity"].nunique(),
        total_events=len(df),
        avg_cycle_time_hours=avg_cycle,
        median_cycle_time_hours=median_cycle,
        min_cycle_time_hours=min_cycle,
        max_cycle_time_hours=max_cycle,
        variant_count=len(variants),
        top_variants=variants.head(5).to_dict(),
        activity_stats=activity_stats,
        bottleneck_activity=bottleneck_activity,
        throughput_per_week=throughput_per_week,
        rework_rate_pct=rework_rate_pct,
        process_name=process_name,
    )


def stats_to_dict(stats: ProcessStats) -> dict:
    """Serialise ProcessStats to a plain dict for passing to agents."""
    return {
        "process_name": stats.process_name,
        "case_count": stats.case_count,
        "activity_count": stats.activity_count,
        "total_events": stats.total_events,
        "avg_cycle_time_hours": round(stats.avg_cycle_time_hours, 2),
        "median_cycle_time_hours": round(stats.median_cycle_time_hours, 2),
        "min_cycle_time_hours": round(stats.min_cycle_time_hours, 2),
        "max_cycle_time_hours": round(stats.max_cycle_time_hours, 2),
        "variant_count": stats.variant_count,
        "throughput_per_week": round(stats.throughput_per_week, 2),
        "rework_rate_pct": round(stats.rework_rate_pct, 2),
        "bottleneck_activity": stats.bottleneck_activity,
        "activity_stats": {
            act: {
                "count": s.count,
                "avg_duration_hours": round(s.avg_duration_hours, 2),
                "median_duration_hours": round(s.median_duration_hours, 2),
                "max_duration_hours": round(s.max_duration_hours, 2),
                "std_hours": round(s.std_hours, 2),
                "pct_of_cycle_time": round(s.pct_of_cycle_time, 2),
                "is_bottleneck": s.is_bottleneck,
                "rework_count": s.rework_count,
                "resources": s.resources,
            }
            for act, s in stats.activity_stats.items()
        },
        "top_variants": {k: int(v) for k, v in list(stats.top_variants.items())[:3]},
    }
