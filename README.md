# process-sim ⚙️

> *"The next frontier in process intelligence is not just mining what happened — it's simulating what will happen if you change it."*

**Open-source AI-powered process intelligence simulation.**

Upload an enterprise event log, discover your actual process, then ask *"what if?"* — and get an AI-modeled simulation of the downstream impact, grounded in your real data.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![Streamlit](https://img.shields.io/badge/built%20with-Streamlit-ff4b4b)](https://streamlit.io)
[![LangGraph](https://img.shields.io/badge/orchestrated%20by-LangGraph-green)](https://github.com/langchain-ai/langgraph)
[![Claude API](https://img.shields.io/badge/AI-Claude%20API-purple)](https://anthropic.com)
[![pm4py](https://img.shields.io/badge/process%20mining-pm4py-orange)](https://pm4py.fit.fraunhofer.de)

---

## What It Does

Enterprise process mining platforms can already tell you *what happened*.

The next leap — being built by the leading platforms right now — is **prescriptive process simulation**: given your actual process data, model what would happen if you made a specific change. How much cycle time would you save? What becomes the new bottleneck? What does that translate to in euros and FTE?

**process-sim** demonstrates this capability using fully open-source components:

| Tab | What it does |
|-----|-------------|
| **Process Discovery** | Auto-mines KPIs from any event log — cycle time, throughput, bottlenecks, rework rate, process variants |
| **Process Map** | Visualises the discovered process as a flow diagram (Plotly) or Petri net (pm4py + Graphviz) |
| **AI Analysis** | Claude Sonnet delivers a structured consultant-style bottleneck analysis with specific numbers |
| **What-If Simulation** | A 4-node LangGraph agent interprets your natural language change, extracts real metrics, models impact, and returns projected cycle time, throughput, cost savings, and the new bottleneck |

---

## Demo

```bash
# "What if we automated the 3-Way Match step?"
# → Cycle time: 312h → 248h (-20.5%)
# → Throughput: 4.8/wk → 6.1/wk (+27%)
# → Est. annual savings: €42,000
# → New bottleneck: Approve Invoice
# → Confidence: HIGH
```

Three pre-built SAP-style event logs are included:

- **Purchase-to-Pay (P2P)** — 150 cases, 10 activities. Bottleneck: Invoice Approval
- **Order-to-Cash (O2C)** — 120 cases, 9 activities. Bottleneck: Customer Payment cycle
- **Hire-to-Retire (H2R)** — 80 cases, 11 activities. Bottleneck: Interview rounds + IT provisioning

---

## Architecture

```
User uploads event log (or selects SAP-style sample)
         │
         ▼
 process_mining/discovery.py
 (pandas statistics + pm4py process discovery)
         │
         ├──► Tab 1: KPIs, activity stats, cycle time distribution
         ├──► Tab 2: Flow diagram / Petri net visualisation
         ├──► Tab 3: analysis_agent.py  ── Claude Sonnet ──► Bottleneck analysis
         └──► Tab 4: simulation_agent.py (LangGraph)
                      │
                      ├── Node 1: parse_change     (Claude Haiku)
                      ├── Node 2: extract_context  (pure Python)
                      ├── Node 3: simulate_impact  (Claude Sonnet)
                      └── Node 4: format_output    (pure Python)
                                   │
                                   ▼
                             SimulationResult
                     (cycle time, throughput, savings, bottleneck shift, risks)
```

### Simulation Agent (LangGraph)

The what-if simulation is a 4-node LangGraph `StateGraph`:

1. **`parse_change`** (Haiku) — Parses natural language into a structured change spec: `{affected_activity, change_type, magnitude, magnitude_unit}`
2. **`extract_context`** (Python) — Pulls real current metrics for the affected activity from the discovered process stats
3. **`simulate_impact`** (Sonnet) — Applies queuing theory principles with real numbers to project cycle time change, throughput impact, bottleneck migration, and financial savings
4. **`format_output`** (Python) — Assembles the typed `SimulationResult` dataclass

---

## Quickstart

```bash
# 1. Clone
git clone https://github.com/wahabali/process-sim
cd process-sim

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure API key
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# 5. Run
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) and select a sample dataset to start.

---

## Bring Your Own Event Log

Upload any CSV with these columns:

| Column | Type | Required | Example |
|--------|------|----------|---------|
| `case_id` | string | ✅ | `P2P-000042` |
| `activity` | string | ✅ | `Approve Invoice` |
| `timestamp` | datetime | ✅ | `2025-03-15 14:30:00` |
| `resource` | string | optional | `Manager_A` |
| `cost` | float | optional | `12.50` |

Works with SAP event logs, ServiceNow exports, Salesforce history tables, or any ERP system that logs business events.

---

## Use Cases

- **SAP S/4HANA migration planning** — simulate the impact of process redesigns before go-live
- **Pre-automation ROI analysis** — quantify cycle time and FTE savings before investing in RPA
- **Resource capacity planning** — model the effect of adding headcount to specific steps
- **Process benchmark comparison** — understand how your P2P or O2C compares to industry norms
- **Bottleneck prioritisation** — which bottleneck gives the most cycle time improvement when fixed?

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Process Mining | [pm4py](https://pm4py.fit.fraunhofer.de) (Inductive Miner, Petri net discovery) |
| LLM | [Anthropic Claude API](https://anthropic.com) (Haiku + Sonnet) |
| Agent Orchestration | [LangGraph](https://github.com/langchain-ai/langgraph) |
| UI | [Streamlit](https://streamlit.io) |
| Visualisation | [Plotly](https://plotly.com) + [Graphviz](https://graphviz.org) |
| PDF Export | [fpdf2](https://py-fpdf2.readthedocs.io) |
| Tracing | [LangSmith](https://smith.langchain.com) (optional) |

---

## Why This Exists

I built this after analysing the product roadmap of leading process intelligence platforms. The direction is clear: **from descriptive analytics (what happened?) to prescriptive simulation (what should we change?)**. The multimodal digital twin concept — combining process mining, AI agents, and simulation — is where the category is heading.

This project demonstrates that core capability using open-source tooling, grounded in real queuing theory, and connected to actual enterprise event log data.

---

## About

Built by **Ali Syed** — AI Engineer and Data Engineering leader with 12 years building enterprise data and integration systems.

- [LinkedIn](https://linkedin.com/in/ali-syed-munich)
- [GitHub](https://github.com/wahabali)

---

## License

MIT — use freely, attribution appreciated.
