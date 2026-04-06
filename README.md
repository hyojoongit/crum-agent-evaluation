# CRUM Agent Diagnostic Tool

**Schema Expectation Violation & Structural Alignment as Diagnostic Lenses for AI Agent User Research Capacity**

CS6795 Introduction to Cognitive Science — Georgia Institute of Technology — Spring 2026

Hyojung Lee (hlee3184@gatech.edu)

## Overview

This project proposes a diagnostic framework grounded in two cognitive mechanisms from Thagard's CRUM (Computational-Representational Understanding of Mind):

1. **Schema application with expectation violation** — Does the agent maintain expectations and detect when the interface violates them?
2. **Structural alignment vs surface similarity** — When the agent claims "the user would be confused," does it map specific causal chains (structural) or just use UX vocabulary (surface)?

Three levels of agent capacity are defined:
- **Level 1**: No schema — reactive IF-THEN rules
- **Level 2**: Task schema — detects deviations from expected flow
- **Level 3**: User schema model — predicts where a user's expectations will be violated

## Structure

```
├── evaluation/
│   ├── agents/                  # Agent implementations
│   │   ├── agent_a_simulate.py  # Agent A: reactive browser automation
│   │   ├── agent_b_persona.py   # Agent B: persona-prompted (2 personas)
│   │   └── agent_c_walkthrough.py # Agent C: cognitive walkthrough (3 depth variants)
│   ├── app.py                   # Streamlit web demo
│   ├── tasks/
│   │   ├── task_definitions.yaml # 3 tasks with schema violation points
│   │   ├── capture_screenshots.py
│   │   └── t1/, t2/, t3/       # Task screenshots
│   ├── scoring/
│   │   ├── diagnostic_checklist.yaml # 11-item CRUM checklist (S1-S6, A1-A5)
│   │   ├── auto_score.py        # LLM-assisted scoring
│   │   └── scores/              # Scoring results (18 files)
│   ├── visualization/
│   │   ├── visualize_results.py
│   │   └── figures/             # Heatmap, level summary, scatter plot
│   └── logs/                    # Behavioral logs (18 files)
│       ├── agent_a/
│       ├── agent_b/
│       └── agent_c/
├── agent_a_source/              # Original browser automation agent (OmniParser + GPT + Playwright)
├── report/
│   └── final_report.tex         # Final report (IEEE format)
└── requirements.txt
```

## Quick Start

```bash
python -m venv .venv && source .venv/bin/activate
pip install openai pyyaml matplotlib numpy python-dotenv Pillow playwright streamlit
playwright install chromium
echo "OPENAI_API_KEY=your-key" > .env
```

### Run the web demo
```bash
streamlit run evaluation/app.py
```

### Run agents manually
```bash
python evaluation/agents/agent_a_simulate.py
python evaluation/agents/agent_b_persona.py
python evaluation/agents/agent_c_walkthrough.py
```

### Score and visualize
```bash
python evaluation/scoring/auto_score.py
python evaluation/visualization/visualize_results.py
```

## Key Finding

LLMs can produce text that is **surface-similar** to cognitive analysis without performing **structural alignment**. Agent C (standard) uses UX terms like "mental model" and "user expectation" but lacks causal specificity. Only Agent C (deep) — explicitly prompted for source schemas and causal chains — achieves structural alignment.

> Producing user-research-like language ≠ performing user-research reasoning.

## Reference

Thagard, P. (2005). *Mind: Introduction to Cognitive Science* (2nd ed.). MIT Press.
