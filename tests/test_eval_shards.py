"""Tests for the eval shard plan.

A shard that can run longer than its job timeout loses every result in it when
the job is canceled, so the plan must keep each shard inside the limit.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="the job timeout is read from the workflow YAML")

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


def test_every_shard_fits_the_job_timeout():
    for index, shard in enumerate(shards.SHARDS):
        minutes = shards.shard_minutes(shard)
        assert minutes <= shards.SHARD_JOB_LIMIT_MIN, (
            f"shard {index} {shard} can run {minutes} min, "
            f"over the {shards.SHARD_JOB_LIMIT_MIN} min job limit"
        )


def test_shard_limit_constant_matches_the_workflow_timeout():
    job = _workflow_jobs()["eval-shard"]
    assert job["timeout-minutes"] == shards.SHARD_JOB_LIMIT_MIN


def test_each_shard_holds_one_task():
    for index, shard in enumerate(shards.SHARDS):
        assert len(shard) == 1, f"shard {index} holds {len(shard)} tasks: {shard}"


def test_shards_cover_every_task_exactly_once():
    flat = [task for shard in shards.SHARDS for task in shard]
    ids = [task for task, _, _ in shards.TASKS]

    assert sorted(flat) == sorted(ids)
    assert len(flat) == len(set(flat))


def test_over_limit_shard_is_detected():
    # Two tasks at the official time limit exceed the 390-minute job limit.
    assert shards.shard_minutes(["a", "b"]) > shards.SHARD_JOB_LIMIT_MIN
    assert shards.shard_minutes(["a"]) <= shards.SHARD_JOB_LIMIT_MIN
