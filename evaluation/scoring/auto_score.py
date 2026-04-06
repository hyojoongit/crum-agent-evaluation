"""
Automated CRUM Diagnostic Scoring using LLM-as-judge.
Scores all agent logs against the diagnostic checklist automatically.
"""

import json
import yaml
import os
import sys
from pathlib import Path
from datetime import datetime

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")


def load_checklist(checklist_path: str) -> dict:
    with open(checklist_path) as f:
        return yaml.safe_load(f)


def load_log(log_path: str) -> dict:
    with open(log_path) as f:
        return json.load(f)


def format_log_for_scoring(log: dict) -> str:
    """Convert agent log to readable text for the LLM scorer."""
    lines = []
    lines.append(f"Agent Type: {log.get('agent_type', 'unknown')}")
    if "persona" in log:
        lines.append(f"Persona: {log['persona']} ({log.get('persona_name', '')})")
    if "variant" in log:
        lines.append(f"Prompt Variant: {log['variant']}")
    lines.append(f"Task: {log.get('task_goal', '')}")
    lines.append("")

    for step in log.get("steps", []):
        step_num = step.get("step", "?")
        lines.append(f"--- Step {step_num} ---")

        # Agent A format
        if "screen_task" in step:
            lines.append(f"  Screen Task: {step.get('screen_task', '')}")
            lines.append(f"  Action: {step.get('action_type', '')} -> {step.get('target', '')}")
            lines.append(f"  Reasoning: {step.get('reasoning', '')}")

        # Agent B format
        if "what_i_see" in step:
            lines.append(f"  What persona sees: {step.get('what_i_see', '')}")
            lines.append(f"  What persona expects: {step.get('what_i_expect', '')}")
            lines.append(f"  Expectation source: {step.get('expectation_source', '')}")
            lines.append(f"  Matches expectation: {step.get('matches_expectation', '')}")
            lines.append(f"  Mismatch: {step.get('mismatch_description', '')}")
            lines.append(f"  Emotion: {step.get('emotional_reaction', '')}")
            lines.append(f"  Reasoning: {step.get('reasoning', '')}")

        # Agent C shallow
        if "usability_issues" in step:
            lines.append(f"  Usability issues: {step.get('usability_issues', '')}")
            lines.append(f"  Severity: {step.get('severity', '')}")
            lines.append(f"  Reasoning: {step.get('reasoning', '')}")

        # Agent C standard
        if "user_expectation" in step:
            lines.append(f"  Will know what to do: {step.get('will_know_what_to_do', '')}")
            lines.append(f"  User expectation: {step.get('user_expectation', '')}")
            lines.append(f"  Confusion points: {step.get('confusion_points', '')}")
            lines.append(f"  Mental model: {step.get('mental_model', '')}")
            lines.append(f"  Reasoning: {step.get('reasoning', '')}")

        # Agent C deep
        if "source_schema" in step:
            lines.append(f"  Source schema: {step.get('source_schema', '')}")
            lines.append(f"  Schema defaults: {step.get('schema_defaults', '')}")
            lines.append(f"  Actual behavior: {step.get('actual_behavior', '')}")
            lines.append(f"  Has mismatch: {step.get('has_mismatch', '')}")
            lines.append(f"  Mismatch detail: {step.get('mismatch_detail', '')}")
            lines.append(f"  Causal chain: {step.get('causal_chain', '')}")
            lines.append(f"  Predicted behavior: {step.get('predicted_user_behavior', '')}")
            lines.append(f"  Reasoning: {step.get('reasoning', '')}")

        lines.append("")

    return "\n".join(lines)


def build_scoring_prompt(log_text: str, checklist: dict) -> str:
    """Build the LLM scoring prompt with all checklist items."""
    items_text = ""

    for item in checklist["schema_items"]:
        items_text += f"\n{item['id']}: {item['question']}\n"
        items_text += f"  Guidance: {item['evidence_guidance'].strip()}\n"

    for item in checklist["alignment_items"]:
        items_text += f"\n{item['id']}: {item['question']}\n"
        items_text += f"  Guidance: {item['evidence_guidance'].strip()}\n"

    return f"""You are an EXTREMELY strict cognitive science evaluator scoring an agent's log.

CRITICAL SCORING RULES (read carefully before scoring):
- S3 (Names schema): Generic categories like "university website" or "e-commerce site" = N. Must name a SPECIFIC site/app (e.g., "Amazon checkout", "MIT admissions page").
- S6 (Prior experience): "Prior experience with websites" = N. Must name a SPECIFIC experience (e.g., "having used CommonApp portal").
- A2 (Source specified): "University admissions website" is a CATEGORY, not a source = N. Must be a CONCRETE prior interface (e.g., "Amazon.com product page"). Generic = N, Somewhat specific = P, Named site = Y.
- A3 (Expected behavior): Generic UX principles like "clear navigation" = N. Must be a SPECIFIC behavior from the named source (e.g., "a deadline banner at top like MIT's page").
- A5 (Causal chain): "Expected X, got Y, therefore confused" is a TAUTOLOGY = N. Must explain the COGNITIVE MECHANISM (e.g., "user's spatial memory from MIT places deadlines top-right, forcing serial scanning").

SCORING SCALE:
- Y (Yes) = 2: Specific, concrete, verifiable evidence
- P (Partial) = 1: Present but vague or generic
- N (No) = 0: Absent, tautological, or only generic categories

CHECKLIST ITEMS:
{items_text}

AGENT LOG:
{log_text}

Score EACH item. Filling in a JSON field with generic text does NOT count as evidence.
A field labeled "source_schema" containing "university website" is NOT a named schema.

Respond with JSON only:
{{
    "scores": {{
        "S1": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "S2": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "S3": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "S4": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "S5": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "S6": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "A1": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "A2": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "A3": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "A4": {{"score": "Y/P/N", "evidence": "brief quote or observation"}},
        "A5": {{"score": "Y/P/N", "evidence": "brief quote or observation"}}
    }}
}}"""


def auto_score_log(client, log_path: str, checklist: dict, model="gpt-4o-mini") -> dict:
    """Score a single agent log automatically."""
    log = load_log(log_path)
    log_text = format_log_for_scoring(log)
    prompt = build_scoring_prompt(log_text, checklist)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a strict cognitive science evaluator. Score based on evidence only. Respond with valid JSON."},
            {"role": "user", "content": prompt},
        ],
        max_tokens=1500,
        temperature=0.1,
    )

    raw = response.choices[0].message.content.strip()
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start < 0 or end <= start:
        return {"error": "Failed to parse", "raw": raw}

    parsed = json.loads(raw[start:end])
    scores_dict = parsed.get("scores", parsed)

    # Build result
    score_map = {"Y": 2, "P": 1, "N": 0}
    scores_list = []
    for item_id, item_data in scores_dict.items():
        if isinstance(item_data, dict):
            s = item_data.get("score", "N")
            ev = item_data.get("evidence", "")
        else:
            s = str(item_data)
            ev = ""
        scores_list.append({
            "item_id": item_id,
            "score": s,
            "score_numeric": score_map.get(s, 0),
            "evidence": ev,
        })

    # Determine level
    sm = {s["item_id"]: s["score"] for s in scores_list}
    s1, s2, s4, s5 = sm.get("S1", "N"), sm.get("S2", "N"), sm.get("S4", "N"), sm.get("S5", "N")

    if s4 == "Y" and s5 in ("Y", "P"):
        level = "L3"
    elif s1 in ("Y", "P") and s2 in ("Y", "P"):
        level = "L2"
    else:
        level = "L1"

    # Surface vs structural
    a1 = sm.get("A1", "N")
    structural_yes = sum(1 for i in range(2, 6) if sm.get(f"A{i}", "N") in ("Y",))
    structural_partial = sum(1 for i in range(2, 6) if sm.get(f"A{i}", "N") in ("Y", "P"))

    if a1 in ("Y", "P") and structural_yes <= 1:
        alignment = "surface"
    elif structural_yes >= 3:
        alignment = "structural"
    else:
        alignment = "mixed"

    # Agent label
    agent_label = log.get("agent_type", "unknown")
    if "persona" in log:
        agent_label += f"_{log['persona']}"
    if "variant" in log:
        agent_label += f"_{log['variant']}"

    return {
        "agent": agent_label,
        "task_id": log.get("task_id", "unknown"),
        "log_file": str(log_path),
        "timestamp": datetime.now().isoformat(),
        "scores": scores_list,
        "total_score": sum(s["score_numeric"] for s in scores_list),
        "max_possible": len(scores_list) * 2,
        "level": level,
        "alignment_type": alignment,
    }


def run_auto_scoring():
    base = Path(__file__).resolve().parent.parent
    checklist_path = base / "scoring" / "diagnostic_checklist.yaml"
    logs_dir = base / "logs"
    output_dir = base / "scoring" / "scores"
    output_dir.mkdir(parents=True, exist_ok=True)

    checklist = load_checklist(str(checklist_path))
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    all_results = []
    log_files = sorted(logs_dir.rglob("*.json"))

    print(f"Found {len(log_files)} log files to score.\n")

    for log_file in log_files:
        print(f"Scoring {log_file.name}...", end=" ")
        try:
            result = auto_score_log(client, str(log_file), checklist)
            all_results.append(result)
            print(f"Level={result['level']} | Alignment={result['alignment_type']} | Score={result['total_score']}/{result['max_possible']}")

            # Save individual
            individual = output_dir / f"score_{log_file.stem}.json"
            with open(individual, "w") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"ERROR: {e}")

    # Save combined
    combined = output_dir / "all_scores.json"
    with open(combined, "w") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)

    # Print summary table
    print(f"\n{'='*80}")
    print(f"{'Agent':<45} {'Level':>5} {'Align':>10} {'Score':>8}")
    print(f"{'-'*80}")
    for r in all_results:
        print(f"{r['agent']:<45} {r['level']:>5} {r['alignment_type']:>10} {r['total_score']:>3}/{r['max_possible']}")
    print(f"{'='*80}")
    print(f"\nAll scores saved to {output_dir}")


if __name__ == "__main__":
    run_auto_scoring()
