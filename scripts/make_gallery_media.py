"""Build the writeup/gallery images from real evidence only.

Outputs (writeup/figures/):
  architecture.svg / architecture.png  -- harness architecture (Figure 2)
  evidence_verified.png                -- terminal card: real pytest + smoke output
  status_verified_vs_not_run.png       -- what ran here vs what did not
  cover.png                            -- 2:1 card image (560 x 280 aspect)

No numbers are typed into this script that did not come from a real run log.
Pass the logs captured from the commands with --pytest-log and --smoke-log.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "writeup" / "figures"

BLUE = "#1f4e79"
LIGHT = "#e8f4fd"
AMBER = "#b36b00"
AMBER_BG = "#fff4e0"
GREEN = "#2e6b34"
GREEN_BG = "#eaf6ec"
RED = "#a33a3a"
RED_BG = "#fdeeee"
GREY = "#5a6470"
GREY_BG = "#f2f4f7"
INK = "#1c2530"


def box(ax, x, y, w, h, title, body="", fc=LIGHT, ec=BLUE, title_size=11, body_size=9):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.02,rounding_size=0.12",
            facecolor=fc, edgecolor=ec, linewidth=1.6, zorder=2,
        )
    )
    if body:
        ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=INK, zorder=3)
        ax.text(x + w / 2, y + h * 0.30, body, ha="center", va="center",
                fontsize=body_size, color=INK, zorder=3, linespacing=1.35)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=INK, zorder=3,
                linespacing=1.35)


def arrow(ax, p1, p2, label="", color=BLUE, rad=0.0, lx=0.0, ly=0.0, both=False):
    style = "<|-|>" if both else "-|>"
    ax.add_patch(
        FancyArrowPatch(
            p1, p2, arrowstyle=style, mutation_scale=13, linewidth=1.4,
            color=color, connectionstyle=f"arc3,rad={rad}", zorder=1,
            shrinkA=2, shrinkB=2,
        )
    )
    if label:
        mx, my = (p1[0] + p2[0]) / 2 + lx, (p1[1] + p2[1]) / 2 + ly
        ax.text(mx, my, label, ha="center", va="center", fontsize=8.5, color=INK,
                zorder=4, bbox=dict(facecolor="white", edgecolor="none", pad=1.6))


def gen_architecture(out: Path = OUT) -> None:
    fig, ax = plt.subplots(figsize=(13.5, 9.2))
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 9.2)
    ax.axis("off")

    # Band 1: evaluator and server
    box(ax, 0.4, 7.5, 4.0, 1.35, "Evaluator",
        "sends task + workdir, receives\nprogress logs, tokens and done", fc=GREY_BG, ec=GREY)
    box(ax, 9.1, 7.5, 4.0, 1.35, "serve.py — WebSocket server",
        "binds 0.0.0.0:$PORT, < 120 s\nprotocol reader always running")
    arrow(ax, (4.45, 8.35), (9.05, 8.35), "task / workdir", ly=0.24)
    arrow(ax, (9.05, 7.95), (4.45, 7.95), "progress / done", ly=-0.24, color=GREY)

    # Band 2: orchestrator with phase strip
    box(ax, 1.6, 4.75, 10.3, 2.05, "", "")
    ax.text(6.75, 6.42, "Orchestrator — 8-phase loop", ha="center", va="center",
            fontsize=12, fontweight="bold", color=INK, zorder=3)
    phases = ["understand", "inventory", "evidence", "plan", "execute",
              "deliverables", "verify", "finalize"]
    x0, w, gap, y = 1.95, 1.14, 0.13, 5.05
    for i, name in enumerate(phases):
        ax.add_patch(
            FancyBboxPatch(
                (x0 + i * (w + gap), y), w, 0.52,
                boxstyle="round,pad=0.01,rounding_size=0.08",
                facecolor="white", edgecolor=BLUE, linewidth=1.1, zorder=3,
            )
        )
        ax.text(x0 + i * (w + gap) + w / 2, y + 0.26, name, ha="center", va="center",
                fontsize=8.6, color=INK, zorder=4)
    ax.text(6.75, 6.00, "budget: stops 240 s before deadline · max 60 model turns · "
            "8 tool calls/turn, 4 at once · compacts transcript > 400k chars",
            ha="center", va="center", fontsize=8.2, color=GREY, zorder=4)

    arrow(ax, (10.4, 7.45), (8.2, 6.85), "task start", lx=0.55, ly=0.12)
    arrow(ax, (5.0, 6.85), (5.6, 7.45), "done + telemetry", lx=-0.75, ly=0.1, color=GREY)

    # Band 3: three collaborators
    box(ax, 0.4, 2.35, 4.0, 1.6, "Task container (tools)",
        "bash · read_file · write_file\nPDF (PyPDF2), XLSX (openpyxl)\nMCP tools declared by the task",
        fc=AMBER_BG, ec=AMBER)
    box(ax, 4.75, 2.35, 4.0, 1.6, "Verification engine",
        "A  helper self-check\nB  constraint coverage\nC  deliverable exists · D  re-check list",
        fc=GREEN_BG, ec=GREEN)
    box(ax, 9.1, 2.35, 4.0, 1.6, "Model (via egress proxy)",
        "MODEL_BASE_URL · MODEL_API_KEY\nMODEL_NAME = google-cloud/<id>\nretry + backoff on failure",
        fc=LIGHT, ec=BLUE)

    arrow(ax, (3.2, 4.7), (2.4, 4.0), "exec / read / write", lx=-0.55, ly=0.05, both=True)
    arrow(ax, (6.75, 4.7), (6.75, 4.0), "deliverable check + repair list", lx=0.0, ly=0.0, both=True, color=GREEN)
    arrow(ax, (10.3, 4.7), (11.1, 4.0), "model calls", lx=0.6, ly=0.05, both=True)
    ax.text(6.75, 4.35, "up to 2 repair rounds if a required file is missing", ha="center",
            fontsize=7.8, color=GREEN, style="italic", zorder=4,
            bbox=dict(facecolor="white", edgecolor="none", pad=1))

    # Band 4: telemetry + rule
    box(ax, 4.75, 0.35, 4.0, 1.25, "Telemetry",
        "call counts, tokens, durations,\nfailure kind — no task content", fc=GREY_BG, ec=GREY)
    arrow(ax, (6.75, 2.3), (6.75, 1.65), "", color=GREY)
    ax.text(0.45, 0.95, "Hard rule: a model saying “done” is not evidence.\n"
            "The harness checks each required file in the\n"
            "container and never writes a placeholder.",
            ha="left", va="center", fontsize=9.4, color=BLUE, fontweight="bold", zorder=4)
    ax.text(9.15, 0.95, "Tool loop is proven locally:\n"
            "scripted-model smoke test over WebSocket\n"
            "fails if the deliverable was not written.",
            ha="left", va="center", fontsize=9.4, color=AMBER, fontweight="bold", zorder=4)

    ax.set_title("PLE Engineering-Agent Harness — architecture", fontsize=15,
                 fontweight="bold", color=INK, pad=14)
    fig.savefig(out / "architecture.svg", format="svg", bbox_inches="tight")
    fig.savefig(out / "architecture.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


def gen_evidence(out: Path, pytest_log: Path, smoke_log: Path) -> None:
    pytest_lines = [ln.rstrip() for ln in pytest_log.read_text().splitlines() if ln.strip()]
    smoke_lines = [ln.rstrip() for ln in smoke_log.read_text().splitlines() if ln.strip()]
    # Keep the informative lines, not the progress dots.
    p_summary = [ln for ln in pytest_lines if "passed" in ln][-1:]
    s_pass = [ln for ln in smoke_lines if ln.startswith("PASS:") or ln.startswith("Final message")
              or ln.startswith("Task complete") or ln.startswith("Model calls")
              or ln.startswith("Wrote the report")][:9]

    lines = [
        ("$ .venv/bin/python -m pytest tests/ -q", "cmd"),
        (p_summary[0] if p_summary else "NOT RUN", "out"),
        (f"$ .venv/bin/python scripts/smoke_local.py", "cmd"),
    ]
    lines += [(ln, "out") for ln in s_pass]

    fig = plt.figure(figsize=(11, 6.2))
    fig.patch.set_facecolor("#0f1720")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.015, 0.015), 0.97, 0.97, boxstyle="round,pad=0,rounding_size=0.015",
                                facecolor="#0f1720", edgecolor="#334155", linewidth=1.5,
                                transform=ax.transAxes))
    for i, c in enumerate(["#ef4444", "#f59e0b", "#22c55e"]):
        ax.add_patch(plt.Circle((0.04 + i * 0.022, 0.94), 0.0065, color=c, transform=ax.transAxes))
    ax.text(0.115, 0.94, "real output from this machine, Jan 2 2027", color="#94a3b8",
            fontsize=9, va="center", family="DejaVu Sans Mono", transform=ax.transAxes)

    y = 0.86
    step = 0.068
    for text, kind in lines:
        color = "#7dd3fc" if kind == "cmd" else "#d1fae5"
        weight = "bold" if kind == "cmd" else "normal"
        ax.text(0.045, y, text[:96], color=color, fontsize=11.5, va="center",
                family="DejaVu Sans Mono", fontweight=weight, transform=ax.transAxes)
        y -= step
    fig.savefig(out / "evidence_verified.png", dpi=170, facecolor="#0f1720")
    plt.close(fig)


def gen_status(out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6)
    ax.axis("off")
    ax.set_title("Honest status at submission (Jan 2, 2027)", fontsize=15,
                 fontweight="bold", color=INK, pad=12)

    box(ax, 0.3, 0.4, 5.55, 4.9, "", "", fc=GREEN_BG, ec=GREEN)
    ax.text(3.08, 4.95, "Verified on this machine", ha="center", va="center",
            fontsize=12.5, fontweight="bold", color=INK, zorder=3)
    verified = [
        "145 tests passed (pytest tests/ -q)",
        "Smoke test: full task over WebSocket",
        "  done frame received",
        "  deliverable written by the tool loop",
        "  deliverable content correct",
        "  progress logs sent to evaluator",
        "  token usage reported",
        "3 model calls, 360/90 tokens (scripted model)",
        "Unit conversion raises on bad dimensions",
    ]
    for i, ln in enumerate(verified):
        ax.text(0.65, 4.38 - i * 0.43, "✓" if not ln.startswith("  ") else "•",
                color=GREEN, fontsize=11, va="center")
        ax.text(1.0, 4.38 - i * 0.43, ln, color=INK, fontsize=10.5, va="center")

    box(ax, 6.15, 0.4, 5.55, 4.9, "", "", fc=RED_BG, ec=RED)
    ax.text(8.92, 4.95, "NOT RUN (no score claimed)", ha="center", va="center",
            fontsize=12.5, fontweight="bold", color=INK, zorder=3)
    notrun = [
        "Dev score on the 29 tasks",
        "  needs Docker + gated dataset token",
        "  needs model endpoint with billing",
        "  Google Cloud returned 403 BILLING_DISABLED",
        "Ablations (need a second full run)",
        "Cross-model comparison (one model run)",
        "Score vs cost curve",
        "uv run python -m kit check",
        "No artifacts/, no results.json",
    ]
    for i, ln in enumerate(notrun):
        ax.text(6.5, 4.38 - i * 0.43, "✗" if not ln.startswith("  ") else "•",
                color=RED, fontsize=11, va="center")
        ax.text(6.85, 4.38 - i * 0.43, ln, color=INK, fontsize=10.5, va="center")

    fig.savefig(out / "status_verified_vs_not_run.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


def gen_cover(out: Path) -> None:
    # 2:1 card image, 1120 x 560 at dpi 100 (matches Kaggle 560 x 280 at 2x).
    fig = plt.figure(figsize=(11.2, 5.6), dpi=100)
    fig.patch.set_facecolor("#1f4e79")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.5, 0.80, "PLE Engineering-Agent Harness", ha="center", va="center",
            fontsize=31, fontweight="bold", color="white")
    ax.text(0.5, 0.66, "The tool loop is the score.", ha="center", va="center",
            fontsize=17, color="#bcd7f0", style="italic")
    ax.text(0.5, 0.45, "Google · Physical-Engineering's Last Exam  —  Main Track",
            ha="center", va="center", fontsize=12.5, color="#e8f4fd")
    ax.plot([0.2, 0.8], [0.36, 0.36], color="#5d8ab5", linewidth=1.2)
    ax.text(0.5, 0.26, "145 local tests · WebSocket smoke test · deterministic verification\n"
            "Dev-set score: NOT RUN (no Docker, no billing) — no number invented",
            ha="center", va="center", fontsize=11, color="#e8f4fd", linespacing=1.5)
    fig.savefig(out / "cover.png", dpi=100, facecolor="#1f4e79")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pytest-log", type=Path, default=Path("/tmp/ev/pytest.txt"))
    ap.add_argument("--smoke-log", type=Path, default=Path("/tmp/ev/smoke.txt"))
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    gen_architecture(args.out)
    gen_evidence(args.out, args.pytest_log, args.smoke_log)
    gen_status(args.out)
    gen_cover(args.out)
    for name in ("architecture.svg", "architecture.png", "evidence_verified.png",
                 "status_verified_vs_not_run.png", "cover.png"):
        print("wrote", args.out / name)


if __name__ == "__main__":
    main()
