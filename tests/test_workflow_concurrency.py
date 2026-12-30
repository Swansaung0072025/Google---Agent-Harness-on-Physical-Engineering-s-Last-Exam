"""Tests for the eval pipeline concurrency design.

GitHub keeps one running and one pending run per concurrency group, and a new
pending run replaces the older pending run. A shared group for every stage
would cancel queued eval runs. These tests pin the fix: a group per stage and
target, and one bounded matrix run for eval-shard.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="the workflow checks read the YAML file")

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "docker-probe.yml"


def _load_plan_module():
    path = ROOT / "scripts" / "eval_plan.py"
    spec = importlib.util.spec_from_file_location("eval_plan", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


plan = _load_plan_module()


def _workflow():
    import yaml

    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _steps(job_name):
    return _workflow()["jobs"][job_name]["steps"]


def test_concurrency_group_is_not_shared_by_every_stage():
    concurrency = _workflow()["concurrency"]
    group = concurrency["group"]
    assert concurrency["cancel-in-progress"] is False
    # A pending run replaces an older pending run in the same group, so the
    # group must change with the stage and with what the run targets.
    assert "github.event.inputs.stage" in group
    assert "github.event.inputs.task_id" in group
    assert "github.event.inputs.shard_tasks" in group


def test_eval_shard_is_a_bounded_matrix_of_one_task_jobs():
    shard = _workflow()["jobs"]["eval-shard"]
    strategy = shard["strategy"]
    assert strategy["fail-fast"] is False
    parallel = strategy["max-parallel"]
    assert isinstance(parallel, int) and 1 <= parallel <= 8
    assert "fromJSON(needs.eval-plan.outputs.matrix" in strategy["matrix"]
    assert shard["needs"] == "eval-plan"


def test_eval_shard_jobs_run_one_matrix_task_and_keep_the_budget():
    run_step = next(s for s in _steps("eval-shard") if s.get("name") == "Run shard")
    assert run_step["env"]["TASK_ID"] == "${{ matrix.task }}"
    assert run_step["env"]["PLE_AGENT_TIME_BUDGET_SEC"] == "19200"
    # The run command must take the task from the matrix, not the full list.
    assert '--tasks "$TASK_ID"' in run_step["run"]


def test_eval_shard_artifacts_are_named_by_task():
    names = [
        s["with"]["name"]
        for s in _steps("eval-shard")
        if str(s.get("uses", "")).startswith("actions/upload-artifact")
    ]
    assert names, "eval-shard must upload artifacts"
    assert all("matrix.task" in name for name in names), names
    assert all("github.run_id" not in name for name in names), names
    assert len(names) == len(set(names))


def test_eval_plan_reports_the_matrix_from_the_plan_script():
    jobs = _workflow()["jobs"]
    assert jobs["eval-plan"]["outputs"]["matrix"] == "${{ steps.plan.outputs.matrix }}"
    step = next(s for s in _steps("eval-plan") if s.get("id") == "plan")
    assert step["env"]["SHARD_TASKS"] == "${{ github.event.inputs.shard_tasks }}"
    assert "scripts/eval_plan.py" in step["run"]
    assert "GITHUB_OUTPUT" in step["run"]


def test_plan_builds_one_matrix_entry_per_task():
    known = plan.known_tasks()
    assert len(known) == 29
    matrix = plan.plan("roof-deck-design, lv-cable-sizing", known)
    assert matrix == {"task": ["roof-deck-design", "lv-cable-sizing"]}
    assert json.loads(json.dumps(matrix)) == matrix


def test_plan_stops_on_empty_list():
    with pytest.raises(SystemExit, match="shard_tasks is empty"):
        plan.plan(" , ", plan.known_tasks())


def test_plan_stops_on_a_repeated_task():
    with pytest.raises(SystemExit, match="lists a task twice"):
        plan.plan("roof-deck-design,roof-deck-design", plan.known_tasks())


def test_plan_stops_on_a_task_outside_the_dev_set():
    with pytest.raises(SystemExit, match="not dev tasks: made-up-task"):
        plan.plan("roof-deck-design,made-up-task", plan.known_tasks())
