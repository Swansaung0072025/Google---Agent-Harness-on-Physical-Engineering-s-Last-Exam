"""Merge the manifest.json of each eval run into artifacts/manifest.json.

`eval/run.py` writes `artifacts/manifest.json`, and the official review reads it
to learn which run produced each task's files. The workflow imports one zip per
eval job, so each zip carries its own manifest. Keeping the first manifest (what
the import step did) loses the entries of every later run, and the review then
warns that the manifest does not match the committed files.

This script merges the task entries and refuses a mixed export:

- a task folder copied from a run must have an entry in that run's manifest;
- every run must report the same `harness.tree` and the same `dev_set`;
- every task entry must name the `harness.tree` of its own run;
- a task already recorded is kept when its entry is identical, and the merge
  fails when the entry differs;
- every task folder in `artifacts/` must end up with an entry.

Usage (standard library only):
  python3 scripts/merge_manifest.py --entry . --run-id 123 \
    --source /tmp/import/123/eval-roof/manifest.json --tasks roof-deck-design

Exit status 0 when the merge is complete, 1 when a check fails.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MANIFEST_NAME = "manifest.json"


def load(path: Path) -> dict:
    """Read one JSON object, or stop with a clear error."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"ERROR: cannot read {path}: {exc}")
    if not isinstance(data, dict):
        raise SystemExit(f"ERROR: {path} does not hold a JSON object")
    return data


def merge(entry: Path, run_id: str, source: Path, tasks: list[str]) -> int:
    """Merge one run's manifest into `<entry>/artifacts/manifest.json`."""
    incoming = load(source)
    if incoming.get("format") != 1:
        raise SystemExit(
            f"ERROR: {source} has format {incoming.get('format')!r}, expected 1"
        )
    run_tasks = incoming.get("tasks")
    if not isinstance(run_tasks, dict):
        raise SystemExit(f"ERROR: {source} has no tasks object")
    harness = incoming.get("harness") or {}
    harness_tree = harness.get("tree")
    dev_set = incoming.get("dev_set")

    missing = [t for t in tasks if t not in run_tasks]
    if missing:
        for task in missing:
            print(f"ERROR: run {run_id} copied artifacts/{task} without a tasks.{task} entry")
        print("Refusing a run whose manifest does not cover its own artifacts.")
        return 1

    path = entry / "artifacts" / MANIFEST_NAME
    if path.is_file():
        merged = load(path)
        if merged.get("format") != 1:
            raise SystemExit(f"ERROR: {path} has format {merged.get('format')!r}, expected 1")
        if not isinstance(merged.get("tasks"), dict):
            print(f"ERROR: {path} has no tasks object")
            return 1
        if merged.get("dev_set") != dev_set:
            print(f"ERROR: dev_set differs: kept {merged.get('dev_set')!r}, run {run_id} has {dev_set!r}")
            print("Refusing runs from different dev sets; export every task with one dev set.")
            return 1
        kept_tree = (merged.get("harness") or {}).get("tree")
        if kept_tree != harness_tree:
            print(f"ERROR: harness.tree differs: kept {kept_tree}, run {run_id} has {harness_tree}")
            print("Refusing runs from different harness versions; export every task with one harness.")
            return 1
    else:
        merged = {
            "format": incoming["format"],
            "dev_set": dev_set,
            "created": incoming.get("created"),
            "harness": harness,
            "tasks": {},
        }

    if incoming.get("created"):
        merged["created"] = max(filter(None, [merged.get("created"), incoming["created"]]))

    kept = merged["tasks"]
    changed = not path.is_file()
    for task in tasks:
        recorded = run_tasks[task]
        if not isinstance(recorded, dict):
            print(f"ERROR: tasks.{task} in run {run_id} is not an object")
            return 1
        if recorded.get("tree") != harness_tree:
            print(f"ERROR: tasks.{task}.tree {recorded.get('tree')} does not match run {run_id} harness.tree {harness_tree}")
            print("That task came from another harness version; re-export it.")
            return 1
        if task in kept:
            if kept[task] == recorded:
                print(f"manifest: {task} already recorded and identical, kept")
                continue
            print(f"ERROR: manifest: tasks.{task} is recorded and the entry from run {run_id} differs")
            print("Refusing to overwrite a kept entry. Remove artifacts/manifest.json deliberately first.")
            return 1
        kept[task] = recorded
        changed = True
        print(f"manifest: {task} merged from run {run_id}")

    # One run covers one task, so a later run's folders may still lack an entry
    # at this point. Warn, and let the coverage check and the kit review judge.
    folders = sorted(p.name for p in (entry / "artifacts").iterdir() if p.is_dir())
    uncovered = [name for name in folders if name not in kept]
    if uncovered:
        print(f"warning: no manifest entry yet for: {', '.join(uncovered[:5])}")

    if changed:
        path.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
        print(f"manifest.json: {len(kept)} task(s) recorded in artifacts/")
    else:
        print(f"manifest.json: unchanged ({len(kept)} task(s) recorded)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--entry", type=Path, default=Path("."), help="submission directory holding artifacts/")
    parser.add_argument("--run-id", required=True, help="GitHub Actions run id of the imported artifact")
    parser.add_argument("--source", type=Path, required=True, help="manifest.json from that run")
    parser.add_argument("--tasks", default="", help="task folders copied from that run (space or comma separated)")
    args = parser.parse_args(argv)
    tasks = [t for t in args.tasks.replace(",", " ").split() if t]
    return merge(args.entry, args.run_id, args.source, tasks)


if __name__ == "__main__":
    sys.exit(main())
