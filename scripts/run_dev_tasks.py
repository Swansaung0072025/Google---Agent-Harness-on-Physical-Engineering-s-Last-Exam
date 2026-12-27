#!/usr/bin/env python3
"""Run the 29 public development tasks against the harness.

Task 1 from the backlog. Requires Docker, HF_TOKEN, and model-proxy
credentials. Saves raw outputs, artifacts, logs, token usage, and failure
statistics to a results directory.

Usage (when prerequisites are available):
    uv run python scripts/run_dev_tasks.py --entry <submission-dir> --output results/dev_run_01
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def check_prerequisites() -> list[str]:
    """Check that required tools and credentials are available."""
    blockers = []
    try:
        subprocess.run(["docker", "info"], capture_output=True, check=True, timeout=10)
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        blockers.append("Docker is not available")
    if not os.environ.get("HF_TOKEN"):
        blockers.append("HF_TOKEN is not set")
    if not os.environ.get("MODEL_PROXY_URL"):
        blockers.append("MODEL_PROXY_URL is not set")
    if not os.environ.get("MODEL_PROXY_KEY"):
        blockers.append("MODEL_PROXY_KEY is not set")
    return blockers


def main():
    parser = argparse.ArgumentParser(description="Run PLE dev tasks")
    parser.add_argument("--entry", required=True, help="Submission directory")
    parser.add_argument("--output", default="results/dev_run", help="Output directory")
    parser.add_argument("--tasks", default=None, help="Comma-separated task IDs (default: all)")
    args = parser.parse_args()

    blockers = check_prerequisites()
    if blockers:
        print("BLOCKED: Cannot run dev tasks. Missing prerequisites:")
        for b in blockers:
            print(f"  - {b}")
        print("\nSet these via environment variables or project secrets.")
        sys.exit(1)

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    metadata = {
        "timestamp": datetime.utcnow().isoformat(),
        "entry": args.entry,
        "git_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "model": os.environ.get("MODEL_NAME", "unknown"),
    }
    (output_dir / "run_metadata.json").write_text(json.dumps(metadata, indent=2))

    print(f"Run metadata saved to {output_dir / 'run_metadata.json'}")
    print("NOTE: Actual task execution requires the official eval/run.py from google-research/ple.")
    print("This script is scaffolding. Integrate with the official evaluation harness.")


if __name__ == "__main__":
    main()
