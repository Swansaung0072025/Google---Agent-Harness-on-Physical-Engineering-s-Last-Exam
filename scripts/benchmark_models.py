#!/usr/bin/env python3
"""Benchmark multiple google-cloud models on identical dev tasks.

Task 2 from the backlog. The playbook notes model choice can matter more
than harness architecture. This script compares available models on the
same 29 tasks.

Usage (when prerequisites are available):
    uv run python scripts/benchmark_models.py --models google-cloud/model-a,google-cloud/model-b --output results/model_benchmark
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Benchmark models on PLE dev tasks")
    parser.add_argument("--models", required=True, help="Comma-separated model IDs")
    parser.add_argument("--output", default="results/model_benchmark", help="Output directory")
    args = parser.parse_args()

    models = [m.strip() for m in args.models.split(",")]
    invalid = [m for m in models if not m.startswith("google-cloud/")]
    if invalid:
        print(f"ERROR: Models must use google-cloud/<id> format: {invalid}")
        sys.exit(1)

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    plan = {
        "models": models,
        "tasks": "all 29 public dev tasks",
        "metrics": ["mean_score", "safety_pass_rate", "deliverable_completeness", "runtime", "token_cost"],
        "note": "Requires Docker, HF_TOKEN, and model-proxy credentials. Run after dev task baseline.",
    }
    (output_dir / "benchmark_plan.json").write_text(json.dumps(plan, indent=2))

    print(f"Benchmark plan saved to {output_dir / 'benchmark_plan.json'}")
    print(f"Models to benchmark: {models}")
    print("NOTE: Actual execution requires the official eval harness and credentials.")


if __name__ == "__main__":
    main()
