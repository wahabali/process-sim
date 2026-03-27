"""
Process map visualization.
Primary: pm4py Petri net (requires Graphviz system binary).
Fallback: Plotly-based flow diagram built from activity transition frequencies.
"""
from __future__ import annotations

import io
import tempfile
import os
from typing import Optional
import pandas as pd
import plotly.graph_objects as go


# ── pm4py Petri-net rendering ─────────────────────────────────────────────────

def render_petri_net(df: pd.DataFrame) -> Optional[bytes]:
    """
    Discover and render a Petri net from the event log using pm4py.
    Returns PNG bytes, or None if pm4py / Graphviz is unavailable.
    """
    try:
        import pm4py
        from pm4py.visualization.petri_net import visualizer as pn_viz

        log = pm4py.format_dataframe(
            df.copy(),
            case_id="case_id",
            activity_key="activity",
            timestamp_key="timestamp",
        )
        net, im, fm = pm4py.discover_petri_net_inductive(log)

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name

        gviz = pn_viz.apply(net, im, fm, parameters={"format": "png"})
        pn_viz.save(gviz, tmp_path)

        with open(tmp_path, "rb") as f:
            png_bytes = f.read()
        os.unlink(tmp_path)
        return png_bytes

    except Exception:
        return None


# ── Plotly fallback flow diagram ──────────────────────────────────────────────

def render_flow_diagram(df: pd.DataFrame) -> go.Figure:
    """
    Build a Plotly-based directional flow diagram from activity transition frequencies.
    Works without pm4py or Graphviz.
    """
    df = df.copy().sort_values(["case_id", "timestamp"])

    # Build transition matrix
    df["next_activity"] = df.groupby("case_id")["activity"].shift(-1)
    transitions = (
        df.dropna(subset=["next_activity"])
        .groupby(["activity", "next_activity"])
        .size()
        .reset_index(name="count")
    )

    # Activity order: by median position in case
    df["pos"] = df.groupby("case_id").cumcount()
    act_order = (
        df.groupby("activity")["pos"].median().sort_values().index.tolist()
    )

    n = len(act_order)
    act_idx = {act: i for i, act in enumerate(act_order)}

    # Node positions: left-to-right columns, wrap every 4
    cols = 4
    node_x, node_y = [], []
    for i, act in enumerate(act_order):
        col = i % cols
        row = i // cols
        node_x.append(col * 3)
        node_y.append(-row * 2)

    # Activity event counts
    act_counts = df["activity"].value_counts()
    max_count = act_counts.max()

    # Node sizes scaled to frequency
    node_sizes = [
        30 + 40 * (act_counts.get(act, 1) / max_count) for act in act_order
    ]
    node_colors = [
        "#e74c3c" if df.groupby("activity")["pos"].median()[act] in
        df.groupby("activity")["pos"].median().nlargest(3).values
        else "#3498db"
        for act in act_order
    ]

    # Build bottleneck color (top 3 by wait time)
    df["wait_hours"] = (
        (df.groupby("case_id")["timestamp"].shift(-1) - df["timestamp"])
        .dt.total_seconds() / 3600
    ).clip(lower=0)
    avg_wait = df.groupby("activity")["wait_hours"].mean()
    top3_bottlenecks = set(avg_wait.nlargest(3).index.tolist())
    node_colors = [
        "#e74c3c" if act in top3_bottlenecks else "#3498db"
        for act in act_order
    ]

    # Edges (arrows via annotations)
    edge_traces = []
    for _, row in transitions.iterrows():
        src = row["activity"]
        tgt = row["next_activity"]
        if src not in act_idx or tgt not in act_idx:
            continue
        si, ti = act_idx[src], act_idx[tgt]
        width = 1 + 4 * (row["count"] / transitions["count"].max())
        edge_traces.append(
            go.Scatter(
                x=[node_x[si], node_x[ti], None],
                y=[node_y[si], node_y[ti], None],
                mode="lines",
                line=dict(width=width, color="rgba(150,150,150,0.5)"),
                hoverinfo="none",
                showlegend=False,
            )
        )

    # Node trace
    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        marker=dict(
            size=node_sizes,
            color=node_colors,
            line=dict(width=2, color="white"),
        ),
        text=[
            f"<b>{act}</b><br>{act_counts.get(act, 0)} events<br>avg wait: {avg_wait.get(act, 0):.1f}h"
            for act in act_order
        ],
        textposition="top center",
        hovertemplate="%{text}<extra></extra>",
        showlegend=False,
    )

    # Short labels below nodes
    label_trace = go.Scatter(
        x=node_x,
        y=[y - 0.3 for y in node_y],
        mode="text",
        text=[act[:20] + ("…" if len(act) > 20 else "") for act in act_order],
        textfont=dict(size=9, color="#444"),
        hoverinfo="none",
        showlegend=False,
    )

    fig = go.Figure(data=edge_traces + [node_trace, label_trace])
    fig.update_layout(
        title="Process Flow Map  (red = bottleneck, size = frequency)",
        title_font_size=14,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        plot_bgcolor="white",
        height=520,
        margin=dict(l=20, r=20, t=50, b=20),
    )
    return fig
