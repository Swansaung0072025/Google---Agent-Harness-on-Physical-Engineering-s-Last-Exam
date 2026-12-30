"""Compare runner resources with the official PLE dev-set requirements.

The probe stage runs this on the runner that the evaluation jobs will use.
The limits come from google-research/ple, commit 40357c9, eval/README.md:

- "Time and cost": a task container uses 2 to 4 CPUs and 4 to 12 GB of
  memory, plus 2 CPUs and 4.25 GB for its serve and egress containers. The
  largest dev task slot is 6 CPUs and 16.25 GB (12 GB + 4.25 GB).
- "Before you run": about 10 GB of free disk for base images, plus room for
  the world images. 12 rubric tasks use world images of about 17 GB.
  One eval job runs one task, so one job needs at least about
  10 GB + 17 GB = 27 GiB of free disk. The limits are approximate; the
  measured value must clear them with margin.

A standard GitHub-hosted `ubuntu-latest` runner has 4 CPUs, 16 GB RAM and a
14 GB SSD (GitHub-hosted runners reference), so it fails all three checks. A
GitHub-hosted 8-vCPU larger runner has 8 CPUs, 32 GB RAM and a 300 GB SSD,
which clears all three.

Usage:
    python3 scripts/check_runner_resources.py \
        --cpus 4 --ram-mb 16000 --disk-mb 14000 --docker-ok 1

Exit status 0 means all checks pass; 1 means at least one check fails.
"""

from __future__ import annotations

import argparse
import dataclasses
import sys

# 12 GB task memory + (4 GB serve + 256 MiB egress) = 16.25 GiB in MiB.
TASK_MEMORY_MB = 12 * 1024
SERVE_EGRESS_MB = 4 * 1024 + 256
MIN_CPUS = 4 + 2
MIN_RAM_MB = TASK_MEMORY_MB + SERVE_EGRESS_MB  # 16640

# About 10 GB of base images + one about 17 GB world image, in MiB.
BASE_IMAGES_MB = 10 * 1024
WORLD_IMAGE_MB = 17 * 1024
MIN_DISK_MB = BASE_IMAGES_MB + WORLD_IMAGE_MB  # 27648

SOURCE = "google-research/ple 40357c9 eval/README.md"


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


def report(cpus: int, ram_mb: int, disk_mb: int, docker_ok: bool) -> tuple[bool, str]:
    """Return (all_ok, text) for the measured values."""
    results = checks(cpus, ram_mb, disk_mb, docker_ok)
    lines = [f"Runner requirements source: {SOURCE}", ""]
    lines.append(f"CPUs: {cpus}")
    lines.append(f"RAM: {ram_mb} MB")
    lines.append(f"Free disk: {disk_mb} MB")
    lines.append(f"Docker daemon: {'available' if docker_ok else 'not available'}")
    lines.append("")
    for check in results:
        lines.append(
            f"{check.name} check: {'PASS' if check.ok else 'FAIL'} ({check.detail})"
        )
    ok = all(check.ok for check in results)
    lines.append("")
    lines.append(f"Runner feasibility: {'PASSED' if ok else 'INSUFFICIENT'}")
    if not ok:
        lines.append(
            "A standard ubuntu-latest runner is too small. Use a larger "
            "GitHub-hosted runner (8 CPUs, 32 GB RAM, 300 GB SSD) or another "
            "authorized environment that meets the checks."
        )
    return ok, "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cpus", type=int, required=True)
    parser.add_argument("--ram-mb", type=int, required=True)
    parser.add_argument("--disk-mb", type=int, required=True)
    parser.add_argument("--docker-ok", type=int, choices=(0, 1), required=True)
    args = parser.parse_args(argv)
    ok, text = report(args.cpus, args.ram_mb, args.disk_mb, bool(args.docker_ok))
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
