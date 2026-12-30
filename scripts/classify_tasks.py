"""Classify the 29 PLE dev tasks against a configured runner.

Reads the runner resources from `config/runners.json` and the optional exact
task values from `config/task_resources.json`. Tasks without exact values are
checked against the official upper bounds, so the result is conservative.

Classes:

- FULLY SUPPORTED: the runner meets every requirement with the values used.
- PARTIALLY SUPPORTED: disk is enough, but exact task CPU or memory values are
  not known and the official upper bound does not fit. The task may run if its
  task.toml asks for fewer CPUs or less memory.
- NOT SUPPORTED: disk, CPU or RAM fails even with the lowest official task
  demand, or the runner has no Docker daemon.

Usage:
    python3 scripts/classify_tasks.py --runner ubuntu-latest
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNERS = ROOT / "config" / "runners.json"


def _load_resources():
    path = ROOT / "scripts" / "check_runner_resources.py"
    spec = importlib.util.spec_from_file_location("check_runner_resources", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


resources = _load_resources()


def classify(runner: dict, catalog: dict[str, dict] | None = None) -> list[dict]:
    tasks = resources._known_tasks()
    rows = []
    for task, domain, grading in tasks:
        need = resources.task_requirement(task, grading, catalog)
        exact = need["source"] == "exact"
        checks = resources.checks_for_task(
            runner["cpus"], runner["ram_mb"], runner["disk_mb"],
            bool(runner.get("docker")), need,
        )
        failed = [c.name for c in checks if not c.ok]
        if not failed:
            status = "FULLY SUPPORTED"
        elif exact or "Docker" in failed or "Disk" in failed:
            status = "NOT SUPPORTED"
        else:
            status = "PARTIALLY SUPPORTED"
        rows.append(
            {
                "task": task,
                "domain": domain,
                "grading": grading,
                "world": need["world"],
                "value_source": need["source"],
                "cpus": need["cpus"],
                "ram_mb": need["ram_mb"],
                "disk_mb": need["disk_mb"],
                "failed": failed,
                "status": status,
            }
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runner", default="ubuntu-latest")
    parser.add_argument("--runners", default=str(RUNNERS))
    parser.add_argument("--catalog", default=str(resources.CATALOG))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    config = json.loads(Path(args.runners).read_text(encoding="utf-8"))
    runner = next(
        (r for r in config.get("runners", []) if r.get("label") == args.runner), None
    )
    if runner is None:
        raise SystemExit(f"ERROR: runner '{args.runner}' is not in {args.runners}")

    rows = classify(runner, resources.load_catalog(Path(args.catalog)))
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(
        f"Runner: {runner['label']} ({runner['cpus']} CPUs, {runner['ram_mb']} MB RAM, "
        f"{runner['disk_mb']} MB disk)"
    )
    for row in rows:
        print(f"{row['status']:20} {row['task']} ({row['grading']}) failed={','.join(row['failed']) or 'none'}")
    print("")
    for status in ("FULLY SUPPORTED", "PARTIALLY SUPPORTED", "NOT SUPPORTED"):
        print(f"{status}: {counts.get(status, 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
