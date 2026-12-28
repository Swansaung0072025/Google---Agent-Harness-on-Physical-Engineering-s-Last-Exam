"""Check that a submission's artifacts/ covers every task in the PLE dev set.

The official docs define the layout as `artifacts/<task-id>/`, with one folder
per dev task named by its id in `eval/dev_set.yaml`. A commit that covers only
some tasks understates the entry, and the kit does not stop it.

Usage:
  python scripts/check_artifact_coverage.py <entry-dir> --dev-set <dev_set.yaml>

Example, from a PLE checkout (the env that holds PyYAML):
  uv run python ../my-harness/scripts/check_artifact_coverage.py ../my-harness \
    --dev-set eval/dev_set.yaml

Exit status 0 when every dev task is covered, 1 when a task is missing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def dev_task_ids(dev_set: Path) -> list[str]:
    """Return the task ids listed in the official dev set file."""
    try:
        import yaml
    except ModuleNotFoundError:
        raise SystemExit(
            "ERROR: PyYAML is needed to read the dev set. "
            "Run with: uv run --with pyyaml python ..."
        )
    try:
        data = yaml.safe_load(dev_set.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SystemExit(f"ERROR: cannot read {dev_set}: {exc}")
    tasks = (data or {}).get("tasks") or []
    return [str(t["id"]) for t in tasks if isinstance(t, dict) and t.get("id")]


def artifact_task_folders(entry: Path) -> set[str]:
    """Return the folder names directly under `<entry>/artifacts`."""
    artifacts = entry / "artifacts"
    if not artifacts.is_dir():
        return set()
    return {p.name for p in artifacts.iterdir() if p.is_dir()}


def check(entry: Path, dev_set: Path) -> int:
    """Print the coverage result and return a process exit status."""
    wanted = dev_task_ids(dev_set)
    if not wanted:
        print(f"ERROR: {dev_set} lists no dev tasks")
        return 1

    present = artifact_task_folders(entry)
    coverage = [t for t in wanted if t in present]
    missing = [t for t in wanted if t not in present]
    extra = sorted(present - set(wanted))

    print(f"dev tasks: {len(wanted)}; covered by artifacts/: {len(coverage)}")
    if extra:
        print(f"warning: folders not in the dev set: {', '.join(extra[:5])}")
    if missing:
        print(f"ERROR: artifacts/ is missing {len(missing)} of {len(wanted)} dev tasks:")
        for task in missing[:10]:
            print(f"  - {task}")
        if len(missing) > 10:
            print(f"  ... and {len(missing) - 10} more")
        print("Run stage eval-shard over every dev task, then commit artifacts/.")
        return 1

    print("artifacts/ covers every dev task: PASSED")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("entry", type=Path, help="submission directory holding artifacts/")
    parser.add_argument(
        "--dev-set",
        type=Path,
        default=Path("eval/dev_set.yaml"),
        help="path to the official eval/dev_set.yaml (default: eval/dev_set.yaml)",
    )
    args = parser.parse_args(argv)
    return check(args.entry, args.dev_set)


if __name__ == "__main__":
    sys.exit(main())
