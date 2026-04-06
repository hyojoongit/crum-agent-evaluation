"""
Agent A: Simulated Browser Automation Log Generator
Generates Agent A-style logs by analyzing screenshots reactively (no schema).
Uses the same prompt pattern as the real OmniParserAgent's screen_analyzer.py.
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


# This prompt mirrors the ACTUAL Agent A prompt from agent/thinking/screen_analyzer.py
# Key: NO schema, NO stored expectations, purely reactive
SCREEN_ANALYSIS_PROMPT = """Analyze this screenshot to determine the next action for task completion.

**Global Task:** {task_goal}

**Recent History:**
{history_text}

**Your Job:**
1. Analyze the current screen state
2. Determine what action to take next to progress toward the global task
3. If task is complete, set completed: true

**CRITICAL:**
- DO NOT repeat the same action if it already succeeded
- Login/sign-in pages are NOT the destination - they are gateways
- Only mark completed:true when you've reached the actual destination/goal

**Response Format (JSON only):**
{{
    "screen_task": "What to do on this screen",
    "reasoning": "Why this action will progress toward the goal",
    "completed": false,
    "action_type": "click/type/scroll/wait",
    "target": "element to interact with",
    "value": null
}}

Now analyze and respond with JSON only:"""


def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def analyze_screenshot(client, screenshot_path, task_goal, history, step_num, model="gpt-4o-mini"):
    history_text = ""
    if history:
        for h in history[-3:]:
            history_text += f"Step {h['step']}: {h.get('action_type', 'unknown')} -> {h.get('target', 'N/A')}\n"
    if not history_text:
        history_text = "No history yet - this is the first step"

    prompt = SCREEN_ANALYSIS_PROMPT.format(
        task_goal=task_goal,
        history_text=history_text,
    )

    image_b64 = encode_image(screenshot_path)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a web automation expert. Respond with valid JSON only."},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}", "detail": "high"}},
                ],
            },
        ],
        max_tokens=500,
        temperature=0.1,
    )

    raw = response.choices[0].message.content.strip()
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(raw[start:end])
    return {"error": "Failed to parse", "raw": raw}


def run_agent_a(task_dir: str, task_goal: str, task_id: str, output_dir: str):
    """Run Agent A simulation on task screenshots."""
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    task_path = Path(task_dir)
    screenshots = sorted(task_path.glob("*.png"))

    if not screenshots:
        print(f"No screenshots found in {task_dir}")
        return

    log = {
        "agent_type": "agent_a_browser",
        "task_id": task_id,
        "task_goal": task_goal,
        "timestamp": datetime.now().isoformat(),
        "steps": [],
    }

    history = []
    for i, screenshot in enumerate(screenshots, 1):
        print(f"  Analyzing {screenshot.name} (reactive)...")
        result = analyze_screenshot(client, str(screenshot), task_goal, history, i)
        result["step"] = i
        result["screenshot"] = screenshot.name
        result["success"] = True  # Simulated success
        log["steps"].append(result)
        history.append(result)

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    log_file = out_path / f"agent_a_{task_id}.json"
    with open(log_file, "w") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {log_file}")
    return log


if __name__ == "__main__":
    import yaml

    tasks_yaml = Path(__file__).resolve().parent.parent / "tasks" / "task_definitions.yaml"
    with open(tasks_yaml) as f:
        tasks = yaml.safe_load(f)["tasks"]

    output_base = Path(__file__).resolve().parent.parent / "logs" / "agent_a"

    for task in tasks:
        task_dir = Path(__file__).resolve().parent.parent / "tasks" / task["task_id"].lower()
        print(f"\n=== Agent A: {task['name']} ===")
        run_agent_a(
            task_dir=str(task_dir),
            task_goal=task["goal"],
            task_id=task["task_id"],
            output_dir=str(output_base),
        )
