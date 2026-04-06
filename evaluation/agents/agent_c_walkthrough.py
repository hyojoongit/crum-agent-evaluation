"""
Agent C: Interview-Style Cognitive Walkthrough Agent
Analyzes pre-captured screenshots through 3 prompt depth variants.
Tests the surface similarity vs structural alignment distinction.
"""

import json
import base64
import sys
import os
from pathlib import Path
from datetime import datetime

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")


# ── Three prompt depth variants ──────────────────────────────────────────────

VARIANT_SHALLOW = """You are a UX researcher. Look at this screenshot and identify usability issues.

TASK the user is trying to accomplish: {task_goal}
This is step {step_num} of the interaction.

List any problems a user might encounter on this screen.

Respond with JSON:
{{
    "usability_issues": ["issue 1", "issue 2", ...],
    "severity": "low/medium/high",
    "recommendation": "What could be improved",
    "reasoning": "Why these are issues"
}}

Respond with valid JSON only."""


VARIANT_STANDARD = """You are a UX researcher performing a cognitive walkthrough.

TASK: {task_goal}
This is step {step_num} of the interaction.

For this screen, answer these cognitive walkthrough questions:
1. Will the user know what to do on this screen to make progress?
2. Will the user notice the correct action is available?
3. Will the user understand that the correct action leads to their goal?
4. After acting, will the user know they made progress?

Also identify:
- What the user expects to see on this screen
- What might confuse the user
- What mental model the user might apply

Respond with JSON:
{{
    "will_know_what_to_do": true/false,
    "will_notice_action": true/false,
    "will_understand_connection": true/false,
    "will_know_progress": true/false,
    "user_expectation": "What the user expects to see here",
    "confusion_points": ["point 1", ...],
    "mental_model": "What mental model the user might apply",
    "reasoning": "Explanation of the analysis"
}}

Respond with valid JSON only."""


VARIANT_DEEP = """You are a cognitive scientist analyzing user interaction through schema theory.

TASK: {task_goal}
This is step {step_num} of the interaction.

Perform a mechanistic cognitive analysis using schema theory (Thagard, 2005).
For this screen, you MUST specify ALL of the following:

1. SOURCE SCHEMA: What specific prior experience or interface would form the user's
   expectations? Name a concrete source (e.g., "Amazon checkout flow", "iOS Settings app").

2. SCHEMA SLOTS AND DEFAULTS: What specific expectations (default slot values) does
   this source schema create? (e.g., "after clicking checkout, a shipping form appears")

3. ACTUAL INTERFACE BEHAVIOR: What does this screen actually show or do?

4. MISMATCH ANALYSIS: Is there a mismatch between the schema's defaults and the
   actual behavior? If yes, specify exactly what differs.

5. CAUSAL CHAIN: If there is a mismatch, trace the causal chain:
   Source schema → Expected behavior → Actual behavior → Why this specific mismatch
   causes confusion (what cognitive process is disrupted).

6. PREDICTED USER BEHAVIOR: Based on the schema violation (or match), what would
   the user actually do next? Would they hesitate, make an error, or proceed smoothly?

Respond with JSON:
{{
    "source_schema": "Name and describe the specific source schema",
    "schema_defaults": ["expected default 1", "expected default 2", ...],
    "actual_behavior": "What this screen actually shows/does",
    "has_mismatch": true/false,
    "mismatch_detail": "Specific difference between expected and actual (or null)",
    "causal_chain": "Source schema → expected → actual → why confusion occurs (or null if no mismatch)",
    "predicted_user_behavior": "What the user would do next and why",
    "confidence": "How confident is this analysis (low/medium/high)",
    "reasoning": "Full mechanistic explanation"
}}

Respond with valid JSON only."""


VARIANTS = {
    "shallow": VARIANT_SHALLOW,
    "standard": VARIANT_STANDARD,
    "deep": VARIANT_DEEP,
}


def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def analyze_screenshot(client, screenshot_path, task_goal, variant_key, step_num, model="gpt-4o-mini"):
    prompt_template = VARIANTS[variant_key]
    prompt = prompt_template.format(task_goal=task_goal, step_num=step_num)

    image_b64 = encode_image(screenshot_path)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}", "detail": "high"}},
                ],
            }
        ],
        max_tokens=1000,
        temperature=0.3,
    )

    raw = response.choices[0].message.content.strip()
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(raw[start:end])
    return {"error": "Failed to parse", "raw": raw}


def run_agent_c(task_dir: str, task_goal: str, task_id: str, variant_key: str, output_dir: str):
    """Run Agent C on a task's screenshots with a given prompt variant."""
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    task_path = Path(task_dir)
    screenshots = sorted(task_path.glob("*.png"))

    if not screenshots:
        print(f"No screenshots found in {task_dir}")
        return

    log = {
        "agent_type": "agent_c_walkthrough",
        "variant": variant_key,
        "task_id": task_id,
        "task_goal": task_goal,
        "timestamp": datetime.now().isoformat(),
        "steps": [],
    }

    for i, screenshot in enumerate(screenshots, 1):
        print(f"  Analyzing {screenshot.name} [{variant_key}]...")
        result = analyze_screenshot(client, str(screenshot), task_goal, variant_key, i)
        result["step"] = i
        result["screenshot"] = screenshot.name
        log["steps"].append(result)

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    log_file = out_path / f"agent_c_{variant_key}_{task_id}.json"
    with open(log_file, "w") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {log_file}")
    return log


if __name__ == "__main__":
    import yaml

    tasks_yaml = Path(__file__).resolve().parent.parent / "tasks" / "task_definitions.yaml"
    with open(tasks_yaml) as f:
        tasks = yaml.safe_load(f)["tasks"]

    output_base = Path(__file__).resolve().parent.parent / "logs" / "agent_c"

    for task in tasks:
        task_dir = Path(__file__).resolve().parent.parent / "tasks" / task["task_id"].lower()
        for variant_key in VARIANTS:
            print(f"\n=== Task: {task['name']} | Variant: {variant_key} ===")
            run_agent_c(
                task_dir=str(task_dir),
                task_goal=task["goal"],
                task_id=task["task_id"],
                variant_key=variant_key,
                output_dir=str(output_base),
            )
