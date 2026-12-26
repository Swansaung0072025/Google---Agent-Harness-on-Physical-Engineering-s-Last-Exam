"""Generate the Kaggle Writeup figures from real dev-set results.

matplotlib is a dev-only tool: it is in requirements-dev.txt, not in the
submission build (requirements.txt). Install it first with:
  uv pip install -r requirements-dev.txt

Run after `eval/run.py` produces results.json:
  uv run python scripts/gen_figures.py --results runs/<run>/results.json \
      --input-price <USD per 1M input tokens> --output-price <USD per 1M output tokens>

Figures:
  1. architecture.svg  — harness architecture diagram
  2. score_vs_cost.png — dev-set score vs. estimated cost per task
  3. failure_breakdown.png — dev-set failures by `kind` from results.json
  4. cover.png — Media Gallery cover image

`results.json` has no cost field, so cost is computed from `tokens.input` and
`tokens.output` and the prices you pass. `tokens.cache` is not priced here.
Without prices, Figure 2 is left as a placeholder instead of showing zeros.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.ticker import MaxNLocator
import numpy as np

OUT = Path(__file__).resolve().parent.parent / "writeup" / "figures"


# ---------------------------------------------------------------------- #
# Figure 1 — Architecture diagram (SVG, hand-drawn for crispness)
# ---------------------------------------------------------------------- #
def gen_architecture(out: Path = OUT) -> None:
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
    plt.savefig(out / "architecture.svg", format="svg", bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------- #
# Figure 2 — Score-vs-cost plot (placeholder until real data)
# ---------------------------------------------------------------------- #
def task_cost(task: dict, input_price: float | None, output_price: float | None) -> float | None:
    """Estimated cost in USD from a task's token counts, or None if unknown."""
    if input_price is None or output_price is None:
        return None
    tokens = task.get("tokens") or {}
    if not tokens:
        return None
    n_in = tokens.get("input") or 0
    n_out = tokens.get("output") or 0
    return (n_in / 1e6) * input_price + (n_out / 1e6) * output_price


def task_rows(results: dict | None) -> list[dict]:
    """Per-task records from results.json (`tasks` is a list, not a dict)."""
    if not results:
        return []
    return [t for t in results.get("tasks") or [] if isinstance(t, dict)]


def failure_counts(results: dict | None) -> dict[str, int]:
    """Count tasks per non-ok `kind` (ok tasks are not failures)."""
    kinds = Counter(
        kind for t in task_rows(results) if (kind := t.get("kind") or "ok") != "ok"
    )
    return dict(sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0])))


def gen_score_vs_cost(
    results: dict | None,
    input_price: float | None = None,
    output_price: float | None = None,
    out: Path = OUT,
) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.5))

    points = [
        (c, r)
        for r in task_rows(results)
        if r.get("measured")
        and (c := task_cost(r, input_price, output_price)) is not None
    ]

    if points:
        costs = [c for c, _ in points]
        scores = [r.get("score", 0.0) for _, r in points]
        ax.scatter(costs, scores, c="#1f4e79", s=60, alpha=0.7, edgecolors="white")
        ax.set_xlabel("Estimated cost per task (USD)")
        ax.set_ylabel("Dev-set score (0–1)")
        ax.set_title(f"Score vs. Cost — {len(points)} Measured Dev Tasks")
        ax.set_ylim(-0.05, 1.05)
    else:
        # Placeholder: annotated empty plot
        msg = (
            "No token prices given.\nPass --input-price and --output-price\n"
            "(USD per 1M tokens) to plot cost."
            if results
            else "Score-vs-cost plot\nInsert real data after\neval/run.py dev run"
        )
        ax.text(0.5, 0.5, msg, ha="center", va="center",
                transform=ax.transAxes, fontsize=11, color="#7f7f7f")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xticks([])
        ax.set_yticks([])

    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "score_vs_cost.png", dpi=150, bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------- #
# Figure 3 — Failure breakdown (placeholder until real data)
# ---------------------------------------------------------------------- #
def gen_failure_breakdown(
    failures: dict[str, int] | None,
    out: Path = OUT,
    results: dict | None = None,
) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.5))

    if failures:
        cats = list(failures.keys())
        vals = list(failures.values())
        colors = plt.cm.Reds(np.linspace(0.4, 0.8, len(cats)))
        ax.bar(cats, vals, color=colors)
        ax.set_ylabel("Number of tasks")
        total = len(task_rows(results))
        ax.set_title(f"Dev-Set Failures by kind — {sum(vals)} of {total} Tasks")
        ax.set_ylim(0, max(vals) * 1.25)
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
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
    plt.savefig(out / "failure_breakdown.png", dpi=150, bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------- #
# Cover image
# ---------------------------------------------------------------------- #
def gen_cover(out: Path = OUT) -> None:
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
    plt.savefig(out / "cover.png", dpi=150, bbox_inches="tight", facecolor="#1f4e79")
    plt.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", help="Path to results.json from eval/run.py")
    ap.add_argument("--out", default=str(OUT), help="Output directory for figures")
    ap.add_argument(
        "--input-price",
        type=float,
        default=None,
        help="USD per 1M input tokens (needed for the cost figure)",
    )
    ap.add_argument(
        "--output-price",
        type=float,
        default=None,
        help="USD per 1M output tokens (needed for the cost figure)",
    )
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    results = None
    if args.results:
        path = Path(args.results)
        if path.exists():
            results = json.loads(path.read_text())
        else:
            print(f"WARNING: {path} not found: figures are placeholders.")

    gen_architecture(out)
    gen_score_vs_cost(results, args.input_price, args.output_price, out)
    gen_failure_breakdown(failure_counts(results), out, results)
    gen_cover(out)

    if results:
        rows = task_rows(results)
        measured = [t for t in rows if t.get("measured")]
        print(
            f"Read {len(rows)} tasks ({len(measured)} measured) from {args.results}"
        )
        if args.input_price is None or args.output_price is None:
            print("No token prices given: cost figure is a placeholder.")
    print(f"Figures written to {out}")


if __name__ == "__main__":
    main()
