"""
CRUM Diagnostic Scoring Script
Loads agent logs, structures manual scoring, and outputs results.
"""

import json
import yaml
from pathlib import Path
from datetime import datetime


def load_checklist(checklist_path: str) -> dict:
    with open(checklist_path) as f:
        return yaml.safe_load(f)


def load_agent_log(log_path: str) -> dict:
    with open(log_path) as f:
        return json.load(f)


def score_prompt(item_id: str, question: str, evidence_guidance: str, log_summary: str) -> dict:
    """Interactive prompt for manual scoring."""
    print(f"\n{'='*60}")
    print(f"  [{item_id}] {question}")
    print(f"  Guidance: {evidence_guidance[:200]}...")
    print(f"{'='*60}")
    print(f"\n  Log excerpt:\n  {log_summary[:500]}")
    print()

    while True:
        score_input = input("  Score (Y/P/N): ").strip().upper()
        if score_input in ("Y", "P", "N"):
            break
        print("  Invalid. Enter Y, P, or N.")

    evidence = input("  Evidence (brief note): ").strip()

    score_map = {"Y": 2, "P": 1, "N": 0}
    return {
        "item_id": item_id,
        "score": score_input,
        "score_numeric": score_map[score_input],
        "evidence": evidence,
    }


def summarize_log(log: dict) -> str:
    """Create a brief text summary of an agent log for the scorer."""
    agent_type = log.get("agent_type", "unknown")
    steps = log.get("steps", log.get("history", []))

    lines = [f"Agent: {agent_type}"]
    if "persona" in log:
        lines.append(f"Persona: {log['persona']}")
    if "variant" in log:
        lines.append(f"Variant: {log['variant']}")

    for step in steps[:5]:  # Show first 5 steps
        step_num = step.get("step", "?")
        if "screen_task" in step:
            lines.append(f"  Step {step_num}: {step.get('screen_task', '')} -> {step.get('action', '')} ({step.get('target', '')})")
        elif "reasoning" in step:
            lines.append(f"  Step {step_num}: {step.get('reasoning', '')[:150]}")
        elif "what_i_see" in step:
            lines.append(f"  Step {step_num}: Sees: {step.get('what_i_see', '')[:100]}")
            lines.append(f"           Expects: {step.get('what_i_expect', '')[:100]}")
        elif "source_schema" in step:
            lines.append(f"  Step {step_num}: Schema: {step.get('source_schema', '')[:100]}")
            lines.append(f"           Mismatch: {step.get('mismatch_detail', '')[:100]}")

    return "\n".join(lines)


def score_agent(log_path: str, checklist: dict, task_id: str) -> dict:
    """Score a single agent log against the full checklist."""
    log = load_agent_log(log_path)
    summary = summarize_log(log)

    agent_label = log.get("agent_type", "unknown")
    if "persona" in log:
        agent_label += f"_{log['persona']}"
    if "variant" in log:
        agent_label += f"_{log['variant']}"

    print(f"\n{'#'*60}")
    print(f"  SCORING: {agent_label} on {task_id}")
    print(f"{'#'*60}")

    scores = []

    # Score schema items
    for item in checklist["schema_items"]:
        result = score_prompt(item["id"], item["question"], item["evidence_guidance"], summary)
        scores.append(result)

    # Score alignment items
    for item in checklist["alignment_items"]:
        result = score_prompt(item["id"], item["question"], item["evidence_guidance"], summary)
        scores.append(result)

    # Determine level
    score_map = {s["item_id"]: s["score"] for s in scores}
    s1 = score_map.get("S1", "N")
    s2 = score_map.get("S2", "N")
    s4 = score_map.get("S4", "N")
    s5 = score_map.get("S5", "N")

    if s4 in ("Y",) and s5 in ("Y",):
        level = "L3"
    elif s1 in ("Y", "P") and s2 in ("Y", "P"):
        level = "L2"
    else:
        level = "L1"

    # Surface vs structural
    a1 = score_map.get("A1", "N")
    structural_scores = [score_map.get(f"A{i}", "N") for i in range(2, 6)]
    structural_yes = sum(1 for s in structural_scores if s == "Y")

    if a1 in ("Y", "P") and structural_yes <= 1:
        alignment_type = "surface"
    elif structural_yes >= 3:
        alignment_type = "structural"
    else:
        alignment_type = "mixed"

    result = {
        "agent": agent_label,
        "task_id": task_id,
        "log_file": str(log_path),
        "timestamp": datetime.now().isoformat(),
        "scores": scores,
        "total_score": sum(s["score_numeric"] for s in scores),
        "max_possible": len(scores) * 2,
        "level": level,
        "alignment_type": alignment_type,
    }

    print(f"\n  => Level: {level} | Alignment: {alignment_type} | Total: {result['total_score']}/{result['max_possible']}")
    return result


def batch_score(logs_dir: str, checklist_path: str, output_dir: str):
    """Score all agent logs in a directory."""
    checklist = load_checklist(checklist_path)
    logs_path = Path(logs_dir)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    all_results = []

    for log_file in sorted(logs_path.rglob("*.json")):
        # Extract task_id from filename (e.g., agent_b_elderly_novice_T1.json)
        parts = log_file.stem.split("_")
        task_id = parts[-1] if parts else "unknown"

        result = score_agent(str(log_file), checklist, task_id)
        all_results.append(result)

        # Save individual result
        individual_file = out_path / f"score_{log_file.stem}.json"
        with open(individual_file, "w") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

    # Save combined results
    combined_file = out_path / "all_scores.json"
    with open(combined_file, "w") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*60}")
    print(f"  All scores saved to {out_path}")
    print(f"  Total agents scored: {len(all_results)}")
    print(f"{'='*60}")

    return all_results


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    checklist_path = base / "scoring" / "diagnostic_checklist.yaml"
    logs_dir = base / "logs"
    output_dir = base / "scoring" / "scores"

    batch_score(str(logs_dir), str(checklist_path), str(output_dir))
