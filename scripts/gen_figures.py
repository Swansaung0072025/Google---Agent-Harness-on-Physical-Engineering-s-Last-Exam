"""Generate the 3 required Kaggle Writeup figures from real dev-set results.

Run after `eval/run.py` produces results.json:
  uv run python scripts/gen_figures.py --results runs/<run>/results.json --out writeup/figures/

Figures:
  1. architecture.svg  — harness architecture diagram
  2. score_vs_cost.png — dev-set score vs. compute budget
  3. failure_breakdown.png — dev-set failures by category
  4. cover.png — Media Gallery cover image
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

OUT = Path(__file__).resolve().parent.parent / "writeup" / "figures"


# ---------------------------------------------------------------------- #
# Figure 1 — Architecture diagram (SVG, hand-drawn for crispness)
# ---------------------------------------------------------------------- #
def gen_architecture() -> None:
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")

    def box(x, y, w, h, text, fill="#e8f4fd", edge="#1f4e79", fontsize=9):
        p = FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.02,rounding_size=0.1",
            facecolor=fill, edgecolor=edge, linewidth=1.5,
        )
        ax.add_patch(p)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fontsize, wrap=True)

    def arrow(x1, y1, x2, y2, text=""):
        a = FancyArrowPatch(
            (x1, y1), (x2, y2),
            arrowstyle="-|>", mutation_scale=14,
            color="#444444", linewidth=1.2,
        )
        ax.add_patch(a)
        if text:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.15, text,
                    ha="center", va="center", fontsize=7.5,
                    backgroundcolor="white")

    # Evaluator / task container
    box(0.3, 0.5, 3.4, 1.4, "TASK CONTAINER\n(project files, drawings,\nspreadsheets, MCP tools,\nno network)", fill="#fdecea", edge="#c0392b")
    # Egress proxy
    box(4.2, 3.6, 2.6, 1.0, "EGRESS PROXY\n(model API only,\nno web search)", fill="#fff6e5", edge="#b9770e")
    # Model
    box(7.2, 3.6, 2.5, 1.0, "EVALUATOR-INJECTED MODEL\n(google-cloud/<id>,\nkey from env vars)", fill="#e8f8f5", edge="#1e8449")

    # Harness server
    box(0.3, 2.6, 3.4, 2.4, "SERVE.PY — WebSocket Server\n(bind 0.0.0.0:$PORT, <120s startup)", fill="#e8f4fd", edge="#1f4e79", fontsize=9)
    # Orchestrator
    box(4.2, 2.6, 2.6, 1.0, "ORCHESTRATOR — 8-phase loop\nunderstand → inventory → evidence → plan → execute → deliverables → verify → finalize", fill="#e8f4fd", edge="#1f4e79", fontsize=8)
    # Model client
    box(4.2, 1.4, 2.6, 1.0, "MODEL CLIENT — retries,\ncontext handling, telemetry", fill="#e8f4fd", edge="#1f4e79", fontsize=8)
    # Verification engine
    box(7.2, 2.2, 2.5, 1.2, "VERIFICATION ENGINE\nnumerical · constraints · geometry · deliverables · adversarial", fill="#e2f0d9", edge="#548c37", fontsize=8)
    # Telemetry
    box(7.2, 1.0, 2.5, 1.0, "TELEMETRY — calls/tokens/tools/failures\n(safe metadata only)", fill="#eaf2f8", edge="#2874a6", fontsize=8)

    # Arrows
    arrow(3.7, 1.2, 4.2, 3.1, "task + workdir")
    arrow(3.7, 2.4, 4.2, 3.1, "requests")
    arrow(6.8, 3.1, 7.2, 4.1, "model calls")
    arrow(4.2, 3.6, 7.2, 4.1, "via proxy")
    arrow(3.7, 2.4, 0.3, 1.2, "exec/read/write/http")
    arrow(3.7, 2.4, 7.2, 2.8, "verify results")
    arrow(3.7, 1.4, 7.2, 2.0, "metrics")
    arrow(0.3, 1.2, 2.0, 0.5, "deliverables → graded")

    plt.tight_layout()
    plt.savefig(OUT / "architecture.svg", format="svg", bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------- #
# Figure 2 — Score-vs-cost plot (placeholder until real data)
# ---------------------------------------------------------------------- #
def gen_score_vs_cost(results: dict | None) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.5))

    if results:
        # Real data: tasks with score and cost
        tasks = []
        scores = []
        costs = []
        for tid, r in results.get("tasks", {}).items():
            score = r.get("normalized_score", 0.0)
            cost = r.get("cost", {}).get("total", 0.0) if isinstance(r.get("cost"), dict) else 0.0
            tasks.append(tid)
            scores.append(score)
            costs.append(cost)
        ax.scatter(costs, scores, c="#1f4e79", s=60, alpha=0.7, edgecolors="white")
        ax.set_xlabel("Estimated cost per task")
        ax.set_ylabel("Dev-set normalized score (0–1)")
        ax.set_title("Score vs. Cost — 29 Dev Tasks")
    else:
        # Placeholder: annotated empty plot
        ax.text(0.5, 0.5, "Score-vs-cost plot\nInsert real data after\neval/run.py dev run",
                ha="center", va="center", transform=ax.transAxes, fontsize=12,
                color="#7f7f7f")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xticks([])
        ax.set_yticks([])

    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(OUT / "score_vs_cost.png", dpi=150, bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------- #
# Figure 3 — Failure breakdown (placeholder until real data)
# ---------------------------------------------------------------------- #
def gen_failure_breakdown(failures: dict[str, int] | None) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.5))

    if failures:
        cats = list(failures.keys())
        vals = list(failures.values())
        colors = plt.cm.Reds(np.linspace(0.4, 0.8, len(cats)))
        ax.bar(cats, vals, color=colors)
        ax.set_ylabel("Number of failures")
        ax.set_title("Dev-Set Failure Breakdown — 29 Tasks")
        ax.tick_params(axis="x", rotation=45)
        for i, v in enumerate(vals):
            ax.text(i, v + 0.1, str(v), ha="center", va="bottom", fontsize=9)
    else:
        ax.text(0.5, 0.5, "Failure breakdown\nInsert real data after\neval/run.py dev run",
                ha="center", va="center", transform=ax.transAxes, fontsize=12,
                color="#7f7f7f")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xticks([])
        ax.set_yticks([])

    ax.grid(True, alpha=0.3, axis="y")
    plt.tight_layout()
    plt.savefig(OUT / "failure_breakdown.png", dpi=150, bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------- #
# Cover image
# ---------------------------------------------------------------------- #
def gen_cover() -> None:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.set_xlim(0, 8)
    ax.set_ylim(0, 4.5)
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 8, 4.5, facecolor="#1f4e79", edgecolor="none"))
    ax.text(4, 3.2, "PLE Engineering-Agent Harness", ha="center", va="center",
            fontsize=20, color="white", fontweight="bold")
    ax.text(4, 2.6, "Google Physical-Engineering's Last Exam", ha="center", va="center",
            fontsize=14, color="#cfe8f3")
    ax.text(4, 2.0, "Stage 1 Kaggle Writeup", ha="center", va="center",
            fontsize=14, color="#cfe8f3")
    ax.text(4, 1.2, "Autonomous engineering agent with\ndeterministic verification & evidence tracking",
            ha="center", va="center", fontsize=11, color="#e8f4fd")
    plt.tight_layout()
    plt.savefig(OUT / "cover.png", dpi=150, bbox_inches="tight", facecolor="#1f4e79")
    plt.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", help="Path to results.json from eval/run.py")
    ap.add_argument("--out", default=str(OUT), help="Output directory for figures")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    results = None
    if args.results and Path(args.results).exists():
        results = json.loads(Path(args.results).read_text())

    gen_architecture()
    gen_score_vs_cost(results)
    gen_failure_breakdown(None)
    gen_cover()

    print(f"Figures written to {out}")


if __name__ == "__main__":
    main()
