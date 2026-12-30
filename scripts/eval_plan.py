"""Turn the eval-shard task list into a GitHub Actions matrix.

`eval-shard` runs one job per task through a matrix, with `max-parallel` in
the workflow. The workflow passes `shard_tasks` (comma-separated task ids)
here; this script checks the list and prints `matrix=<json>` for
`$GITHUB_OUTPUT`.

Checks (each stops with exit status 1):

- the list is not empty;
- every id is a task in the official dev set (`scripts/eval_shards.py`);
- no id appears twice, so two jobs cannot write the same artifact name.

Usage:
    python3 scripts/eval_plan.py --tasks a-task,b-task
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def known_tasks() -> list[str]:
    """Task ids from scripts/eval_shards.py, in official order."""
    path = Path(__file__).resolve().with_name("eval_shards.py")
    spec = importlib.util.spec_from_file_location("eval_shards", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return [task for task, _, _ in module.TASKS]


def plan(raw: str, known: list[str]) -> dict:
    """Return the matrix for a comma-separated task list, or raise SystemExit."""
    tasks = [t.strip() for t in raw.split(",") if t.strip()]
    if not tasks:
        raise SystemExit("ERROR: shard_tasks is empty; list at least one task id")
    dupes = sorted({t for t in tasks if tasks.count(t) > 1})
    if dupes:
        raise SystemExit(f"ERROR: shard_tasks lists a task twice: {', '.join(dupes)}")
    unknown = [t for t in tasks if t not in set(known)]
    if unknown:
        raise SystemExit(
            f"ERROR: shard_tasks has ids that are not dev tasks: {', '.join(unknown)}"
        )
    return {"task": tasks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tasks", required=True, help="comma-separated task ids")
    args = parser.parse_args(argv)
    matrix = plan(args.tasks, known_tasks())
    print(f"matrix={json.dumps(matrix, separators=(',', ':'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
