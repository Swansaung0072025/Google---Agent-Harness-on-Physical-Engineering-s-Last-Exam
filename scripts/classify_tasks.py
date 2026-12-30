"""Classify the 29 PLE dev tasks against a configured runner.

Reads the runner resources from `config/runners.json` and the optional exact
task values from `config/task_resources.json`. Tasks without exact values are
checked against the official upper bounds, so the result is conservative.

The result has two separate parts:

- Infrastructure eligibility: can the runner hold the task container, its
  serve and egress containers, and the needed disk?
  - FULLY SUPPORTED: every resource check passes with the values used.
  - PARTIALLY SUPPORTED: disk is enough, but exact task CPU or memory values
    are not known and the official upper bound does not fit.
  - NOT SUPPORTED: disk, CPU or RAM fails even with the lowest official task
    demand, or the runner has no Docker daemon.
- Runtime eligibility: can the runner hold the official task time limit?
  The official dev set gives every task `time_limit_min: 360`. A runner whose
  maximum job time is below 360 minutes can only run a time-limited
  experiment, not an official full-budget task.

The final `status` is NOT SUPPORTED when runtime eligibility fails.

Usage:
    python3 scripts/classify_tasks.py --runner ubuntu-latest
    python3 scripts/classify_tasks.py --runner circleci-linuxvm-large --json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNERS = ROOT / "config" / "runners.json"

# Every task in the official dev set has this time limit (eval_shards.py).
OFFICIAL_TASK_MINUTES = 360

# Lowest official task demand (eval/README.md): 2 task CPUs and 4 GB task
# memory. The serve and egress containers add 2 CPUs and 4.25 GB.
MIN_TASK_CPUS = 2
MIN_TASK_RAM_MB = 4 * 1024


def _load_resources():
    path = ROOT / "scripts" / "check_runner_resources.py"
    spec = importlib.util.spec_from_file_location("check_runner_resources", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


resources = _load_resources()


def runtime_eligible(runner: dict, task_minutes: int = OFFICIAL_TASK_MINUTES) -> tuple[bool, str]:
    """Return (eligible, detail) for the official task time limit."""
    limit = runner.get("max_job_minutes")
    if limit is None:
        return False, "runner has no verified maximum job time"
    if limit >= task_minutes:
        return True, f"job limit {limit} min >= task limit {task_minutes} min"
    return (
        False,
        f"job limit {limit} min < task limit {task_minutes} min "
        "(time-limited experiments only)",
    )


def classify(
    runner: dict,
    catalog: dict[str, dict] | None = None,
    task_minutes: int = OFFICIAL_TASK_MINUTES,
) -> list[dict]:
    tasks = resources._known_tasks()
    runtime_ok, runtime_detail = runtime_eligible(runner, task_minutes)
    lowest_demand_fits = (
        runner["cpus"] >= MIN_TASK_CPUS + resources.SERVE_CPUS
        and runner["ram_mb"] >= MIN_TASK_RAM_MB + resources.SERVE_EGRESS_MB
    )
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
            infra_status = "FULLY SUPPORTED"
        elif exact or not lowest_demand_fits or "Docker" in failed or "Disk" in failed:
            infra_status = "NOT SUPPORTED"
        else:
            infra_status = "PARTIALLY SUPPORTED"
        status = infra_status if runtime_ok else "NOT SUPPORTED"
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
                "infra_status": infra_status,
                "runtime_status": "SUPPORTED" if runtime_ok else "NOT SUPPORTED",
                "runtime_detail": runtime_detail,
                "official_budget_comparable": runtime_ok,
                "status": status,
            }
        )
    return rows


def _counts(rows: list[dict], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row[key]] = counts.get(row[key], 0) + 1
    return counts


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
    infra = _counts(rows, "infra_status")
    runtime = _counts(rows, "runtime_status")
    combined = _counts(rows, "status")
    print(
        f"Runner: {runner['label']} ({runner['cpus']} CPUs, {runner['ram_mb']} MB RAM, "
        f"{runner['disk_mb']} MB disk, max job {runner.get('max_job_minutes')} min)"
    )
    print(f"Runtime: {rows[0]['runtime_detail']}")
    for row in rows:
        print(
            f"{row['status']:20} {row['task']} ({row['grading']}) "
            f"infra={row['infra_status']} runtime={row['runtime_status']} "
            f"failed={','.join(row['failed']) or 'none'}"
        )
    print("")
    for status in ("FULLY SUPPORTED", "PARTIALLY SUPPORTED", "NOT SUPPORTED"):
        print(
            f"{status}: {combined.get(status, 0)} "
            f"(infrastructure {infra.get(status, 0)})"
        )
    for status in ("SUPPORTED", "NOT SUPPORTED"):
        print(f"Runtime {status}: {runtime.get(status, 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
