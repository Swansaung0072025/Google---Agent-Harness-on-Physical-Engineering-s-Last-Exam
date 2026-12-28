"""Tests for the eval shard plan.

A shard that can run longer than its job timeout loses every result in it when
the job is canceled, so the plan must stay inside the limit. The limit itself
must stay inside GitHub's hard 6-hour cap on one hosted job.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="the job timeouts are read from the workflow YAML")

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "docker-probe.yml"


def _load_shards_module():
    path = ROOT / "scripts" / "eval_shards.py"
    spec = importlib.util.spec_from_file_location("eval_shards", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


shards = _load_shards_module()


def _workflow_jobs():
    import yaml

    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def _job_timeout(name):
    return _workflow_jobs()[name]["timeout-minutes"]


def _task_steps():
    """The workflow steps that start a real task run, with their env."""
    steps = []
    for job_name in ("eval-single", "eval-shard"):
        for step in _workflow_jobs()[job_name]["steps"]:
            if str(step.get("name", "")).startswith("Run "):
                steps.append((job_name, step))
    return steps


def test_every_shard_fits_its_job_timeout_with_setup():
    # The real guard: the worst-case task time plus setup must fit the timeout
    # the workflow sets, not just the platform cap.
    timeout = _job_timeout("eval-shard")
    for index, shard in enumerate(shards.SHARDS):
        needed = shards.shard_minutes(shard) + shards.SETUP_MARGIN_MIN
        assert needed <= timeout, (
            f"shard {index} {shard} needs {needed} min "
            f"(task time plus {shards.SETUP_MARGIN_MIN} min setup), "
            f"over the {timeout} min eval-shard timeout"
        )


def test_every_shard_fits_the_platform_cap():
    for index, shard in enumerate(shards.SHARDS):
        needed = shards.shard_minutes(shard) + shards.SETUP_MARGIN_MIN
        assert needed <= shards.GITHUB_JOB_CAP_MIN, (
            f"shard {index} {shard} needs {needed} min, "
            f"over the {shards.GITHUB_JOB_CAP_MIN} min platform cap"
        )


def test_job_limit_leaves_room_for_setup():
    assert shards.SHARD_JOB_LIMIT_MIN < shards.GITHUB_JOB_CAP_MIN
    assert (
        shards.SHARD_JOB_LIMIT_MIN + shards.SETUP_MARGIN_MIN
        <= shards.GITHUB_JOB_CAP_MIN
    )


def test_task_budget_is_inside_the_job_limit():
    assert shards.task_budget_minutes() == (
        shards.SHARD_JOB_LIMIT_MIN - shards.SETUP_MARGIN_MIN
    )
    assert shards.task_budget_minutes() <= shards.TASK_TIME_LIMIT_MIN


def test_shard_limit_constant_matches_the_workflow_timeout():
    assert _job_timeout("eval-shard") == shards.SHARD_JOB_LIMIT_MIN


def test_workflow_clamps_the_agent_budget_to_the_plan():
    # The plan assumes the harness stops a task early enough to leave the setup
    # margin. The workflow must pass that budget, or the assumption is false.
    expected = str(shards.task_budget_minutes() * 60)
    steps = _task_steps()
    assert len(steps) == 2, f"expected both task jobs to run eval/run.py: {steps}"
    for job_name, step in steps:
        assert step["env"].get(shards.AGENT_BUDGET_ENV) == expected, (
            f"{job_name} must set {shards.AGENT_BUDGET_ENV}={expected}, "
            f"got {step['env'].get(shards.AGENT_BUDGET_ENV)!r}"
        )


def test_no_job_timeout_exceeds_the_platform_cap():
    for name, job in _workflow_jobs().items():
        minutes = job.get("timeout-minutes")
        if minutes is None:
            continue
        assert minutes <= shards.GITHUB_JOB_CAP_MIN, (
            f"job {name} sets timeout-minutes: {minutes}, "
            f"over the {shards.GITHUB_JOB_CAP_MIN} min cap"
        )


def test_each_shard_holds_one_task():
    for index, shard in enumerate(shards.SHARDS):
        assert len(shard) == 1, f"shard {index} holds {len(shard)} tasks: {shard}"


def test_shards_cover_every_task_exactly_once():
    flat = [task for shard in shards.SHARDS for task in shard]
    ids = [task for task, _, _ in shards.TASKS]

    assert sorted(flat) == sorted(ids)
    assert len(flat) == len(set(flat))


def test_two_task_shard_is_detected():
    # Two tasks cannot fit in one job after the setup margin.
    two = shards.shard_minutes(["a", "b"]) + shards.SETUP_MARGIN_MIN
    one = shards.shard_minutes(["a"]) + shards.SETUP_MARGIN_MIN

    assert two > shards.SHARD_JOB_LIMIT_MIN
    assert one <= shards.SHARD_JOB_LIMIT_MIN
