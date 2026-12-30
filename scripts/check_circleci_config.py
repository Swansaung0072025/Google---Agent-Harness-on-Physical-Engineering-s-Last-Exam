"""Validate the optional CircleCI configuration for the USD 0 rules.

Checks (each prints PASS or FAIL; exit 1 on any FAIL):

- version is 2.1;
- every job uses the `machine` executor with Docker access and a documented
  Ubuntu machine image tag;
- the machine resource class is confirmed on the CircleCI Free plan in
  `config/runners.json` (for the default runner: `large`, 4 vCPU, 15 GB RAM,
  150 GB disk, 20 credits/min, 60-minute maximum job time);
- no paid resource class is selected (only Free-plan classes are allowed);
- every `no_output_timeout` is a whole number of minutes no more than 30m;
- the workflow uses a serial group, so two pipelines do not run at once;
- no job runs the official PLE evaluation (`eval/run.py`), because the Free
  plan job limit (1 hour) is below the official 360-minute task limit;
- no job makes a model API call or uses model, GCP or HF credentials;
- dependency install includes the pinned requirements and pytest;
- the credit math is reported at the correct class rate: 400,000 credits at
  5 credits/min = 80,000 min (small Docker), at 20 credits/min = 20,000 min
  (Linux VM Large) = about 333 full 60-minute jobs;
- results are stored with `store_artifacts`.

Usage:
    python3 scripts/check_circleci_config.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / ".circleci" / "config.yml"
DEFAULT_RUNNERS = ROOT / "config" / "runners.json"

# Linux VM / Remote Docker (x86) classes listed as available on the Free plan
# in the CircleCI pricing matrix (2026-12-30).
FREE_PLAN_CLASSES = {"medium", "large"}

# Linux machine image tags documented by CircleCI (configuration reference,
# 2026-12-30). Pinned tags have the form YYYY.MM.X.
MACHINE_IMAGE_RE = re.compile(
    r"^ubuntu-(2204|2404|2604):(current|\d{4}\.\d{2}\.\d+)$"
)


# Model and cloud credentials must not appear in this free verification job.
FORBIDDEN_COMMAND_TOKENS = (
    "MODEL_PROXY",
    "MODEL_BASE_URL",
    "MODEL_API_KEY",
    "localhost:4000",
    "model_proxy",
    "VERTEXAI",
    "gcloud auth",
    "HF_TOKEN",
)


def credit_budget(credits: int, credits_per_minute: int, job_minutes: int = 60) -> dict:
    """Return minutes and full jobs that a credit amount buys at one rate."""
    if credits_per_minute <= 0:
        raise ValueError("credits_per_minute must be positive")
    minutes = credits / credits_per_minute
    return {
        "credits": credits,
        "credits_per_minute": credits_per_minute,
        "minutes": minutes,
        "full_jobs": int(minutes // job_minutes),
    }


def load_yaml(path: Path):
    import yaml

    return yaml.safe_load(path.read_text(encoding="utf-8"))


def free_plan_class_names(runners: list[dict]) -> set[str]:
    names = set()
    for runner in runners:
        label = str(runner.get("label", ""))
        if runner.get("platform") == "circleci" and label.startswith("circleci-linuxvm-"):
            names.add(label[len("circleci-linuxvm-"):])
    return names


def validate(config_path: Path = DEFAULT_CONFIG, runners_path: Path = DEFAULT_RUNNERS) -> list[tuple[bool, str]]:
    config = load_yaml(config_path)
    runners_cfg = json.loads(runners_path.read_text(encoding="utf-8"))
    runners = runners_cfg.get("runners", [])
    circleci = {
        r["label"]: r for r in runners if r.get("platform") == "circleci"
    }
    results: list[tuple[bool, str]] = []

    def check(ok: bool, message: str) -> None:
        results.append((bool(ok), message))

    check(str(config.get("version")) == "2.1", "CircleCI config version is 2.1")

    jobs = config.get("jobs") or {}
    machine_jobs = [
        (name, job)
        for name, job in jobs.items()
        if isinstance(job, dict) and isinstance(job.get("machine"), dict)
    ]
    check(bool(machine_jobs), "at least one job uses the machine executor")
    non_machine = [
        name
        for name, job in jobs.items()
        if not (isinstance(job, dict) and isinstance(job.get("machine"), dict))
    ]
    check(
        not non_machine,
        f"every job uses the machine executor (non-machine: {non_machine})",
    )

    allowed = FREE_PLAN_CLASSES & free_plan_class_names(runners)
    check(
        "large" in allowed,
        "Config lists the Linux VM large class for the Free plan (4 vCPU, 15 GB, 150 GB)",
    )
    for name, job in machine_jobs:
        machine = job["machine"]
        rc = machine.get("resource_class")
        image = machine.get("image")
        check(
            bool(MACHINE_IMAGE_RE.match(str(image or ""))),
            f"job '{name}' uses a documented Ubuntu machine image tag '{image}'",
        )
        check(
            rc in allowed,
            f"job '{name}' uses Free-plan machine resource_class '{rc}' (allowed: {sorted(allowed)})",
        )
        check(
            rc in FREE_PLAN_CLASSES,
            f"job '{name}' does not select a paid resource class",
        )
        mixed = [key for key in ("docker", "macos", "windows", "executor") if key in job]
        check(
            not mixed,
            f"job '{name}' does not mix the machine executor with another executor ({mixed})",
        )

    runner = circleci.get("circleci-linuxvm-large")
    check(runner is not None, "config/runners.json has circleci-linuxvm-large")
    if runner:
        check(
            (runner.get("cpus"), runner.get("ram_mb"), runner.get("disk_mb"))
            == (4, 15360, 153600),
            "CircleCI Linux VM large values: 4 CPU, 15360 MB RAM, 153600 MB disk",
        )
        check(
            runner.get("max_job_minutes") == 60,
            "CircleCI Free maximum job time is 60 minutes",
        )
        check(
            runner.get("credits_per_minute") == 20,
            "CircleCI Linux VM large costs 20 credits/min",
        )
        os_budget = credit_budget(
            int(runner.get("open_source_credits_per_month", 0)),
            int(runner.get("credits_per_minute", 1)),
            int(runner.get("max_job_minutes", 60)),
        )
        check(
            os_budget["minutes"] == 20000
            and runner.get("open_source_minutes_linuxvm_large") == 20000
            and os_budget["full_jobs"] == 333
            and runner.get("open_source_full_60min_jobs_large") == 333,
            "400,000 open-source credits at 20 credits/min = 20,000 min = 333 full 60-minute jobs",
        )
        check(
            runner.get("open_source_minutes_docker_small") == 80000
            and credit_budget(400000, 5, 60)["minutes"] == 80000,
            "80,000 minutes is the 5 credits/min small Docker figure, not Linux VM Large",
        )
        check(
            runner.get("free_plan_credits_per_month") == 30000
            and credit_budget(30000, 20, 60)["minutes"] == 1500,
            "Free plan 30,000 credits at 20 credits/min = 1,500 min",
        )

    rendered = config_path.read_text(encoding="utf-8")
    check("eval/run.py" not in rendered, "config does not run official PLE evaluation")
    check("harbor==" not in rendered, "config does not install the PLE evaluator")

    workflows = config.get("workflows") or {}
    # CircleCI puts serial-group under the workflow job entry:
    #   - verify:
    #       serial-group: ple-evaluation-pipeline
    serial = any(
        isinstance(job_config, dict) and bool(job_config.get("serial-group"))
        for workflow in workflows.values()
        if isinstance(workflow, dict)
        for job in workflow.get("jobs") or []
        if isinstance(job, dict)
        for job_config in job.values()
        if isinstance(job_config, dict)
    )
    check(serial, "workflow job has a serial-group to prevent overlapping runs")

    steps = [
        step
        for _, job in jobs.items()
        if isinstance(job, dict)
        for step in (job.get("steps") or [])
    ]
    check(
        any(isinstance(s, dict) and "store_artifacts" in s for s in steps),
        "results are exported with store_artifacts",
    )
    run_text = "\n".join(str(s.get("run", "")) for s in steps if isinstance(s, dict))
    for needle, label in (
        ("docker info", "Docker daemon verification step"),
        ("pytest tests/", "full unit test step"),
        ("scripts/smoke_local.py", "local protocol smoke test step"),
        ("scripts/check_circleci_config.py", "CircleCI config validation step"),
        ("scripts/classify_tasks.py", "resource classification step"),
        ("sha256sum", "artifact integrity check step"),
        ("-r requirements.txt", "pinned requirements install"),
        ("pyyaml pytest", "test dependency install"),
    ):
        check(needle in run_text, f"config has a {label}")

    for token in FORBIDDEN_COMMAND_TOKENS:
        check(
            token not in run_text,
            f"job steps do not use model or cloud credential token '{token}'",
        )

    for step in steps:
        run = step.get("run") if isinstance(step, dict) else None
        if not isinstance(run, dict) or "no_output_timeout" not in run:
            continue
        value = str(run["no_output_timeout"])
        match = re.fullmatch(r"(\d+)m", value)
        check(
            match is not None and int(match.group(1)) <= 30,
            f"no_output_timeout '{value}' is a whole number of minutes no more than 30m",
        )

    all_run_text = "\n".join(
        str(step["run"]) for step in steps if isinstance(step, dict) and "run" in step
    )
    for bad in ("--trials", "time_limit_min"):
        check(bad not in all_run_text, f"no official evaluation flag '{bad}' in job steps")

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--runners", default=str(DEFAULT_RUNNERS))
    args = parser.parse_args(argv)

    results = validate(Path(args.config), Path(args.runners))
    failed = 0
    for ok, message in results:
        print(f"{'PASS' if ok else 'FAIL'}: {message}")
        if not ok:
            failed += 1
    print(f"CircleCI config validation: {'PASSED' if failed == 0 else 'FAILED'} ({failed} failed)")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
