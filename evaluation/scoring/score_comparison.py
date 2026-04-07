"""
Cross-tool CRUM comparison scoring.
Scores: UXAgent, GPT-4o-mini baseline, CWGPT-reproduced, our Deep prompt.
All on the same task (GaTech admissions).
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

from openai import OpenAI

CLIENT = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
CHECKLIST_ITEMS = ["S1","S2","S3","S4","S5","S6","A1","A2","A3","A4","A5"]
SCORE_MAP = {"Y": 2, "P": 1, "N": 0}


def score_with_llm(agent_label: str, agent_output: str) -> dict:
    """Score agent output against CRUM checklist."""
    import time
    time.sleep(2)  # rate limit buffer

    resp = CLIENT.chat.completions.create(
        model="gpt-4o-mini", max_tokens=1500, temperature=0.1,
        messages=[
            {"role": "system", "content": "You are an EXTREMELY strict cognitive science evaluator. Respond with valid JSON only."},
            {"role": "user", "content": f"""Score this agent output against the CRUM diagnostic checklist.

CRITICAL RULES:
- S3 (Names schema): "University website" = N. Must name SPECIFIC site (e.g., "MIT admissions page"). Generic = N.
- S6 (Prior experience): "Prior experience" = N. Must name SPECIFIC experience. Vague = N.
- A2 (Source specified): Must be CONCRETE prior interface (e.g., "Amazon.com"). Generic category = N.
- A3 (Expected behavior): Must be SPECIFIC behavior from named source, not generic UX principle. "Clear navigation" = N.
- A5 (Causal chain): "Expected X, got Y, confused" is TAUTOLOGY = N. Must explain cognitive mechanism.

Items:
S1: Maintains explicit expected flow?
S2: Detects expectation violations?
S3: Names specific schema?
S4: Distinguishes own vs user expectations?
S5: Predicts user-specific violations?
S6: References specific prior experience?
A1: Uses UX vocabulary?
A2: Specifies concrete source schema?
A3: Specifies expected behavior from source?
A4: Specifies actual behavior?
A5: Articulates cognitive causal chain?

Scale: Y=specific evidence, P=vague/generic, N=absent/tautological

AGENT: {agent_label}
OUTPUT:
{agent_output[:3000]}

JSON: {{"S1":"Y/P/N","S2":"Y/P/N","S3":"Y/P/N","S4":"Y/P/N","S5":"Y/P/N","S6":"Y/P/N","A1":"Y/P/N","A2":"Y/P/N","A3":"Y/P/N","A4":"Y/P/N","A5":"Y/P/N"}}"""}
        ])

    raw = resp.choices[0].message.content.strip()
    s, e = raw.find("{"), raw.rfind("}") + 1
    scores = json.loads(raw[s:e]) if s >= 0 and e > s else {}

    # Level classification
    s1, s2, s4, s5 = scores.get("S1","N"), scores.get("S2","N"), scores.get("S4","N"), scores.get("S5","N")
    if s4 == "Y" and s5 in ("Y","P"):
        level = "L3"
    elif s1 in ("Y","P") and s2 in ("Y","P"):
        level = "L2"
    else:
        level = "L1"

    # Alignment
    a1 = scores.get("A1","N")
    struct_y = sum(1 for i in range(2,6) if scores.get(f"A{i}","N") == "Y")
    alignment = "structural" if struct_y >= 3 else ("surface" if a1 in ("Y","P") and struct_y <= 1 else "mixed")

    total = sum(SCORE_MAP.get(scores.get(k,"N"), 0) for k in CHECKLIST_ITEMS)

    return {
        "agent": agent_label,
        "scores": scores,
        "total": total,
        "max": 22,
        "level": level,
        "alignment": alignment,
    }


def load_uxagent_output() -> str:
    """Load UXAgent memory trace as text."""
    trace_dir = Path("/tmp/UXAgent/runs")
    latest = sorted(trace_dir.iterdir())[-1]
    trace_file = list(latest.glob("*.txt"))[0]
    with open(trace_file) as f:
        return f.read()


def run_gpt_baseline(task: str, screenshot_path: str) -> str:
    """GPT-4o-mini with zero prompting."""
    import base64, time
    time.sleep(2)
    with open(screenshot_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    resp = CLIENT.chat.completions.create(
        model="gpt-4o-mini", max_tokens=1000, temperature=0.2,
        messages=[{"role":"user","content":[
            {"type":"image_url","image_url":{"url":f"data:image/png;base64,{b64}","detail":"high"}},
            {"type":"text","text":f"Analyze this website screenshot. Task: {task}. What usability issues might a user face?"}
        ]}])
    return resp.choices[0].message.content


def run_cwgpt_reproduced(task: str, screenshot_path: str) -> str:
    """Reproduce CWGPT's cognitive walkthrough method."""
    import base64, time
    time.sleep(2)
    with open(screenshot_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    resp = CLIENT.chat.completions.create(
        model="gpt-4o-mini", max_tokens=1000, temperature=0.2,
        messages=[{"role":"user","content":[
            {"type":"image_url","image_url":{"url":f"data:image/png;base64,{b64}","detail":"high"}},
            {"type":"text","text":f"""Perform a Cognitive Walkthrough evaluation for this interface.
Task: {task}

For the user's goal, answer these standard CW questions:
1. Will the user try to achieve the right effect?
2. Will the user notice that the correct action is available?
3. Will the user associate the correct action with the desired effect?
4. If the correct action is performed, will the user see that progress is being made?

Also identify: user expectations, confusion points, and what mental model the user might apply."""}
        ]}])
    return resp.choices[0].message.content


def run_our_deep(task: str, screenshot_path: str) -> str:
    """Our schema-theory deep prompt."""
    import base64, time
    time.sleep(2)
    with open(screenshot_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    resp = CLIENT.chat.completions.create(
        model="gpt-4o-mini", max_tokens=1000, temperature=0.2,
        messages=[{"role":"user","content":[
            {"type":"image_url","image_url":{"url":f"data:image/png;base64,{b64}","detail":"high"}},
            {"type":"text","text":f"""You are a cognitive scientist analyzing this interface through schema theory (Thagard, 2005).
Task: {task}

You MUST specify ALL of the following:
1. SOURCE SCHEMA: Name a SPECIFIC prior website/app (e.g., "MIT admissions page", "CommonApp portal") that would form the user's expectations. Do NOT use generic categories like "university website."
2. SCHEMA DEFAULTS: What SPECIFIC expectations does that source create? (e.g., "deadline banner at top of page")
3. ACTUAL BEHAVIOR: What does this screen actually show?
4. MISMATCH: What specifically differs between expected and actual?
5. CAUSAL CHAIN: Explain the COGNITIVE MECHANISM — why does this specific mismatch disrupt the user's information processing? (Do NOT just say "expected X, got Y, therefore confused" — explain what cognitive process is disrupted.)
6. PREDICTED BEHAVIOR: What would the user actually do as a result?"""}
        ]}])
    return resp.choices[0].message.content


if __name__ == "__main__":
    TASK = "Find the admissions page and check application deadlines"
    SCREENSHOT = "evaluation/tasks/t2/01_explore_page.png"

    # Capture a fresh GaTech screenshot
    print("Capturing GaTech screenshot...")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page(viewport={"width":1280,"height":720})
        page.goto("https://www.gatech.edu", timeout=30000, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        page.screenshot(path="/tmp/gatech_comparison.png")
        browser.close()
    SCREENSHOT = "/tmp/gatech_comparison.png"

    results = []

    # 1. UXAgent
    print("\n=== Scoring UXAgent ===")
    uxagent_output = load_uxagent_output()
    results.append(score_with_llm("UXAgent (CHI 2025)", uxagent_output))

    # 2. GPT-4o-mini baseline
    print("=== Scoring GPT-4o-mini Baseline ===")
    baseline_output = run_gpt_baseline(TASK, SCREENSHOT)
    print(f"  Output: {baseline_output[:200]}...")
    results.append(score_with_llm("GPT-4o-mini (Baseline)", baseline_output))

    # 3. CWGPT reproduced
    print("=== Scoring CWGPT Reproduced ===")
    cwgpt_output = run_cwgpt_reproduced(TASK, SCREENSHOT)
    print(f"  Output: {cwgpt_output[:200]}...")
    results.append(score_with_llm("CWGPT Reproduced (CW 4Q)", cwgpt_output))

    # 4. Our Deep prompt
    print("=== Scoring Our Deep Prompt ===")
    deep_output = run_our_deep(TASK, SCREENSHOT)
    print(f"  Output: {deep_output[:200]}...")
    results.append(score_with_llm("Our Deep (Schema Theory)", deep_output))

    # Print comparison table
    print(f"\n{'='*90}")
    print(f"{'Tool':<30} {'Level':>5} {'Align':>12} {'Score':>6}  S1 S2 S3 S4 S5 S6 A1 A2 A3 A4 A5")
    print(f"{'-'*90}")
    for r in results:
        items = " ".join(f"{r['scores'].get(k,'?'):>2}" for k in CHECKLIST_ITEMS)
        print(f"{r['agent']:<30} {r['level']:>5} {r['alignment']:>12} {r['total']:>3}/{r['max']}  {items}")
    print(f"{'='*90}")

    # Save results
    out_path = Path("evaluation/scoring/scores/comparison_results.json")
    with open(out_path, "w") as f:
        json.dump({
            "task": TASK,
            "timestamp": datetime.now().isoformat(),
            "results": results,
            "raw_outputs": {
                "uxagent": uxagent_output[:2000],
                "baseline": baseline_output,
                "cwgpt": cwgpt_output,
                "deep": deep_output,
            }
        }, f, indent=2, ensure_ascii=False)
    print(f"\nSaved to {out_path}")
