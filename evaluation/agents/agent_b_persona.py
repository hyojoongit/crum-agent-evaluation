"""
Agent B: Persona-Prompted Screenshot Analyst
Analyzes pre-captured screenshots through a user persona lens.
Does NOT automate a browser — uses Agent A's screenshots as input.
"""

import json
import base64
import sys
import os
from pathlib import Path
from datetime import datetime

from openai import OpenAI

# Load API key from .env or config
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")


PERSONAS = {
    "elderly_novice": {
        "name": "Margaret",
        "description": (
            "You are Margaret, a 68-year-old retired schoolteacher. "
            "You use the internet mainly for email (Gmail) and reading news. "
            "You have never shopped online before. You are familiar with Google search. "
            "You find most websites overwhelming and prefer large, clearly labeled buttons. "
            "When something unexpected happens on screen, you tend to feel anxious and "
            "look for a 'back' button or ask a family member for help."
        ),
        "tech_literacy": "low",
        "recognized_patterns": ["search bar at top", "blue underlined links", "back button"],
    },
    "tech_savvy": {
        "name": "Jason",
        "description": (
            "You are Jason, a 28-year-old software engineer. "
            "You shop online daily (Amazon, eBay, specialized stores). "
            "You use keyboard shortcuts, inspect elements, and notice dark patterns. "
            "You have strong expectations about how e-commerce and web apps should work "
            "based on years of daily use. When something is non-standard, you notice "
            "immediately and can usually figure out a workaround."
        ),
        "tech_literacy": "high",
        "recognized_patterns": ["hamburger menu", "search filters", "breadcrumbs", "modal dialogs"],
    },
}


ANALYSIS_PROMPT = """You are simulating a specific user persona interacting with a website.
Stay completely in character. Do NOT use expert UX knowledge that this persona would not have.

PERSONA:
{persona_description}

TASK: {task_goal}

You are looking at step {step_num} of the interaction. Analyze this screenshot AS THIS PERSONA and respond with JSON:

{{
    "what_i_see": "Describe what this persona notices on the screen (they may miss non-obvious elements)",
    "what_i_expect": "What this persona expected to see at this point, based on their prior experience",
    "expectation_source": "Which specific prior experience or website formed this expectation (be concrete, or say 'none' if no specific expectation)",
    "matches_expectation": true/false,
    "mismatch_description": "If false: what specifically is different from what was expected (or null if matches)",
    "emotional_reaction": "How this persona feels right now (confused, confident, frustrated, etc.)",
    "next_action": "What this persona would do next on this screen",
    "would_need_help": true/false,
    "reasoning": "Brief explanation of this persona's thought process"
}}

Respond with valid JSON only."""


def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def analyze_screenshot(client, screenshot_path, task_goal, persona_key, step_num, model="gpt-4o-mini"):
    persona = PERSONAS[persona_key]
    prompt = ANALYSIS_PROMPT.format(
        persona_description=persona["description"],
        task_goal=task_goal,
        step_num=step_num,
    )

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
        max_tokens=800,
        temperature=0.4,
    )

    raw = response.choices[0].message.content.strip()
    # Extract JSON
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(raw[start:end])
    return {"error": "Failed to parse", "raw": raw}


def run_agent_b(task_dir: str, task_goal: str, task_id: str, persona_key: str, output_dir: str):
    """Run Agent B on a task's screenshots with a given persona."""
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    task_path = Path(task_dir)
    screenshots = sorted(task_path.glob("*.png"))

    if not screenshots:
        print(f"No screenshots found in {task_dir}")
        return

    log = {
        "agent_type": "agent_b_persona",
        "persona": persona_key,
        "persona_name": PERSONAS[persona_key]["name"],
        "task_id": task_id,
        "task_goal": task_goal,
        "timestamp": datetime.now().isoformat(),
        "steps": [],
    }

    for i, screenshot in enumerate(screenshots, 1):
        print(f"  Analyzing {screenshot.name} as {PERSONAS[persona_key]['name']}...")
        result = analyze_screenshot(client, str(screenshot), task_goal, persona_key, i)
        result["step"] = i
        result["screenshot"] = screenshot.name
        log["steps"].append(result)

    # Save log
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    log_file = out_path / f"agent_b_{persona_key}_{task_id}.json"
    with open(log_file, "w") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {log_file}")
    return log


if __name__ == "__main__":
    import yaml

    # Load task definitions
    tasks_yaml = Path(__file__).resolve().parent.parent / "tasks" / "task_definitions.yaml"
    with open(tasks_yaml) as f:
        tasks = yaml.safe_load(f)["tasks"]

    output_base = Path(__file__).resolve().parent.parent / "logs" / "agent_b"

    for task in tasks:
        task_dir = Path(__file__).resolve().parent.parent / "tasks" / task["task_id"].lower()
        for persona_key in PERSONAS:
            print(f"\n=== Task: {task['name']} | Persona: {PERSONAS[persona_key]['name']} ===")
            run_agent_b(
                task_dir=str(task_dir),
                task_goal=task["goal"],
                task_id=task["task_id"],
                persona_key=persona_key,
                output_dir=str(output_base),
            )
