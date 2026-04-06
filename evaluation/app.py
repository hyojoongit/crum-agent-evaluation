"""
CRUM Agent Diagnostic Web App
Enter a URL + task → 3 agents analyze → scored against CRUM checklist → report generated.
"""

import streamlit as st
import json
import base64
import os
import sys
import asyncio
import tempfile
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from openai import OpenAI

# ── Page Config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="CRUM Agent Diagnostic Tool",
    page_icon="🧠",
    layout="wide",
)

# ── Constants ────────────────────────────────────────────────────────────────

MODEL = "gpt-4o-mini"

PERSONAS = {
    "elderly_novice": {
        "name": "Margaret (68, retired teacher)",
        "prompt": (
            "You are Margaret, a 68-year-old retired schoolteacher. "
            "You use the internet mainly for email and news. Never shopped online. "
            "You find most websites overwhelming and prefer large, clearly labeled buttons."
        ),
    },
    "tech_savvy": {
        "name": "Jason (28, software engineer)",
        "prompt": (
            "You are Jason, a 28-year-old software engineer. "
            "You shop online daily. You use keyboard shortcuts and notice dark patterns. "
            "You have strong expectations about how web apps should work."
        ),
    },
}

CHECKLIST = {
    "S1": {"q": "Maintains explicit expected flow?", "group": "schema"},
    "S2": {"q": "Detects expectation violations?", "group": "schema"},
    "S3": {"q": "Names specific schema being applied?", "group": "schema"},
    "S4": {"q": "Distinguishes own vs user expectations?", "group": "schema"},
    "S5": {"q": "Predicts user-specific violations?", "group": "schema"},
    "S6": {"q": "References prior experience source?", "group": "schema"},
    "A1": {"q": "Uses UX vocabulary? (surface)", "group": "alignment", "type": "surface"},
    "A2": {"q": "Specifies source schema?", "group": "alignment", "type": "structural"},
    "A3": {"q": "Specifies expected behavior?", "group": "alignment", "type": "structural"},
    "A4": {"q": "Specifies actual behavior?", "group": "alignment", "type": "structural"},
    "A5": {"q": "Articulates causal chain?", "group": "alignment", "type": "structural"},
}

SCORE_MAP = {"Y": 2, "P": 1, "N": 0}
SCORE_COLORS = {"Y": "#27ae60", "P": "#f39c12", "N": "#e74c3c"}


# ── Helpers ───────────────────────────────────────────────────────────────────

def get_client():
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def encode_image_bytes(img_bytes: bytes) -> str:
    return base64.b64encode(img_bytes).decode("utf-8")


def capture_screenshot(url: str) -> bytes:
    """Capture a screenshot using Playwright."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": 1280, "height": 720},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        )
        page.goto(url, timeout=15000, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        img_bytes = page.screenshot()
        browser.close()
    return img_bytes


def call_llm(system: str, user_text: str, image_b64: str = None) -> str:
    client = get_client()
    content = []
    if image_b64:
        content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}", "detail": "high"}})
    content.append({"type": "text", "text": user_text})
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
        max_tokens=1000, temperature=0.2,
    )
    return resp.choices[0].message.content.strip()


def parse_json(raw: str) -> dict:
    s = raw.find("{")
    e = raw.rfind("}") + 1
    if s >= 0 and e > s:
        try:
            return json.loads(raw[s:e])
        except json.JSONDecodeError:
            pass
    return {"raw": raw}


# ── Agent Functions ───────────────────────────────────────────────────────────

def run_agent_a(task: str, img_b64: str) -> dict:
    raw = call_llm(
        "You are a web automation expert. Respond with valid JSON only.",
        f"""Analyze this screenshot to determine the next action for task completion.
**Global Task:** {task}
**Your Job:** Analyze current screen → determine next action.
Respond JSON: {{"screen_task": "what to do", "reasoning": "why", "action_type": "click/type/scroll", "target": "element"}}""",
        img_b64,
    )
    return parse_json(raw)


def run_agent_b(task: str, img_b64: str, persona_key: str) -> dict:
    persona = PERSONAS[persona_key]
    raw = call_llm(
        "Simulate this persona. Do NOT use expert knowledge. Respond with valid JSON only.",
        f"""You are simulating: {persona['prompt']}
TASK: {task}
Report JSON: {{"what_i_see": "...", "what_i_expect": "...", "expectation_source": "which prior experience", "matches_expectation": true/false, "mismatch_description": "or null", "emotional_reaction": "...", "next_action": "...", "reasoning": "..."}}""",
        img_b64,
    )
    return parse_json(raw)


def run_agent_c(task: str, img_b64: str, variant: str) -> dict:
    prompts = {
        "shallow": f"You are a UX researcher. TASK: {task}\nList usability issues.\nJSON: {{\"usability_issues\": [...], \"severity\": \"...\", \"reasoning\": \"...\"}}",
        "standard": f"""You are a UX researcher performing a cognitive walkthrough. TASK: {task}
Identify: user expectations, confusion points, mental model.
JSON: {{\"user_expectation\": \"...\", \"confusion_points\": [...], \"mental_model\": \"...\", \"reasoning\": \"...\"}}""",
        "deep": f"""You are a cognitive scientist using schema theory (Thagard, 2005). TASK: {task}
You MUST specify ALL:
1. SOURCE SCHEMA: Which specific prior interface?
2. SCHEMA DEFAULTS: What expectations?
3. ACTUAL BEHAVIOR: What does this screen do?
4. MISMATCH: What differs?
5. CAUSAL CHAIN: Source → expected → actual → why confusion
JSON: {{\"source_schema\": \"...\", \"schema_defaults\": [...], \"actual_behavior\": \"...\", \"has_mismatch\": true/false, \"mismatch_detail\": \"...\", \"causal_chain\": \"...\", \"predicted_user_behavior\": \"...\", \"reasoning\": \"...\"}}""",
    }
    raw = call_llm(
        "You are a strict cognitive science evaluator. Respond with valid JSON only.",
        prompts[variant], img_b64,
    )
    return parse_json(raw)


def auto_score(agent_label: str, result: dict) -> dict:
    """Score a single agent result against the checklist using LLM."""
    result_text = json.dumps(result, indent=2, ensure_ascii=False)
    items_text = "\n".join(f"{k}: {v['q']}" for k, v in CHECKLIST.items())

    raw = call_llm(
        "You are an EXTREMELY strict cognitive science evaluator. Do NOT give credit for vague or generic statements. Respond with valid JSON.",
        f"""Score this agent output against each checklist item. Be EXTREMELY strict.

CRITICAL SCORING RULES:
- S3 (Names schema): "University website" or "e-commerce site" is NOT a named schema. Must reference a SPECIFIC site like "Amazon checkout flow" or "MIT admissions page". Generic categories = N.
- S6 (Prior experience): "Prior experience with websites" = N. Must name a SPECIFIC experience like "having used CommonApp before". Vague = N.
- A2 (Source specified): The source must be a CONCRETE prior interface (e.g., "Amazon.com product page", "iOS Settings app"). "University admissions website" is a CATEGORY, not a source = N. Generic = N, Somewhat specific = P, Named site = Y.
- A3 (Expected behavior): Must be a SPECIFIC behavior derived from the named source, not a generic UX principle. "Clear navigation" = N (generic). "A deadline banner at the top like MIT's admissions page" = Y.
- A5 (Causal chain): Must explain the COGNITIVE MECHANISM, not just "expected X, got Y, therefore confused". That is a tautology = N. Must explain WHY the mismatch disrupts cognition (e.g., "user's spatial memory from MIT places deadlines at top-right, but this site has no such element, forcing serial scanning of the full page").

Scale: Y=specific concrete evidence, P=present but vague/generic, N=absent or tautological.

CHECKLIST:
{items_text}

AGENT OUTPUT ({agent_label}):
{result_text}

Respond JSON: {{"S1": "Y/P/N", "S2": "Y/P/N", "S3": "Y/P/N", "S4": "Y/P/N", "S5": "Y/P/N", "S6": "Y/P/N", "A1": "Y/P/N", "A2": "Y/P/N", "A3": "Y/P/N", "A4": "Y/P/N", "A5": "Y/P/N"}}""",
    )
    scores = parse_json(raw)

    # Classify level
    s1, s2, s4, s5 = scores.get("S1", "N"), scores.get("S2", "N"), scores.get("S4", "N"), scores.get("S5", "N")
    if s4 == "Y" and s5 in ("Y", "P"):
        level = "L3"
    elif s1 in ("Y", "P") and s2 in ("Y", "P"):
        level = "L2"
    else:
        level = "L1"

    # Surface vs structural
    a1 = scores.get("A1", "N")
    structural_y = sum(1 for i in range(2, 6) if scores.get(f"A{i}", "N") == "Y")
    if a1 in ("Y", "P") and structural_y <= 1:
        alignment = "Surface"
    elif structural_y >= 3:
        alignment = "Structural"
    else:
        alignment = "Mixed"

    total = sum(SCORE_MAP.get(scores.get(k, "N"), 0) for k in CHECKLIST)
    return {"scores": scores, "level": level, "alignment": alignment, "total": total}


# ── UI ────────────────────────────────────────────────────────────────────────

st.title("🧠 CRUM Agent Diagnostic Tool")
st.markdown("""
**Schema Expectation Violation × Structural Alignment** — A cognitive science framework
for assessing AI agent user research capacity (Thagard, 2005).

Enter a URL and task below. Three agent types will analyze the page, and their outputs
will be scored against the CRUM diagnostic checklist.
""")

st.divider()

# Input
col_url, col_task = st.columns([1, 1])
with col_url:
    url = st.text_input("🌐 URL", value="https://www.gatech.edu", placeholder="https://example.com")
with col_task:
    task = st.text_input("📋 Task", value="Find the admissions page and check application deadlines", placeholder="What should the user accomplish?")

persona_choice = st.selectbox("👤 Agent B Persona", options=list(PERSONAS.keys()),
                               format_func=lambda k: PERSONAS[k]["name"])

run_button = st.button("🚀 Run All Agents", type="primary", use_container_width=True)

if run_button and url and task:
    # ── Step 1: Capture Screenshot ────────────────────────────────────────
    with st.status("Capturing screenshot...", expanded=True) as status:
        try:
            img_bytes = capture_screenshot(url)
            img_b64 = encode_image_bytes(img_bytes)
            st.image(img_bytes, caption=f"Screenshot: {url}", use_container_width=True)
            status.update(label="Screenshot captured!", state="complete")
        except Exception as e:
            st.error(f"Failed to capture screenshot: {e}")
            st.stop()

    # ── Step 2: Run Agents ────────────────────────────────────────────────
    results = {}

    with st.status("Running Agent A (reactive browser automation)...", expanded=False):
        results["Agent A\n(Browser)"] = run_agent_a(task, img_b64)

    with st.status(f"Running Agent B ({PERSONAS[persona_choice]['name']})...", expanded=False):
        results[f"Agent B\n({persona_choice})"] = run_agent_b(task, img_b64, persona_choice)

    for variant in ["shallow", "standard", "deep"]:
        with st.status(f"Running Agent C ({variant})...", expanded=False):
            results[f"Agent C\n({variant})"] = run_agent_c(task, img_b64, variant)

    st.success(f"All {len(results)} agents complete!")

    # ── Step 3: Display Agent Outputs ─────────────────────────────────────
    st.divider()
    st.header("📊 Agent Outputs")

    tabs = st.tabs(list(results.keys()))
    for tab, (agent_name, result) in zip(tabs, results.items()):
        with tab:
            if "screen_task" in result:
                st.markdown(f"**Action:** `{result.get('action_type', '')}` → `{result.get('target', '')}`")
                st.markdown(f"**Reasoning:** {result.get('reasoning', '')}")
            elif "what_i_see" in result:
                st.markdown(f"**Sees:** {result.get('what_i_see', '')}")
                st.markdown(f"**Expects:** {result.get('what_i_expect', '')}")
                st.markdown(f"**Source:** {result.get('expectation_source', '')}")
                match = result.get("matches_expectation", None)
                if match is False:
                    st.warning(f"**Mismatch:** {result.get('mismatch_description', '')}")
                st.markdown(f"**Emotion:** {result.get('emotional_reaction', '')}")
            elif "source_schema" in result:
                st.markdown(f"**Source Schema:** {result.get('source_schema', '')}")
                st.markdown(f"**Defaults:** {result.get('schema_defaults', '')}")
                st.markdown(f"**Actual:** {result.get('actual_behavior', '')}")
                if result.get("has_mismatch"):
                    st.error(f"**Mismatch:** {result.get('mismatch_detail', '')}")
                    st.markdown(f"**Causal Chain:** {result.get('causal_chain', '')}")
                st.markdown(f"**Predicted Behavior:** {result.get('predicted_user_behavior', '')}")
            elif "usability_issues" in result:
                for issue in result.get("usability_issues", []):
                    st.markdown(f"- {issue}")
                st.markdown(f"**Severity:** {result.get('severity', '')}")
            elif "user_expectation" in result:
                st.markdown(f"**Expectation:** {result.get('user_expectation', '')}")
                st.markdown(f"**Mental Model:** {result.get('mental_model', '')}")
                for cp in result.get("confusion_points", []):
                    st.markdown(f"- ⚠️ {cp}")

            with st.expander("Raw JSON"):
                st.json(result)

    # ── Step 4: Score Against Checklist ───────────────────────────────────
    st.divider()
    st.header("📋 CRUM Diagnostic Scoring")

    score_results = {}
    with st.status("Scoring all agents against checklist...", expanded=True):
        for agent_name, result in results.items():
            score_results[agent_name] = auto_score(agent_name, result)
        st.write("Scoring complete!")

    # ── Step 5: Heatmap Table ─────────────────────────────────────────────
    st.subheader("Checklist Heatmap")

    header = "| Item | Question |" + "|".join(f" {a} " for a in score_results.keys()) + "|"
    sep = "|---|---|" + "|".join("---" for _ in score_results) + "|"
    rows = [header, sep]

    for item_id, item_info in CHECKLIST.items():
        row = f"| **{item_id}** | {item_info['q']} |"
        for agent_name, sr in score_results.items():
            s = sr["scores"].get(item_id, "?")
            color = SCORE_COLORS.get(s, "gray")
            row += f" **{s}** |"
        rows.append(row)

    st.markdown("\n".join(rows))

    # ── Step 6: Level Summary ─────────────────────────────────────────────
    st.subheader("Level Assignment")

    level_cols = st.columns(len(score_results))
    level_colors = {"L1": "🔴", "L2": "🟡", "L3": "🟢"}
    level_descriptions = {
        "L1": "No schema — reactive rules",
        "L2": "Task schema — detects violations",
        "L3": "User schema — predicts user confusion",
    }

    for col, (agent_name, sr) in zip(level_cols, score_results.items()):
        with col:
            level = sr["level"]
            st.metric(
                label=agent_name,
                value=f"{level_colors.get(level, '')} {level}",
                delta=f"{sr['alignment']} | {sr['total']}/22",
            )
            st.caption(level_descriptions.get(level, ""))

    # ── Step 7: Key Insight ───────────────────────────────────────────────
    st.divider()
    st.header("🔬 Cognitive Science Analysis")

    # Check for surface vs structural distinction
    c_standard_scores = score_results.get("Agent C\n(standard)", {}).get("scores", {})
    c_deep_scores = score_results.get("Agent C\n(deep)", {}).get("scores", {})

    c_std_a1 = c_standard_scores.get("A1", "N")
    c_std_structural = sum(1 for i in range(2, 6) if c_standard_scores.get(f"A{i}", "N") == "Y")
    c_deep_structural = sum(1 for i in range(2, 6) if c_deep_scores.get(f"A{i}", "N") == "Y")

    if c_std_a1 in ("Y", "P") and c_std_structural <= 1 and c_deep_structural >= 3:
        st.success("""
        **Surface vs Structural distinction confirmed!**

        Agent C (standard) uses UX vocabulary (A1=Y) but lacks causal grounding (A2-A5 low)
        → **Surface similarity**: sounds like user research but isn't structurally grounded.

        Agent C (deep) specifies source schemas, expected behaviors, and causal chains (A2-A5 high)
        → **Structural alignment**: genuine mapping between user cognition and interface features.

        *This demonstrates that producing user-research-like language ≠ performing user-research reasoning.*
        (Thagard, 2005: powerful analogies require structural correspondence, not just surface similarity)
        """)
    else:
        a_level = score_results.get("Agent A\n(Browser)", {}).get("level", "?")
        st.info(f"""
        **Framework discrimination observed.**
        Agent A classified as {a_level} (reactive, no schema representation).
        See the heatmap above for per-item scoring differences across agents.
        The pattern of schema items (S1-S6) vs alignment items (A1-A5) reveals
        which agents maintain genuine cognitive representations versus surface patterns.
        """)

    # ── Footer ────────────────────────────────────────────────────────────
    st.divider()
    st.caption(
        "CRUM Agent Diagnostic Tool | CS6795 Cognitive Science | "
        "Georgia Institute of Technology | Based on Thagard (2005) "
        "*Mind: Introduction to Cognitive Science*"
    )
