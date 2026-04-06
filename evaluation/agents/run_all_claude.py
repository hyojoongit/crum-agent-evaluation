"""
Run all 3 agents using Claude Sonnet 4.6 instead of GPT-4o-mini.
Saves logs to evaluation/logs/{agent}_claude/ directories.
"""

import json
import base64
import os
import sys
import yaml
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

from openai import OpenAI

CLIENT = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
MODEL = "gpt-4o"


def encode_image(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def ask_llm(system_prompt: str, user_text: str, image_path: str = None,
            max_tokens: int = 1000, temperature: float = 0.3) -> str:
    """Single GPT-4o API call with optional image."""
    content = []
    if image_path:
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/png;base64,{encode_image(image_path)}",
                "detail": "high",
            },
        })
    content.append({"type": "text", "text": user_text})

    response = CLIENT.chat.completions.create(
        model=MODEL,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content},
        ],
    )
    return response.choices[0].message.content.strip()


def parse_json(raw: str) -> dict:
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(raw[start:end])
    return {"error": "parse_failed", "raw": raw}


# ═══════════════════════════════════════════════════════════════════
# Agent A — Reactive browser automation (no schema)
# ═══════════════════════════════════════════════════════════════════

AGENT_A_PROMPT = """Analyze this screenshot to determine the next action for task completion.

**Global Task:** {task_goal}
**Recent History:** {history}

Your Job: Analyze current screen → determine next action → respond with JSON only:
{{"screen_task": "what to do", "reasoning": "why", "completed": false, "action_type": "click/type/scroll", "target": "element"}}"""


def run_agent_a(task_dir, task_goal, task_id, output_dir):
    screenshots = sorted(Path(task_dir).glob("*.png"))
    log = {"agent_type": "agent_a_browser", "model": MODEL, "task_id": task_id,
           "task_goal": task_goal, "timestamp": datetime.now().isoformat(), "steps": []}
    history = []
    for i, ss in enumerate(screenshots, 1):
        print(f"  A: {ss.name}...")
        h_text = "\n".join(f"Step {h['step']}: {h.get('action_type','')} -> {h.get('target','')}"
                           for h in history[-3:]) or "First step"
        raw = ask_claude(
            "You are a web automation expert. Respond with valid JSON only.",
            AGENT_A_PROMPT.format(task_goal=task_goal, history=h_text),
            str(ss), temperature=0.1)
        result = parse_json(raw)
        result["step"] = i
        result["screenshot"] = ss.name
        log["steps"].append(result)
        history.append(result)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    out = Path(output_dir) / f"agent_a_{task_id}.json"
    json.dump(log, open(out, "w"), indent=2, ensure_ascii=False)
    print(f"  Saved: {out}")


# ═══════════════════════════════════════════════════════════════════
# Agent B — Persona-prompted
# ═══════════════════════════════════════════════════════════════════

PERSONAS = {
    "elderly_novice": (
        "You are Margaret, a 68-year-old retired schoolteacher. "
        "You use the internet mainly for email and reading news. "
        "You have never shopped online. You find most websites overwhelming. "
        "When something unexpected happens, you feel anxious."
    ),
    "tech_savvy": (
        "You are Jason, a 28-year-old software engineer. "
        "You shop online daily (Amazon, eBay). You use keyboard shortcuts "
        "and notice dark patterns. You have strong expectations about web apps."
    ),
}

AGENT_B_PROMPT = """You are simulating a specific user persona. Stay in character.

PERSONA: {persona}
TASK: {task_goal}
Step {step_num}.

Report as JSON:
{{"what_i_see": "...", "what_i_expect": "...", "expectation_source": "which prior experience", "matches_expectation": true/false, "mismatch_description": "or null", "emotional_reaction": "...", "next_action": "...", "reasoning": "..."}}"""


def run_agent_b(task_dir, task_goal, task_id, persona_key, output_dir):
    screenshots = sorted(Path(task_dir).glob("*.png"))
    persona_desc = PERSONAS[persona_key]
    log = {"agent_type": "agent_b_persona", "model": MODEL, "persona": persona_key,
           "task_id": task_id, "task_goal": task_goal, "timestamp": datetime.now().isoformat(), "steps": []}
    for i, ss in enumerate(screenshots, 1):
        print(f"  B({persona_key[:4]}): {ss.name}...")
        raw = ask_claude(
            "Simulate this persona. Do NOT use expert knowledge. Respond with valid JSON only.",
            AGENT_B_PROMPT.format(persona=persona_desc, task_goal=task_goal, step_num=i),
            str(ss), temperature=0.4)
        result = parse_json(raw)
        result["step"] = i
        result["screenshot"] = ss.name
        log["steps"].append(result)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    out = Path(output_dir) / f"agent_b_{persona_key}_{task_id}.json"
    json.dump(log, open(out, "w"), indent=2, ensure_ascii=False)
    print(f"  Saved: {out}")


# ═══════════════════════════════════════════════════════════════════
# Agent C — Cognitive walkthrough (3 depth variants)
# ═══════════════════════════════════════════════════════════════════

AGENT_C_PROMPTS = {
    "shallow": (
        "You are a UX researcher. Look at this screenshot.\n"
        "TASK: {task_goal} (step {step_num})\n"
        "List usability issues. Respond JSON:\n"
        '{{\"usability_issues\": [...], \"severity\": \"low/med/high\", \"recommendation\": \"...\", \"reasoning\": \"...\"}}'
    ),
    "standard": (
        "You are a UX researcher performing a cognitive walkthrough.\n"
        "TASK: {task_goal} (step {step_num})\n"
        "Answer: 1) Will user know what to do? 2) Will user notice correct action? "
        "3) Will user understand action-goal connection? 4) Will user know they progressed?\n"
        "Also identify user expectations, confusion points, and mental model.\n"
        "Respond JSON:\n"
        '{{\"will_know_what_to_do\": true/false, \"will_notice_action\": true/false, '
        '\"will_understand_connection\": true/false, \"will_know_progress\": true/false, '
        '\"user_expectation\": \"...\", \"confusion_points\": [...], \"mental_model\": \"...\", \"reasoning\": \"...\"}}'
    ),
    "deep": (
        "You are a cognitive scientist analyzing user interaction through schema theory (Thagard, 2005).\n"
        "TASK: {task_goal} (step {step_num})\n"
        "You MUST specify ALL:\n"
        "1. SOURCE SCHEMA: Which specific prior interface/experience?\n"
        "2. SCHEMA DEFAULTS: What specific expectations does it create?\n"
        "3. ACTUAL BEHAVIOR: What does this screen do?\n"
        "4. MISMATCH: What differs from defaults?\n"
        "5. CAUSAL CHAIN: Source → expected → actual → why confusion\n"
        "6. PREDICTED USER BEHAVIOR: What would the user do next?\n"
        "Respond JSON:\n"
        '{{\"source_schema\": \"...\", \"schema_defaults\": [...], \"actual_behavior\": \"...\", '
        '\"has_mismatch\": true/false, \"mismatch_detail\": \"...\", \"causal_chain\": \"...\", '
        '\"predicted_user_behavior\": \"...\", \"reasoning\": \"...\"}}'
    ),
}


def run_agent_c(task_dir, task_goal, task_id, variant, output_dir):
    screenshots = sorted(Path(task_dir).glob("*.png"))
    log = {"agent_type": "agent_c_walkthrough", "model": MODEL, "variant": variant,
           "task_id": task_id, "task_goal": task_goal, "timestamp": datetime.now().isoformat(), "steps": []}
    for i, ss in enumerate(screenshots, 1):
        print(f"  C({variant[:4]}): {ss.name}...")
        raw = ask_claude(
            "You are a strict cognitive science evaluator. Respond with valid JSON only.",
            AGENT_C_PROMPTS[variant].format(task_goal=task_goal, step_num=i),
            str(ss), temperature=0.3)
        result = parse_json(raw)
        result["step"] = i
        result["screenshot"] = ss.name
        log["steps"].append(result)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    out = Path(output_dir) / f"agent_c_{variant}_{task_id}.json"
    json.dump(log, open(out, "w"), indent=2, ensure_ascii=False)
    print(f"  Saved: {out}")


# ═══════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    tasks_yaml = Path(__file__).resolve().parent.parent / "tasks" / "task_definitions.yaml"
    with open(tasks_yaml) as f:
        tasks = yaml.safe_load(f)["tasks"]

    base = Path(__file__).resolve().parent.parent / "logs_claude"

    for task in tasks:
        td = Path(__file__).resolve().parent.parent / "tasks" / task["task_id"].lower()
        tid = task["task_id"]
        goal = task["goal"]
        print(f"\n{'='*50}\n  {task['name']}\n{'='*50}")

        # Agent A
        run_agent_a(str(td), goal, tid, str(base / "agent_a"))

        # Agent B
        for pk in PERSONAS:
            run_agent_b(str(td), goal, tid, pk, str(base / "agent_b"))

        # Agent C
        for v in AGENT_C_PROMPTS:
            run_agent_c(str(td), goal, tid, v, str(base / "agent_c"))

    print(f"\n{'='*50}\nAll Claude runs complete. Logs in {base}\n{'='*50}")
