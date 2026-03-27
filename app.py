"""
process-sim — Process Intelligence Simulation Studio

Open-source AI-powered process simulation.
Upload an enterprise event log, discover your process, then ask "what if?"

Tabs:
  1. Process Discovery  — upload data, compute KPIs
  2. Process Map        — visual flow diagram
  3. AI Analysis        — LLM bottleneck analysis
  4. What-If Simulation — LangGraph simulation agent
"""
import os
import io
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="process-sim",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Imports after page config ─────────────────────────────────────────────────
from data.samples import SAMPLE_DATASETS, SAMPLE_DESCRIPTIONS
from process_mining.discovery import analyze_event_log, stats_to_dict
from process_mining.visualization import render_petri_net, render_flow_diagram
from agents.analysis_agent import run_analysis
from agents.simulation_agent import run_simulation

# ── Session state init ────────────────────────────────────────────────────────
for key in ["df", "stats", "stats_dict", "process_name", "analysis", "simulation"]:
    if key not in st.session_state:
        st.session_state[key] = None


# ── Sidebar — Data Input ──────────────────────────────────────────────────────
with st.sidebar:
    st.image(
        "https://img.shields.io/badge/process--sim-open--source-blue?style=flat-square",
        use_container_width=False,
    )
    st.markdown("## Data Input")

    source = st.radio(
        "Select data source",
        ["Sample: Purchase-to-Pay (P2P)", "Sample: Order-to-Cash (O2C)",
         "Sample: Hire-to-Retire (H2R)", "Upload CSV"],
        index=0,
    )

    if source == "Upload CSV":
        uploaded = st.file_uploader(
            "Upload event log CSV",
            type=["csv"],
            help="Required columns: case_id, activity, timestamp\nOptional: resource, cost",
        )
        if uploaded:
            try:
                df = pd.read_csv(uploaded)
                required = {"case_id", "activity", "timestamp"}
                missing = required - set(df.columns)
                if missing:
                    st.error(f"Missing columns: {missing}")
                else:
                    st.session_state.df = df
                    st.session_state.process_name = uploaded.name.replace(".csv", "")
                    st.session_state.stats = None
                    st.session_state.analysis = None
                    st.session_state.simulation = None
                    st.success(f"Loaded {len(df):,} events")
            except Exception as e:
                st.error(f"Error reading file: {e}")
    else:
        name = source.replace("Sample: ", "")
        if st.button(f"Load {name}", type="primary", use_container_width=True):
            with st.spinner(f"Generating {name} sample data…"):
                loader_key = name
                gen_fn = SAMPLE_DATASETS[loader_key]
                st.session_state.df = gen_fn()
                st.session_state.process_name = loader_key
                st.session_state.stats = None
                st.session_state.analysis = None
                st.session_state.simulation = None

        if name in SAMPLE_DESCRIPTIONS:
            st.caption(SAMPLE_DESCRIPTIONS[name])

    # Run discovery when data loaded but stats not yet computed
    if st.session_state.df is not None and st.session_state.stats is None:
        with st.spinner("Mining process…"):
            st.session_state.stats = analyze_event_log(
                st.session_state.df,
                process_name=st.session_state.process_name or "Process",
            )
            st.session_state.stats_dict = stats_to_dict(st.session_state.stats)

    st.divider()
    if st.session_state.stats:
        s = st.session_state.stats
        st.markdown(f"**{s.process_name}**")
        st.metric("Cases", s.case_count)
        st.metric("Avg Cycle", f"{s.avg_cycle_time_hours/24:.1f} days")
        st.metric("Throughput", f"{s.throughput_per_week:.1f}/wk")
        st.metric("Rework Rate", f"{s.rework_rate_pct:.1f}%")

    st.divider()
    st.markdown(
        "Built by [Ali Syed](https://linkedin.com/in/ali-syed-munich) · "
        "[GitHub](https://github.com/wahabali/process-sim)"
    )


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <h1 style='margin-bottom:0'>⚙️ process-sim</h1>
    <p style='color:#888;margin-top:4px;font-size:16px'>
    Open-source process intelligence simulation &mdash; discover your process, then ask <em>"what if?"</em>
    </p>
    """,
    unsafe_allow_html=True,
)
st.divider()

if st.session_state.df is None:
    st.info("👈 Select a sample dataset or upload your own CSV to get started.")
    st.markdown("""
    ### What is this?

    **process-sim** is an open-source demonstration of **AI-powered process simulation** —
    the capability that enterprise process intelligence platforms are building next.

    Enterprise process mining tools can already tell you *what happened*.
    The next frontier is asking *"what would happen if we changed X?"* — and getting
    a data-grounded simulation of the answer.

    **How it works:**
    1. Upload a business event log (or use a sample SAP-style dataset)
    2. Automatically mine the process and discover bottlenecks
    3. Get an AI consultant analysis of your top 3 bottlenecks
    4. Ask "what if?" — and get a modeled simulation of the impact

    **Inspired by** Celonis's multimodal digital twin direction, built with open-source tools:
    `pm4py` · `LangGraph` · `Claude API` · `Streamlit`
    """)
    st.stop()

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Process Discovery",
    "🗺️ Process Map",
    "🤖 AI Analysis",
    "🔮 What-If Simulation",
])


# ════════════════════════════════════════════════════════════════════════════
# TAB 1 — Process Discovery
# ════════════════════════════════════════════════════════════════════════════
with tab1:
    stats = st.session_state.stats
    df = st.session_state.df

    st.subheader(f"Process Discovery — {stats.process_name}")

    # KPI row
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Cases", f"{stats.case_count:,}")
    c2.metric("Activities", stats.activity_count)
    c3.metric("Total Events", f"{stats.total_events:,}")
    c4.metric("Avg Cycle", f"{stats.avg_cycle_time_hours/24:.1f}d")
    c5.metric("Throughput", f"{stats.throughput_per_week:.1f}/wk")
    c6.metric("Rework Rate", f"{stats.rework_rate_pct:.1f}%")

    st.divider()

    col_a, col_b = st.columns([3, 2])

    with col_a:
        st.markdown("#### Activity Performance")
        rows = []
        for act, s in sorted(
            stats.activity_stats.items(),
            key=lambda x: x[1].avg_duration_hours,
            reverse=True,
        ):
            rows.append({
                "Activity": act,
                "Events": s.count,
                "Avg Duration": f"{s.avg_duration_hours:.1f}h",
                "Median": f"{s.median_duration_hours:.1f}h",
                "% Cycle Time": f"{s.pct_of_cycle_time:.1f}%",
                "Rework": s.rework_count,
                "Bottleneck": "🔴" if s.is_bottleneck else "",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with col_b:
        st.markdown("#### Cycle Time Distribution")
        import plotly.express as px
        case_durations = (
            df.groupby("case_id")["timestamp"]
            .agg(lambda x: (pd.to_datetime(x).max() - pd.to_datetime(x).min()).total_seconds() / 3600)
        )
        fig_hist = px.histogram(
            case_durations,
            nbins=30,
            labels={"value": "Cycle Time (hours)", "count": "Cases"},
            color_discrete_sequence=["#3498db"],
            template="simple_white",
        )
        fig_hist.update_layout(height=220, margin=dict(l=10, r=10, t=10, b=30), showlegend=False)
        st.plotly_chart(fig_hist, use_container_width=True)

        st.markdown("#### Top Process Variants")
        for variant, count in list(stats.top_variants.items())[:3]:
            short = variant[:80] + ("…" if len(variant) > 80 else "")
            st.caption(f"**{count} cases** — {short}")

    st.divider()

    # Bottleneck bar chart
    st.markdown("#### Duration by Activity (longest first)")
    act_names = [a for a, _ in sorted(stats.activity_stats.items(), key=lambda x: x[1].avg_duration_hours, reverse=True)]
    act_durations = [s.avg_duration_hours for _, s in sorted(stats.activity_stats.items(), key=lambda x: x[1].avg_duration_hours, reverse=True)]
    is_bottleneck = [s.is_bottleneck for _, s in sorted(stats.activity_stats.items(), key=lambda x: x[1].avg_duration_hours, reverse=True)]
    colors = ["#e74c3c" if b else "#3498db" for b in is_bottleneck]

    import plotly.graph_objects as go
    fig_bar = go.Figure(go.Bar(
        x=act_durations,
        y=act_names,
        orientation="h",
        marker_color=colors,
        text=[f"{d:.1f}h" for d in act_durations],
        textposition="outside",
    ))
    fig_bar.update_layout(
        height=max(300, len(act_names) * 35),
        xaxis_title="Avg Duration (hours)",
        template="simple_white",
        margin=dict(l=10, r=60, t=10, b=30),
    )
    st.plotly_chart(fig_bar, use_container_width=True)
    st.caption("🔴 Red = top bottleneck activities")


# ════════════════════════════════════════════════════════════════════════════
# TAB 2 — Process Map
# ════════════════════════════════════════════════════════════════════════════
with tab2:
    st.subheader(f"Process Map — {stats.process_name}")

    use_pm4py = st.toggle("Try pm4py Petri net (requires Graphviz)", value=False)

    if use_pm4py:
        with st.spinner("Rendering Petri net via pm4py…"):
            png_bytes = render_petri_net(st.session_state.df)
        if png_bytes:
            st.image(png_bytes, caption="Discovered Petri Net (pm4py Inductive Miner)", use_container_width=True)
        else:
            st.warning("pm4py / Graphviz not available — showing Plotly flow diagram instead.")
            fig_flow = render_flow_diagram(st.session_state.df)
            st.plotly_chart(fig_flow, use_container_width=True)
    else:
        with st.spinner("Rendering flow diagram…"):
            fig_flow = render_flow_diagram(st.session_state.df)
        st.plotly_chart(fig_flow, use_container_width=True)
        st.caption(
            "Node size = event frequency · Red = top 3 bottleneck activities · "
            "Arrow width = transition frequency"
        )

    st.divider()
    st.markdown("#### Transition Frequencies")
    df2 = st.session_state.df.copy().sort_values(["case_id", "timestamp"])
    df2["next_activity"] = df2.groupby("case_id")["activity"].shift(-1)
    transitions = (
        df2.dropna(subset=["next_activity"])
        .groupby(["activity", "next_activity"])
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .head(15)
    )
    transitions.columns = ["From", "To", "Cases"]
    st.dataframe(transitions, use_container_width=True, hide_index=True)


# ════════════════════════════════════════════════════════════════════════════
# TAB 3 — AI Analysis
# ════════════════════════════════════════════════════════════════════════════
with tab3:
    st.subheader("AI Bottleneck Analysis")
    st.caption("Powered by Claude Sonnet — structured consultant-style analysis of your process")

    if not os.environ.get("ANTHROPIC_API_KEY"):
        st.error("ANTHROPIC_API_KEY not set. Add it to your .env file.")
        st.stop()

    if st.session_state.analysis:
        st.markdown(st.session_state.analysis)
        if st.button("Re-run Analysis", key="rerun_analysis"):
            st.session_state.analysis = None
            st.rerun()
    else:
        col1, col2 = st.columns([2, 1])
        with col1:
            if st.button("Run AI Analysis", type="primary", use_container_width=True):
                with st.spinner("Claude is analysing your process…"):
                    try:
                        result = run_analysis(st.session_state.stats_dict)
                        st.session_state.analysis = result
                        st.rerun()
                    except Exception as e:
                        st.error(f"Analysis failed: {e}")
        with col2:
            st.info("Uses `claude-sonnet-4-6` · ~€0.02 per run")

    # Download report if we have analysis
    if st.session_state.analysis:
        st.divider()
        try:
            from utils.report import generate_report
            pdf_bytes = generate_report(
                stats=st.session_state.stats,
                analysis=st.session_state.analysis,
                simulation=st.session_state.simulation,
            )
            st.download_button(
                "Download PDF Report",
                data=pdf_bytes,
                file_name=f"process_sim_{stats.process_name.replace(' ', '_').lower()}.pdf",
                mime="application/pdf",
            )
        except ImportError:
            st.caption("Install fpdf2 to enable PDF export: `pip install fpdf2`")
        except Exception as e:
            st.caption(f"PDF generation error: {e}")


# ════════════════════════════════════════════════════════════════════════════
# TAB 4 — What-If Simulation
# ════════════════════════════════════════════════════════════════════════════
with tab4:
    st.subheader("What-If Simulation")
    st.caption(
        "Ask a natural language question about a process change. "
        "A LangGraph agent models the downstream impact using your real process data."
    )

    if not os.environ.get("ANTHROPIC_API_KEY"):
        st.error("ANTHROPIC_API_KEY not set. Add it to your .env file.")
        st.stop()

    # Example queries
    example_queries = {
        "Purchase-to-Pay (P2P)": [
            "What if we automated the 3-Way Match step?",
            "What if we added one more resource to Approve Invoice?",
            "What if we reduced Approve Invoice time by 50%?",
        ],
        "Order-to-Cash (O2C)": [
            "What if we automated the Credit Check step?",
            "What if we parallelised Pick & Pack and Create Invoice?",
            "What if we added 2 more billing clerks to Create Invoice?",
        ],
        "Hire-to-Retire (H2R)": [
            "What if we reduced the number of interview rounds from 3 to 2?",
            "What if we automated System Access Provisioning?",
            "What if we added a second IT admin to handle provisioning?",
        ],
    }

    process_name = st.session_state.process_name or ""
    examples = []
    for key, queries in example_queries.items():
        if key in process_name:
            examples = queries
            break
    if not examples:
        examples = example_queries["Purchase-to-Pay (P2P)"]

    col_q, col_ex = st.columns([3, 2])
    with col_ex:
        st.markdown("**Example queries:**")
        for q in examples:
            if st.button(q, key=f"ex_{q[:20]}", use_container_width=True):
                st.session_state["sim_query"] = q

    with col_q:
        default_query = st.session_state.get("sim_query", "")
        user_query = st.text_area(
            "Describe your what-if scenario",
            value=default_query,
            height=100,
            placeholder="e.g. What if we automated the Invoice Approval step?",
        )

        run_col, cost_col = st.columns([2, 1])
        with run_col:
            run_sim = st.button("Run Simulation", type="primary", use_container_width=True)
        with cost_col:
            st.info("Uses Haiku + Sonnet · ~€0.05 per run")

    if run_sim and user_query.strip():
        with st.spinner("Running LangGraph simulation (4 nodes)…"):
            try:
                result = run_simulation(
                    user_query=user_query.strip(),
                    process_stats=st.session_state.stats_dict,
                )
                st.session_state.simulation = result
            except Exception as e:
                st.error(f"Simulation failed: {e}")
                st.exception(e)

    if st.session_state.simulation:
        sim = st.session_state.simulation
        st.divider()
        st.markdown(f"### Simulation: *\"{sim.user_query}\"*")
        st.caption(f"Affected activity: **{sim.affected_activity}** · Change type: `{sim.change_type}` · Confidence: **{sim.confidence_level}**")

        # Before / After KPIs
        st.markdown("#### Before vs. After")
        c1, c2, c3 = st.columns(3)

        ct_delta = f"{sim.cycle_time_change_pct:+.1f}%"
        c1.metric(
            "Avg Cycle Time",
            f"{sim.projected_avg_cycle_time_hours/24:.1f}d",
            delta=ct_delta,
            delta_color="inverse",
        )

        tp_change = ((sim.projected_throughput_per_week - sim.current_throughput_per_week)
                     / max(sim.current_throughput_per_week, 0.1) * 100)
        c2.metric(
            "Throughput / week",
            f"{sim.projected_throughput_per_week:.1f}",
            delta=f"{tp_change:+.1f}%",
        )

        c3.metric(
            "Est. Annual Savings",
            f"€{sim.estimated_annual_savings_eur:,.0f}",
            delta=f"{sim.fte_change:+.1f} FTE",
        )

        # Activity before/after
        col_before, col_after = st.columns(2)
        with col_before:
            st.markdown("**Current State**")
            st.markdown(f"- Avg cycle time: **{sim.current_avg_cycle_time_hours:.0f}h** ({sim.current_avg_cycle_time_hours/24:.1f}d)")
            st.markdown(f"- Primary bottleneck: **{sim.current_bottleneck}**")
            st.markdown(f"- {sim.affected_activity}: **{sim.current_activity_avg_hours:.1f}h**")
            st.markdown(f"- Throughput: **{sim.current_throughput_per_week:.1f} cases/week**")
        with col_after:
            st.markdown("**Projected State**")
            st.markdown(f"- Avg cycle time: **{sim.projected_avg_cycle_time_hours:.0f}h** ({sim.projected_avg_cycle_time_hours/24:.1f}d)")
            st.markdown(f"- New bottleneck: **{sim.new_bottleneck}**")
            st.markdown(f"- {sim.affected_activity}: **{sim.projected_activity_avg_hours:.1f}h**")
            st.markdown(f"- Throughput: **{sim.projected_throughput_per_week:.1f} cases/week**")

        # Visual comparison
        import plotly.graph_objects as go
        fig_compare = go.Figure()
        fig_compare.add_trace(go.Bar(
            name="Current",
            x=["Cycle Time (days)", "Activity Duration (h)", "Throughput/wk"],
            y=[
                round(sim.current_avg_cycle_time_hours / 24, 1),
                round(sim.current_activity_avg_hours, 1),
                round(sim.current_throughput_per_week, 1),
            ],
            marker_color="#3498db",
        ))
        fig_compare.add_trace(go.Bar(
            name="Projected",
            x=["Cycle Time (days)", "Activity Duration (h)", "Throughput/wk"],
            y=[
                round(sim.projected_avg_cycle_time_hours / 24, 1),
                round(sim.projected_activity_avg_hours, 1),
                round(sim.projected_throughput_per_week, 1),
            ],
            marker_color="#2ecc71",
        ))
        fig_compare.update_layout(
            barmode="group",
            template="simple_white",
            height=280,
            margin=dict(l=10, r=10, t=20, b=30),
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        st.plotly_chart(fig_compare, use_container_width=True)

        # Insights & risks
        if sim.key_insights or sim.risks:
            col_i, col_r = st.columns(2)
            with col_i:
                if sim.key_insights:
                    st.markdown("**Key Insights**")
                    for insight in sim.key_insights:
                        st.success(f"💡 {insight}")
            with col_r:
                if sim.risks:
                    st.markdown("**Risks**")
                    for risk in sim.risks:
                        st.warning(f"⚠️ {risk}")

        if sim.recommendation:
            st.divider()
            st.markdown("**Recommendation**")
            st.info(sim.recommendation)

        if sim.methodology_note:
            st.caption(f"*Methodology: {sim.methodology_note}*")

        st.divider()
        col_dl, col_clr = st.columns([2, 1])
        with col_dl:
            if st.session_state.analysis:
                try:
                    from utils.report import generate_report
                    pdf_bytes = generate_report(
                        stats=st.session_state.stats,
                        analysis=st.session_state.analysis or "(Run AI Analysis first)",
                        simulation=sim,
                    )
                    st.download_button(
                        "Download Full PDF Report (with simulation)",
                        data=pdf_bytes,
                        file_name=f"process_sim_report_{process_name.replace(' ', '_').lower()}.pdf",
                        mime="application/pdf",
                    )
                except Exception as e:
                    st.caption(f"PDF error: {e}")
            else:
                st.caption("Run AI Analysis first to include it in the PDF report.")
        with col_clr:
            if st.button("Clear Simulation"):
                st.session_state.simulation = None
                st.rerun()
