"""Compare runner resources with the official PLE task requirements.

The probe stage runs this for the full dev set on the runner that the
evaluation jobs will use. The eval jobs run it for the selected task. The
limits come from google-research/ple, commit 40357c9, eval/README.md:

- "Time and cost": a task container uses 2 to 4 CPUs and 4 to 12 GB of
  memory, plus 2 CPUs and 4.25 GB for its serve and egress containers. The
  largest dev task slot is 6 CPUs and 16.25 GB (12 GB + 4.25 GB).
- "Before you run": about 10 GB of free disk for base images, plus room for
  the world images. 12 rubric tasks use world images of about 17 GB.
  One eval job runs one task, so a task with a world image needs at least
  about 10 GB + 17 GB = 27 GiB of free disk.
- The task's own `task.toml` [environment] `cpus` and `memory_mb` values set
  the real task demand. When those values are not known, this check uses the
  official upper bounds (4 CPUs and 12 GB) for that task. It does not guess a
  smaller value.

Exact values, once read from the gated dataset, go in
`config/task_resources.json`. A task without an entry is checked against the
upper bounds. A task with grading `rubric` is treated as a world task unless
its entry says `"world": false`.

Usage:
    python3 scripts/check_runner_resources.py \
        --cpus 4 --ram-mb 16000 --disk-mb 14000 --docker-ok 1
    python3 scripts/check_runner_resources.py --task roof-deck-design \
        --cpus 4 --ram-mb 16000 --disk-mb 14000 --docker-ok 1

Exit status 0 means all checks pass; 1 means at least one check fails.
"""

from __future__ import annotations

import argparse
import dataclasses
import importlib.util
import json
import sys
from pathlib import Path

# Official bounds for one task container.
TASK_MAX_CPUS = 4
TASK_MAX_RAM_MB = 12 * 1024
# serve container + egress proxy per trial (SERVE_CPUS, SERVE_BYTES in run.py).
SERVE_CPUS = 2
SERVE_EGRESS_MB = 4 * 1024 + 256  # 4 GB + 256 MiB = 4.25 GiB

# 12 GB task memory + (4 GB serve + 256 MiB egress) = 16.25 GiB in MiB.
MIN_CPUS = TASK_MAX_CPUS + SERVE_CPUS  # 6
MIN_RAM_MB = TASK_MAX_RAM_MB + SERVE_EGRESS_MB  # 16640

# About 10 GB of base images + one about 17 GB world image, in MiB.
BASE_IMAGES_MB = 10 * 1024
WORLD_IMAGE_MB = 17 * 1024
MIN_DISK_MB = BASE_IMAGES_MB + WORLD_IMAGE_MB  # 27648

SOURCE = "google-research/ple 40357c9 eval/README.md"
CATALOG = Path(__file__).resolve().parents[1] / "config" / "task_resources.json"


def _known_tasks() -> list[tuple[str, str, str]]:
    """Return (task, domain, grading) from scripts/eval_shards.py."""
    path = Path(__file__).resolve().with_name("eval_shards.py")
    spec = importlib.util.spec_from_file_location("eval_shards", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.TASKS)


def load_catalog(path: Path | None = None) -> dict[str, dict]:
    path = path or CATALOG
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data.get("tasks", {})
    if not isinstance(tasks, dict):
        raise SystemExit(f"ERROR: {path} has no tasks object")
    return tasks


def task_requirement(
    task: str,
    grading: str,
    catalog: dict[str, dict] | None = None,
    task_cpus: int | None = None,
    task_ram_mb: int | None = None,
    world: bool | None = None,
) -> dict:
    """Return the resources one task needs, from exact values or upper bounds."""
    entry = (catalog or {}).get(task, {})
    cpus = task_cpus if task_cpus is not None else entry.get("cpus", TASK_MAX_CPUS)
    ram_mb = task_ram_mb if task_ram_mb is not None else entry.get("memory_mb", TASK_MAX_RAM_MB)
    if world is None:
        world = entry["world"] if "world" in entry else grading == "rubric"
    source = "exact" if ("cpus" in entry or task_cpus is not None) else "upper bound"
    return {
        "task": task,
        "grading": grading,
        "task_cpus": cpus,
        "task_ram_mb": ram_mb,
        "world": world,
        "cpus": cpus + SERVE_CPUS,
        "ram_mb": ram_mb + SERVE_EGRESS_MB,
        "disk_mb": BASE_IMAGES_MB + (WORLD_IMAGE_MB if world else 0),
        "source": source,
    }


def requirements_for(
    task_ids: list[str] | None,
    catalog: dict[str, dict] | None = None,
    task_cpus: int | None = None,
    task_ram_mb: int | None = None,
    world: bool | None = None,
) -> list[dict]:
    """Return one requirement per selected task, or the full-dev-set slot."""
    known = _known_tasks()
    if not task_ids:
        return [
            {
                "task": "(full dev set, largest slot)",
                "grading": "",
                "task_cpus": TASK_MAX_CPUS,
                "task_ram_mb": TASK_MAX_RAM_MB,
                "world": True,
                "cpus": MIN_CPUS,
                "ram_mb": MIN_RAM_MB,
                "disk_mb": MIN_DISK_MB,
                "source": "upper bound",
            }
        ]
    by_id = {task: grading for task, _, grading in known}
    unknown = [task for task in task_ids if task not in by_id]
    if unknown:
        raise SystemExit(
            f"ERROR: tasks are not in the official dev set: {', '.join(unknown)}"
        )
    return [
        task_requirement(task, by_id[task], catalog, task_cpus, task_ram_mb, world)
        for task in task_ids
    ]


@dataclasses.dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def checks(cpus: int, ram_mb: int, disk_mb: int, docker_ok: bool) -> list[Check]:
    """Return one check per resource, in report order."""
    return [
        Check("CPU", cpus >= MIN_CPUS, f"have {cpus}, need >= {MIN_CPUS}"),
        Check(
            "RAM",
            ram_mb >= MIN_RAM_MB,
            f"have {ram_mb} MB, need >= {MIN_RAM_MB} MB (16.25 GB)",
        ),
        Check(
            "Disk",
            disk_mb >= MIN_DISK_MB,
            f"have {disk_mb} MB free, need >= {MIN_DISK_MB} MB (27 GB)",
        ),
        Check(
            "Docker",
            bool(docker_ok),
            "daemon answers" if docker_ok else "daemon not available",
        ),
    ]


def checks_for_task(
    cpus: int, ram_mb: int, disk_mb: int, docker_ok: bool, need: dict
) -> list[Check]:
    """Return checks against one task requirement."""
    return [
        Check(
            "CPU",
            cpus >= need["cpus"],
            f"have {cpus}, need >= {need['cpus']} (task {need['task_cpus']} + serve 2)",
        ),
        Check(
            "RAM",
            ram_mb >= need["ram_mb"],
            f"have {ram_mb} MB, need >= {need['ram_mb']} MB "
            f"(task {need['task_ram_mb']} + serve and egress {SERVE_EGRESS_MB})",
        ),
        Check(
            "Disk",
            disk_mb >= need["disk_mb"],
            f"have {disk_mb} MB free, need >= {need['disk_mb']} MB "
            f"(10 GB base images{', 17 GB world image' if need['world'] else ''})",
        ),
        Check(
            "Docker",
            bool(docker_ok),
            "daemon answers" if docker_ok else "daemon not available",
        ),
    ]


def report(
    cpus: int,
    ram_mb: int,
    disk_mb: int,
    docker_ok: bool,
    tasks: list[str] | None = None,
    catalog: dict[str, dict] | None = None,
    task_cpus: int | None = None,
    task_ram_mb: int | None = None,
    world: bool | None = None,
) -> tuple[bool, str]:
    """Return (all_ok, text) for the measured values and selected tasks."""
    needs = requirements_for(tasks, catalog, task_cpus, task_ram_mb, world)
    lines = [f"Runner requirements source: {SOURCE}", ""]
    lines.append(f"CPUs: {cpus}")
    lines.append(f"RAM: {ram_mb} MB")
    lines.append(f"Free disk: {disk_mb} MB")
    lines.append(f"Docker daemon: {'available' if docker_ok else 'not available'}")
    lines.append("")

    all_checks: list[Check] = []
    for need in needs:
        lines.append(
            f"Task: {need['task']} (grading: {need['grading'] or 'n/a'}, "
            f"value source: {need['source']})"
        )
        results = checks_for_task(cpus, ram_mb, disk_mb, docker_ok, need)
        for check in results:
            lines.append(
                f"{need['task']} {check.name} check: "
                f"{'PASS' if check.ok else 'FAIL'} ({check.detail})"
            )
        all_checks.extend(results)
        lines.append("")

    ok = all(check.ok for check in all_checks)
    lines.append(f"Runner feasibility: {'PASSED' if ok else 'INSUFFICIENT'}")
    if not ok:
        lines.append(
            "The runner does not meet the requirements for the selected task(s). "
            "Use a configured runner that meets them. The standard ubuntu-latest "
            "runner has 4 CPUs, 16 GB RAM and 14 GB SSD and is free on public "
            "repositories; GitHub larger runners need an organization on Team or "
            "Enterprise Cloud and are paid. Do not run the task on a runner that "
            "fails this check: it cannot be evaluated correctly."
        )
    return ok, "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cpus", type=int, required=True)
    parser.add_argument("--ram-mb", type=int, required=True)
    parser.add_argument("--disk-mb", type=int, required=True)
    parser.add_argument("--docker-ok", type=int, choices=(0, 1), required=True)
    parser.add_argument(
        "--task", action="append", default=[], help="task id to check (repeatable)"
    )
    parser.add_argument("--catalog", default=str(CATALOG))
    parser.add_argument("--task-cpus", type=int, default=None)
    parser.add_argument("--task-ram-mb", type=int, default=None)
    parser.add_argument("--world", type=int, choices=(0, 1), default=None)
    args = parser.parse_args(argv)
    world = None if args.world is None else bool(args.world)
    ok, text = report(
        args.cpus,
        args.ram_mb,
        args.disk_mb,
        bool(args.docker_ok),
        args.task or None,
        load_catalog(Path(args.catalog)),
        args.task_cpus,
        args.task_ram_mb,
        world,
    )
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
