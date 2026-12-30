"""Tests for the eval pipeline concurrency and runner design.

GitHub allows one running job and, by default, one pending job per concurrency
group; a new pending job replaces the older pending job. These tests pin the
design that keeps every task result:

- one workflow-level group (ple-evaluation-pipeline) with queue: max and
  cancel-in-progress: false, so only one pipeline run is active and up to 100
  pending runs wait instead of replacing older pending runs;
- one job-level lock per task id, shared by eval-single and eval-shard,
  also with queue: max;
- fail-fast: false, and overwrite: true so a rerun can replace its artifact;
- every runner is a configured label checked before the jobs start;
- probe and eval jobs check the runner resources they actually need.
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


def _render_group(template, **values):
    """Replace the workflow expressions the locks use and return the group."""
    out = template
    for name, value in values.items():
        out = out.replace(f"${{{{ github.event.inputs.{name} }}}}", value)
        out = out.replace(f"${{{{ matrix.{name} }}}}", value)
    assert "${{\"" not in out, out
    return out


def _single_group(task):
    group = _workflow()["jobs"]["eval-single"]["concurrency"]["group"]
    return _render_group(group, task_id=task)


def _shard_group(task):
    group = _workflow()["jobs"]["eval-shard"]["concurrency"]["group"]
    return _render_group(group, task=task)


def test_global_pipeline_queue_keeps_pending_runs_and_never_cancels():
    workflow = _workflow()
    lock = workflow["concurrency"]
    assert lock["group"] == "ple-evaluation-pipeline"
    assert lock["cancel-in-progress"] is False
    assert lock["queue"] == "max"
    # A job-level lock must not replace the global one.
    for job_name in ("eval-single", "eval-shard"):
        job_lock = workflow["jobs"][job_name]["concurrency"]
        assert job_lock["queue"] == "max"
        assert job_lock["cancel-in-progress"] is False


def test_task_locks_are_job_level_shared_and_use_queue_max():
    workflow = _workflow()
    for job_name, task_key in (
        ("eval-single", "github.event.inputs.task_id"),
        ("eval-shard", "matrix.task"),
    ):
        lock = workflow["jobs"][job_name]["concurrency"]
        assert lock["cancel-in-progress"] is False
        assert lock["queue"] == "max"
        assert lock["group"] == f"ple-task-${{{{ {task_key} }}}}"


def test_eval_single_and_eval_shard_share_the_lock_for_one_task():
    assert _single_group("roof-deck-design") == "ple-task-roof-deck-design"
    assert _shard_group("roof-deck-design") == "ple-task-roof-deck-design"
    assert _single_group("roof-deck-design") == _shard_group("roof-deck-design")


def test_overlapping_batches_lock_the_shared_task_to_the_same_group():
    known = plan.known_tasks()
    batch_a = plan.plan("roof-deck-design,lv-cable-sizing", known)["task"]
    batch_b = plan.plan("roof-deck-design,foundation-strategy", known)["task"]
    groups_a = {task: _shard_group(task) for task in batch_a}
    groups_b = {task: _shard_group(task) for task in batch_b}
    # The shared task has one group across both batches.
    assert groups_a["roof-deck-design"] == groups_b["roof-deck-design"]
    # Tasks that are not shared have different groups.
    assert groups_a["lv-cable-sizing"] != groups_b["foundation-strategy"]


def test_two_full_set_dispatches_lock_each_task_separately_and_keep_pending():
    known = plan.known_tasks()
    tasks = plan.plan(",".join(known), known)["task"]
    groups = [_shard_group(task) for task in tasks]
    assert len(tasks) == 29
    assert len(set(groups)) == 29
    # The same task in a second dispatch maps to the same group.
    assert [_shard_group(task) for task in tasks] == groups
    # queue: max allows up to 100 pending jobs, more than two full dev sets.
    for job_name in ("eval-single", "eval-shard"):
        assert _workflow()["jobs"][job_name]["concurrency"]["queue"] == "max"


def test_eval_shard_is_a_bounded_matrix_of_one_task_jobs():
    shard = _workflow()["jobs"]["eval-shard"]
    strategy = shard["strategy"]
    assert strategy["fail-fast"] is False
    parallel = strategy["max-parallel"]
    assert isinstance(parallel, int) and 1 <= parallel <= 8
    assert "fromJSON(needs.eval-plan.outputs.matrix" in strategy["matrix"]
    assert shard["needs"] == "eval-plan"
    # eval-plan waits for runner-check, so an invalid runner stops the shard
    # before the matrix starts.
    assert _workflow()["jobs"]["eval-plan"]["needs"] == "runner-check"


def test_eval_shard_jobs_run_one_matrix_task_and_keep_the_budget():
    run_step = next(s for s in _steps("eval-shard") if s.get("name") == "Run shard")
    assert run_step["env"]["TASK_ID"] == "${{ matrix.task }}"
    assert run_step["env"]["PLE_AGENT_TIME_BUDGET_SEC"] == "19200"
    # The run command must take the task from the matrix, not the full list.
    assert '--tasks "$TASK_ID"' in run_step["run"]


def test_eval_artifacts_are_named_by_task_and_reruns_overwrite_them():
    for job_name in ("eval-single", "eval-shard"):
        uploads = [
            s
            for s in _steps(job_name)
            if str(s.get("uses", "")).startswith("actions/upload-artifact")
        ]
        assert len(uploads) == 2, job_name
        names = [s["with"]["name"] for s in uploads]
        assert all("matrix.task" in n or "inputs.task_id" in n for n in names), names
        assert all("github.run_id" not in n for n in names), names
        assert all("github.run_attempt" not in n for n in names), names
        assert len(names) == len(set(names))
        for upload in uploads:
            assert upload["with"]["overwrite"] is True, job_name
            assert upload["with"]["retention-days"] == 30, job_name


def test_probe_and_eval_jobs_run_on_the_chosen_runner():
    workflow = _workflow()
    # YAML 1.1 parses the unquoted key `on` as the boolean True.
    triggers = workflow.get("on") or workflow.get(True)
    runner_input = triggers["workflow_dispatch"]["inputs"]["runner"]
    assert runner_input["default"] == "ubuntu-latest"
    expression = "${{ github.event.inputs.runner || 'ubuntu-latest' }}"
    for job_name in ("probe", "eval-single", "eval-shard"):
        assert workflow["jobs"][job_name]["runs-on"] == expression, job_name


def test_runner_choice_is_validated_before_probe_and_eval_jobs():
    workflow = _workflow()
    jobs = workflow["jobs"]
    check = jobs["runner-check"]
    assert check["runs-on"] == "ubuntu-latest"
    step = next(
        s for s in check["steps"] if "scripts/check_runner_choice.py" in str(s.get("run", ""))
    )
    assert step["env"]["RUNNER_LABEL"] == "${{ github.event.inputs.runner || 'ubuntu-latest' }}"
    assert jobs["probe"]["needs"] == "runner-check"
    assert jobs["eval-single"]["needs"] == "runner-check"
    assert jobs["eval-plan"]["needs"] == "runner-check"
    # The runner-check job runs on a standard runner, so an unknown label
    # cannot make this check wait for a runner that does not exist.
    assert check["runs-on"] == "ubuntu-latest"
    assert "runs-on" not in step


def test_eval_jobs_check_resources_for_the_selected_task():
    for job_name, task_key in (
        ("eval-single", "github.event.inputs.task_id"),
        ("eval-shard", "matrix.task"),
    ):
        step = next(
            s
            for s in _steps(job_name)
            if "scripts/check_runner_resources.py" in str(s.get("run", ""))
        )
        assert step["env"]["TASK_ID"] == f"${{{{ {task_key} }}}}"
        assert '--task "$TASK_ID"' in step["run"]
        assert "--cpus" in step["run"] and "--ram-mb" in step["run"]
        assert "--disk-mb" in step["run"] and "--docker-ok" in step["run"]


def test_probe_measures_resources_and_fails_when_the_runner_is_too_small():
    steps = _steps("probe")
    measure = next(
        s for s in steps if "scripts/check_runner_resources.py" in str(s.get("run", ""))
    )
    for flag in ("--cpus", "--ram-mb", "--disk-mb", "--docker-ok"):
        assert flag in measure["run"]
    assert "PROBE_EXIT" in measure["run"]
    upload = next(
        s
        for s in steps
        if str(s.get("uses", "")).startswith("actions/upload-artifact")
    )
    assert upload["if"] == "always()"
    final = steps[-1]
    assert final["if"] == "always()"
    assert "Runner feasibility: PASSED" in final["run"]
    assert "exit 1" in final["run"]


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
