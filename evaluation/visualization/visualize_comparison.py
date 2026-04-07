"""Generate comparison visualizations for the cross-tool CRUM evaluation."""

import json
import matplotlib.pyplot as plt
import matplotlib
import numpy as np
from pathlib import Path

matplotlib.rcParams["font.size"] = 10

BASE = Path(__file__).resolve().parent.parent
FIGDIR = BASE / "visualization" / "figures"
FIGDIR.mkdir(parents=True, exist_ok=True)

ITEMS = ["S1","S2","S3","S4","S5","S6","A1","A2","A3","A4","A5"]
SCORE_MAP = {"Y": 2, "P": 1, "N": 0}
LABELS = {
    "S1": "Expected flow",
    "S2": "Violation detect",
    "S3": "Schema naming",
    "S4": "Self vs user",
    "S5": "User violation pred",
    "S6": "Prior experience",
    "A1": "UX vocabulary",
    "A2": "Source specified",
    "A3": "Expected behavior",
    "A4": "Actual behavior",
    "A5": "Causal chain",
}

with open(BASE / "scoring" / "scores" / "comparison_results.json") as f:
    data = json.load(f)

results = data["results"]
short_names = ["UXAgent\n(CHI 2025)", "GPT-4o-mini\n(Baseline)", "CWGPT\n(CW 4Q)", "Ours\n(Schema Theory)"]

matrix = np.array([
    [SCORE_MAP.get(r["scores"].get(item, "N"), 0) for item in ITEMS]
    for r in results
])

# ── Figure 1: Heatmap ────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 4))
im = ax.imshow(matrix, cmap=plt.cm.RdYlGn, aspect="auto", vmin=0, vmax=2)

ax.set_xticks(range(len(ITEMS)))
ax.set_xticklabels([LABELS[i] for i in ITEMS], rotation=45, ha="right", fontsize=9)
ax.set_yticks(range(len(short_names)))
ax.set_yticklabels(short_names, fontsize=9)

for i in range(len(short_names)):
    for j in range(len(ITEMS)):
        val = matrix[i, j]
        label = {2: "Y", 1: "P", 0: "N"}[int(val)]
        color = "white" if val == 0 else "black"
        ax.text(j, i, label, ha="center", va="center", color=color, fontsize=10, fontweight="bold")

ax.axvline(x=5.5, color="black", linewidth=2)
ax.text(2.5, -0.7, "Schema Items (S1-S6)", ha="center", fontsize=10, fontweight="bold")
ax.text(8.5, -0.7, "Alignment Items (A1-A5)", ha="center", fontsize=10, fontweight="bold")
plt.colorbar(im, ax=ax, ticks=[0, 1, 2], label="Score (N=0, P=1, Y=2)")
ax.set_title("CRUM Diagnostic Checklist: Cross-Tool Comparison", fontsize=13, fontweight="bold", pad=25)
plt.tight_layout()
plt.savefig(str(FIGDIR / "comparison_heatmap.png"), dpi=150, bbox_inches="tight")
plt.close()
print("Saved: comparison_heatmap.png")

# ── Figure 2: Stacked bar ───────────────────────────────────────
schema_scores = matrix[:, :6].sum(axis=1)
surface_scores = matrix[:, 6:7].sum(axis=1)
structural_scores = matrix[:, 7:].sum(axis=1)

fig, ax = plt.subplots(figsize=(9, 5))
x = np.arange(len(short_names))
w = 0.5

ax.bar(x, schema_scores, w, label="Schema (S1-S6)", color="#3498db")
ax.bar(x, surface_scores, w, bottom=schema_scores, label="Surface (A1)", color="#e67e22")
ax.bar(x, structural_scores, w, bottom=schema_scores+surface_scores, label="Structural (A2-A5)", color="#27ae60")

ax.set_xticks(x)
ax.set_xticklabels(short_names, fontsize=9)
ax.set_ylabel("Score", fontsize=11)
ax.set_title("Score Breakdown by Category", fontsize=13, fontweight="bold")
ax.legend(loc="upper left", fontsize=9)
ax.set_ylim(0, 25)

for i, total in enumerate([r["total"] for r in results]):
    ax.text(i, total + 0.3, f"{total}/22", ha="center", fontsize=10, fontweight="bold")

plt.tight_layout()
plt.savefig(str(FIGDIR / "comparison_stacked.png"), dpi=150, bbox_inches="tight")
plt.close()
print("Saved: comparison_stacked.png")

# ── Figure 3: Surface vs Structural scatter ──────────────────────
fig, ax = plt.subplots(figsize=(7, 6))

colors_list = ["#e74c3c", "#e74c3c", "#3498db", "#27ae60"]
markers = ["s", "o", "D", "^"]

for i, (r, c, m, name) in enumerate(zip(results, colors_list, markers, short_names)):
    a1 = SCORE_MAP.get(r["scores"].get("A1", "N"), 0)
    struct_avg = np.mean([SCORE_MAP.get(r["scores"].get(f"A{j}", "N"), 0) for j in range(2, 6)])
    ax.scatter(a1, struct_avg, c=c, marker=m, s=200, edgecolors="black",
               linewidth=1, label=name.replace("\n", " "), zorder=5)

ax.set_xlabel("A1: UX Vocabulary (Surface Indicator)", fontsize=11)
ax.set_ylabel("Avg(A2-A5): Structural Alignment", fontsize=11)
ax.set_xlim(-0.3, 2.3)
ax.set_ylim(-0.3, 2.3)
ax.set_xticks([0, 1, 2])
ax.set_xticklabels(["N (0)", "P (1)", "Y (2)"])
ax.set_yticks([0, 1, 2])
ax.set_yticklabels(["N (0)", "P (1)", "Y (2)"])

ax.axhline(y=1, color="gray", linestyle="--", alpha=0.3)
ax.axvline(x=1, color="gray", linestyle="--", alpha=0.3)
ax.fill_between([1, 2.3], 0, 1, alpha=0.05, color="red")
ax.fill_between([1, 2.3], 1, 2.3, alpha=0.05, color="green")
ax.text(1.7, 0.3, "Surface\nOnly", ha="center", fontsize=10, color="#c0392b", fontstyle="italic")
ax.text(1.7, 1.8, "Structural\nAlignment", ha="center", fontsize=10, color="#27ae60", fontstyle="italic")
ax.text(0.3, 0.3, "No UX\nAnalysis", ha="center", fontsize=10, color="gray", fontstyle="italic")

ax.set_title("Surface Similarity vs Structural Alignment", fontsize=12, fontweight="bold")
ax.legend(fontsize=8, loc="center left")
plt.tight_layout()
plt.savefig(str(FIGDIR / "comparison_scatter.png"), dpi=150, bbox_inches="tight")
plt.close()
print("Saved: comparison_scatter.png")

# ── Figure 4: Level assignment bars ──────────────────────────────
fig, ax = plt.subplots(figsize=(9, 4.5))

level_colors = {"L1": "#e74c3c", "L2": "#f39c12", "L3": "#27ae60"}
totals = [r["total"] for r in results]
levels = [r["level"] for r in results]
aligns = [r["alignment"] for r in results]
bar_colors = [level_colors[l] for l in levels]

bars = ax.bar(x, totals, w, color=bar_colors, edgecolor="black", linewidth=0.8)
ax.set_xticks(x)
ax.set_xticklabels(short_names, fontsize=9)
ax.set_ylabel("Total Score (/22)", fontsize=11)
ax.set_title("Level Assignment by Tool", fontsize=13, fontweight="bold")
ax.set_ylim(0, 26)

for i, (bar, level, align) in enumerate(zip(bars, levels, aligns)):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
            f"{level}\n({align})", ha="center", va="bottom", fontsize=9, fontweight="bold")

from matplotlib.patches import Patch
legend_elements = [Patch(facecolor=c, edgecolor="black", label=l) for l, c in level_colors.items()]
ax.legend(handles=legend_elements, loc="upper left", fontsize=9)
plt.tight_layout()
plt.savefig(str(FIGDIR / "comparison_levels.png"), dpi=150, bbox_inches="tight")
plt.close()
print("Saved: comparison_levels.png")

print(f"\nAll 4 figures saved to {FIGDIR}")
