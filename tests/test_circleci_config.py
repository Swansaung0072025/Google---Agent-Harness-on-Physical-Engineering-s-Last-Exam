"""Tests for the optional CircleCI Free configuration and its limits.

No CircleCI job has run yet. These tests check the local config against the
verified CircleCI facts and the USD 0 rules: Free-plan machine class, Docker
access, 1-hour job limit, no official evaluation, artifact export, serial
group, and no break to the GitHub Actions workflow.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="the CircleCI config is YAML")

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".circleci" / "config.yml"
RUNNERS = ROOT / "config" / "runners.json"
WORKFLOW = ROOT / ".github" / "workflows" / "docker-probe.yml"


def _load(name, rel):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


validate_module = _load("check_circleci_config", "scripts/check_circleci_config.py")
classify_module = _load("classify_tasks", "scripts/classify_tasks.py")
resources = _load("check_runner_resources", "scripts/check_runner_resources.py")
choice = _load("check_runner_choice", "scripts/check_runner_choice.py")


def _config():
    import yaml

    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def _circleci_runner():
    data = json.loads(RUNNERS.read_text(encoding="utf-8"))
    return next(r for r in data["runners"] if r["platform"] == "circleci")


def test_circleci_runner_matches_verified_free_plan_resources():
    runner = _circleci_runner()
    assert runner["label"] == "circleci-linuxvm-large"
    assert runner["kind"] == "circleci-machine"
    assert (runner["cpus"], runner["ram_mb"], runner["disk_mb"]) == (4, 15360, 153600)
    assert runner["docker"] is True
    assert runner["max_job_minutes"] == 60
    assert runner["credits_per_minute"] == 20
    # The repository is not connected and the open-source allowance is not on.
    assert runner["repo_enabled"] is False
    assert runner["open_source_credits_activated"] is False


def test_circleci_job_uses_free_machine_class_with_docker_access():
    config = _config()
    assert str(config["version"]) == "2.1"
    job = config["jobs"]["verify"]
    machine = job["machine"]
    assert machine["resource_class"] == "large"
    assert machine["image"] == "ubuntu-2404:current"
    # Machine executor only: no separate docker executor and no remote Docker.
    assert "docker" not in job
    text = CONFIG.read_text(encoding="utf-8")
    assert "docker info" in text
    assert "docker run --rm hello-world" in text


def test_circleci_config_does_not_run_official_evaluation():
    text = CONFIG.read_text(encoding="utf-8")
    # Free plan stops a job after 1 hour; official tasks allow 360 minutes.
    assert "eval/run.py" not in text
    assert "harbor==" not in text
    assert "--trials" not in text
    runner = _circleci_runner()
    assert runner["max_job_minutes"] < classify_module.OFFICIAL_TASK_MINUTES


def test_circleci_config_validator_passes():
    results = validate_module.validate(CONFIG, RUNNERS)
    failed = [message for ok, message in results if not ok]
    assert failed == []
    assert validate_module.main([]) == 0


def test_circleci_validator_rejects_paid_class_and_eval(tmp_path):
    import yaml

    bad = _config()
    bad["jobs"]["verify"]["machine"]["resource_class"] = "xlarge"
    bad["jobs"]["verify"]["steps"].append({"run": {"command": "python eval/run.py ."}})
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    results = validate_module.validate(path, RUNNERS)
    failed = [message for ok, message in results if not ok]
    assert any("xlarge" in message for message in failed)
    assert any("paid resource class" in message for message in failed)
    assert any("official PLE evaluation" in message for message in failed)


def test_circleci_has_serial_group_and_artifact_export():
    config = _config()
    jobs = config["workflows"]["verify"]["jobs"]
    serial = [
        value.get("serial-group")
        for j in jobs
        if isinstance(j, dict)
        for value in ([j] + [v for v in j.values() if isinstance(v, dict)])
        if value.get("serial-group")
    ]
    assert serial == ["ple-evaluation-pipeline"]
    text = CONFIG.read_text(encoding="utf-8")
    assert "store_artifacts" in text
    assert "sha256sum" in text
    assert "scripts/smoke_local.py" in text
    assert "pytest tests/" in text
    # store_artifacts already exports the whole directory; no extra tar copy.
    assert "checkpoint.tar.gz" not in text


def test_classification_on_circleci_separates_infrastructure_and_runtime():
    runner = _circleci_runner()
    rows = classify_module.classify(runner, {})
    assert len(rows) == 29
    # Disk is enough for every task (150 GB), including world tasks.
    assert all("Disk" not in row["failed"] for row in rows)
    # With no exact task values, the official upper bounds do not fit
    # 4 CPUs and 15 GB RAM, so none is fully supported.
    assert all(row["infra_status"] == "PARTIALLY SUPPORTED" for row in rows)
    # Every task needs 360 minutes; CircleCI Free stops at 60.
    assert all(row["runtime_status"] == "NOT SUPPORTED" for row in rows)
    assert all(row["official_budget_comparable"] is False for row in rows)
    assert all(row["status"] == "NOT SUPPORTED" for row in rows)


def test_circleci_can_fully_support_infrastructure_but_not_full_budget_with_exact_values():
    runner = _circleci_runner()
    catalog = {
        "roof-deck-design": {"cpus": 2, "memory_mb": 4096, "world": False}
    }
    rows = classify_module.classify(runner, catalog)
    row = next(r for r in rows if r["task"] == "roof-deck-design")
    assert row["infra_status"] == "FULLY SUPPORTED"
    assert row["runtime_status"] == "NOT SUPPORTED"
    assert row["status"] == "NOT SUPPORTED"
    assert row["official_budget_comparable"] is False


def test_github_runner_selection_ignores_circleci_entries(capsys):
    assert choice.main(["--runner", "ubuntu-latest"]) == 0
    assert choice.main(["--runner", "circleci-linuxvm-large"]) == 1
    out = capsys.readouterr().out
    assert "Configured runner labels: ubuntu-latest" in out


def test_credit_math_uses_the_resource_class_rate():
    # 400,000 credits at 5 credits/min (small Docker) = 80,000 min.
    small = validate_module.credit_budget(400000, 5, 60)
    assert small["minutes"] == 80000
    assert small["full_jobs"] == 1333
    # 400,000 credits at 20 credits/min (Linux VM Large) = 20,000 min.
    large = validate_module.credit_budget(400000, 20, 60)
    assert large["minutes"] == 20000
    assert large["full_jobs"] == 333
    # Free plan 30,000 credits at 20 credits/min = 1,500 min.
    free = validate_module.credit_budget(30000, 20, 60)
    assert free["minutes"] == 1500
    assert free["full_jobs"] == 25
    runner = _circleci_runner()
    assert runner["open_source_credits_per_month"] == 400000
    assert runner["open_source_minutes_docker_small"] == 80000
    assert runner["open_source_minutes_linuxvm_large"] == 20000
    assert runner["open_source_full_60min_jobs_large"] == 333
    assert runner["free_plan_credits_per_month"] == 30000
    assert runner["open_source_credits_activated"] is False


def test_circleci_config_makes_no_model_calls_and_installs_test_deps():
    text = CONFIG.read_text(encoding="utf-8")
    for token in validate_module.FORBIDDEN_COMMAND_TOKENS:
        assert token not in text, token
    assert "-r requirements.txt" in text
    assert "pyyaml pytest" in text
    assert "usage.txt" in text
    # No secrets are requested from the CircleCI project settings.
    assert "context:" not in CONFIG.read_text(encoding="utf-8")


def test_circleci_validator_rejects_model_call(tmp_path):
    import yaml

    bad = _config()
    for step in bad["jobs"]["verify"]["steps"]:
        if isinstance(step, dict) and isinstance(step.get("run"), dict):
            if step["run"].get("name") == "Validate workflow and harness configs":
                step["run"]["command"] += "\ncurl -H \"Authorization: Bearer $MODEL_API_KEY\" http://localhost:4000/health\n"
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    results = validate_module.validate(path, RUNNERS)
    failed = [message for ok, message in results if not ok]
    assert any("MODEL_API_KEY" in message for message in failed)
    assert any("localhost:4000" in message for message in failed)


def test_circleci_validator_rejects_bad_image_mixed_executor_and_long_timeout(tmp_path):
    import yaml

    bad = _config()
    bad["jobs"]["verify"]["machine"]["image"] = "default"
    for step in bad["jobs"]["verify"]["steps"]:
        if isinstance(step, dict) and isinstance(step.get("run"), dict):
            if step["run"].get("name") == "Install dependencies":
                step["run"]["no_output_timeout"] = "90m"
    bad["jobs"]["extra"] = {
        "docker": [{"image": "cimg/python:3.12"}],
        "steps": [{"run": "echo extra"}],
    }
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(bad), encoding="utf-8")
    results = validate_module.validate(path, RUNNERS)
    failed = [message for ok, message in results if not ok]
    assert any("documented Ubuntu machine image tag" in message for message in failed)
    assert any("every job uses the machine executor" in message for message in failed)
    assert any("no_output_timeout '90m'" in message for message in failed)


def test_circleci_validator_rejects_wrong_credit_figures(tmp_path):
    import yaml

    config = json.loads(RUNNERS.read_text(encoding="utf-8"))
    runner = next(r for r in config["runners"] if r["platform"] == "circleci")
    runner["open_source_minutes_linuxvm_large"] = 80000
    runner["open_source_full_60min_jobs_large"] = 1333
    path = tmp_path / "runners.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    results = validate_module.validate(CONFIG, path)
    failed = [message for ok, message in results if not ok]
    assert any("20,000 min" in message for message in failed)


def test_github_workflow_is_unchanged_and_has_no_circleci_paid_runner():
    import yaml

    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    jobs = data["jobs"]
    assert jobs["runner-check"]["runs-on"] == "ubuntu-latest"
    for job_name in ("probe", "eval-single", "eval-shard"):
        assert jobs[job_name]["runs-on"] == "${{ github.event.inputs.runner || 'ubuntu-latest' }}"
    assert jobs["eval-single"]["timeout-minutes"] == 340
    assert jobs["eval-shard"]["timeout-minutes"] == 340
    assert "circleci" not in WORKFLOW.read_text(encoding="utf-8").lower()
