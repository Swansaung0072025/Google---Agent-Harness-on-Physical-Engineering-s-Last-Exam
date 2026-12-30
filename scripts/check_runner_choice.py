"""Check that a requested GitHub runner label is configured and available.

The workflow input `runner` is free text. A label that no runner carries makes
a job wait for a runner that never comes, with no error. This check runs in
the `runner-check` job before the probe and evaluation jobs start. It compares
the label with the GitHub entries in `config/runners.json`, which lists only
runners that the owner confirmed and configured. When no entry matches, the
job fails with a clear message that lists the configured GitHub labels.

Entries for other platforms (for example CircleCI) are ignored here: a
CircleCI resource class is not a GitHub `runs-on` label.

Usage:
    python3 scripts/check_runner_choice.py --runner ubuntu-latest
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "runners.json"


def load_runners(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    runners = data.get("runners")
    if not isinstance(runners, list):
        raise SystemExit(f"ERROR: {path} has no runners list")
    return runners


def github_runners(runners: list[dict]) -> list[dict]:
    """Return only entries that are GitHub `runs-on` labels."""
    return [r for r in runners if r.get("platform", "github") == "github"]


def find(label: str, runners: list[dict]) -> dict | None:
    for runner in runners:
        if runner.get("label") == label:
            return runner
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runner", required=True, help="runner label from the input")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    args = parser.parse_args(argv)

    runners = github_runners(load_runners(Path(args.config)))
    labels = ", ".join(str(r.get("label")) for r in runners) or "(none)"
    runner = find(args.runner, runners)

    if runner is None:
        print(f"ERROR: runner '{args.runner}' is not configured for this repository.")
        print(f"Configured runner labels: {labels}.")
        print("Use one of these labels, or add a confirmed runner to config/runners.json.")
        return 1
    if runner.get("available") is not True:
        print(f"ERROR: runner '{args.runner}' is configured but marked not available.")
        print(f"Configured available runner labels: {labels}.")
        print("Confirm the runner exists, then set available to true in config/runners.json.")
        return 1

    print(
        f"Runner choice: PASSED ({runner['label']}: {runner.get('kind', 'unknown')}, "
        f"{runner.get('cpus')} CPUs, {runner.get('ram_mb')} MB RAM, "
        f"{runner.get('disk_mb')} MB disk)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
