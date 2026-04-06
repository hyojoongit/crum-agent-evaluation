"""
CRUM Evaluation Visualization
Generates heatmap, leveling matrix, and surface-vs-structural charts.
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib
import numpy as np

matplotlib.rcParams["font.size"] = 10


CHECKLIST_ITEMS = [
    "S1", "S2", "S3", "S4", "S5", "S6",
    "A1", "A2", "A3", "A4", "A5",
]

ITEM_LABELS = {
    "S1": "Expected flow",
    "S2": "Violation detection",
    "S3": "Schema naming",
    "S4": "Self-user distinction",
    "S5": "User violation prediction",
    "S6": "Prior experience ref",
    "A1": "UX vocabulary (surface)",
    "A2": "Source specified",
    "A3": "Expected behavior",
    "A4": "Actual behavior",
    "A5": "Causal chain",
}

SCORE_MAP = {"Y": 2, "P": 1, "N": 0}


def load_scores(scores_file: str) -> list:
    with open(scores_file) as f:
        return json.load(f)


def build_matrix(all_scores: list) -> tuple:
    """Build a matrix of agents x checklist items."""
    agents = []
    matrix = []

    for result in all_scores:
        agent_label = result["agent"]
        if agent_label not in agents:
            agents.append(agent_label)

        score_dict = {s["item_id"]: s["score_numeric"] for s in result["scores"]}
        row = [score_dict.get(item, 0) for item in CHECKLIST_ITEMS]
        matrix.append(row)

    return agents, np.array(matrix)


def plot_heatmap(agents: list, matrix: np.ndarray, output_path: str):
    """Generate heatmap: agents (rows) x checklist items (columns)."""
    fig, ax = plt.subplots(figsize=(14, max(4, len(agents) * 0.6 + 2)))

    cmap = plt.cm.RdYlGn
    im = ax.imshow(matrix, cmap=cmap, aspect="auto", vmin=0, vmax=2)

    ax.set_xticks(range(len(CHECKLIST_ITEMS)))
    ax.set_xticklabels([ITEM_LABELS.get(item, item) for item in CHECKLIST_ITEMS],
                       rotation=45, ha="right", fontsize=9)
    ax.set_yticks(range(len(agents)))
    ax.set_yticklabels(agents, fontsize=9)

    # Add score text
    for i in range(len(agents)):
        for j in range(len(CHECKLIST_ITEMS)):
            val = matrix[i, j]
            label = {2: "Y", 1: "P", 0: "N"}.get(int(val), "?")
            color = "white" if val == 0 else "black"
            ax.text(j, i, label, ha="center", va="center", color=color, fontsize=9, fontweight="bold")

    # Divider between schema and alignment items
    ax.axvline(x=5.5, color="black", linewidth=2)
    ax.text(2.5, -0.8, "Schema Items (S)", ha="center", fontsize=10, fontweight="bold")
    ax.text(8.5, -0.8, "Alignment Items (A)", ha="center", fontsize=10, fontweight="bold")

    plt.colorbar(im, ax=ax, ticks=[0, 1, 2], label="Score")
    ax.set_title("CRUM Diagnostic Checklist Scores", fontsize=13, fontweight="bold", pad=25)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved heatmap: {output_path}")


def plot_level_summary(all_scores: list, output_path: str):
    """Generate a level assignment bar chart."""
    level_data = {}
    for result in all_scores:
        agent = result["agent"]
        level = result["level"]
        total = result["total_score"]
        level_data[agent] = {"level": level, "total": total, "alignment": result["alignment_type"]}

    agents = list(level_data.keys())
    totals = [level_data[a]["total"] for a in agents]
    levels = [level_data[a]["level"] for a in agents]
    colors = {"L1": "#e74c3c", "L2": "#f39c12", "L3": "#27ae60"}

    fig, ax = plt.subplots(figsize=(max(8, len(agents) * 1.2), 5))
    bars = ax.bar(range(len(agents)), totals, color=[colors.get(l, "gray") for l in levels])

    ax.set_xticks(range(len(agents)))
    ax.set_xticklabels(agents, rotation=45, ha="right", fontsize=9)
    ax.set_ylabel("Total Score")
    ax.set_title("Agent Level Assignments", fontsize=13, fontweight="bold")

    for i, (bar, level, alignment) in enumerate(zip(bars, levels, [level_data[a]["alignment"] for a in agents])):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                f"{level}\n({alignment})", ha="center", va="bottom", fontsize=8, fontweight="bold")

    # Legend
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor=c, label=l) for l, c in colors.items()]
    ax.legend(handles=legend_elements, loc="upper left")

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved level summary: {output_path}")


def plot_surface_vs_structural(all_scores: list, output_path: str):
    """Scatter plot: A1 (surface) vs avg(A2-A5) (structural) for Agent C variants."""
    agent_c_scores = [s for s in all_scores if "agent_c" in s.get("agent", "")]

    if not agent_c_scores:
        print("No Agent C scores found, skipping surface-vs-structural plot.")
        return

    fig, ax = plt.subplots(figsize=(7, 6))

    variant_markers = {"shallow": "o", "standard": "s", "deep": "^"}
    variant_colors = {"shallow": "#3498db", "standard": "#e67e22", "deep": "#2ecc71"}

    for result in agent_c_scores:
        score_dict = {s["item_id"]: s["score_numeric"] for s in result["scores"]}
        a1 = score_dict.get("A1", 0)
        structural_avg = np.mean([score_dict.get(f"A{i}", 0) for i in range(2, 6)])

        variant = result.get("agent", "").split("_")[-2] if "_" in result.get("agent", "") else "unknown"
        for v_key in variant_markers:
            if v_key in result.get("agent", ""):
                variant = v_key
                break

        ax.scatter(a1, structural_avg,
                   marker=variant_markers.get(variant, "x"),
                   color=variant_colors.get(variant, "gray"),
                   s=120, label=f"{variant} ({result.get('task_id', '?')})",
                   edgecolors="black", linewidth=0.5)

    ax.set_xlabel("A1: UX Vocabulary (Surface Indicator)", fontsize=11)
    ax.set_ylabel("Avg(A2-A5): Structural Alignment", fontsize=11)
    ax.set_xlim(-0.2, 2.2)
    ax.set_ylim(-0.2, 2.2)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(["N (0)", "P (1)", "Y (2)"])
    ax.set_yticks([0, 1, 2])
    ax.set_yticklabels(["N (0)", "P (1)", "Y (2)"])

    # Quadrant labels
    ax.text(1.8, 0.2, "Surface\nOnly", ha="center", fontsize=9, color="red", fontstyle="italic")
    ax.text(1.8, 1.8, "Genuine\nStructural", ha="center", fontsize=9, color="green", fontstyle="italic")
    ax.text(0.2, 0.2, "No UX\nAnalysis", ha="center", fontsize=9, color="gray", fontstyle="italic")

    ax.axhline(y=1, color="gray", linestyle="--", alpha=0.3)
    ax.axvline(x=1, color="gray", linestyle="--", alpha=0.3)

    ax.set_title("Surface Similarity vs Structural Alignment\n(Agent C Variants)", fontsize=12, fontweight="bold")
    ax.legend(fontsize=7, loc="upper left", ncol=2)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved surface-vs-structural: {output_path}")


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    scores_file = base / "scoring" / "scores" / "all_scores.json"
    figures_dir = base / "visualization" / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    if not scores_file.exists():
        print(f"Scores file not found: {scores_file}")
        print("Run score_agents.py first.")
        exit(1)

    all_scores = load_scores(str(scores_file))

    agents, matrix = build_matrix(all_scores)
    plot_heatmap(agents, matrix, str(figures_dir / "heatmap.png"))
    plot_level_summary(all_scores, str(figures_dir / "level_summary.png"))
    plot_surface_vs_structural(all_scores, str(figures_dir / "surface_vs_structural.png"))

    print(f"\nAll figures saved to {figures_dir}")
