"""Tests for the runner label check that runs before the probe and eval jobs."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNERS = ROOT / "config" / "runners.json"


def _load():
    path = ROOT / "scripts" / "check_runner_choice.py"
    spec = importlib.util.spec_from_file_location("check_runner_choice", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


choice = _load()


def test_only_confirmed_free_runner_is_configured():
    data = json.loads(RUNNERS.read_text(encoding="utf-8"))
    github = [r for r in data["runners"] if r.get("platform", "github") == "github"]
    labels = [r["label"] for r in github]
    assert labels == ["ubuntu-latest"]
    runner = data["runners"][0]
    assert runner["platform"] == "github"
    assert runner["available"] is True
    assert runner["kind"] == "github-hosted-standard"
    assert (runner["cpus"], runner["ram_mb"], runner["disk_mb"]) == (4, 16384, 14336)
    assert runner["docker"] is True
    assert runner["max_job_minutes"] == 360
    assert "public" in runner["source"]


def test_configured_runner_passes(capsys):
    assert choice.main(["--runner", "ubuntu-latest"]) == 0
    out = capsys.readouterr().out
    assert "Runner choice: PASSED" in out
    assert "ubuntu-latest" in out


def test_unknown_runner_fails_with_configured_labels(capsys):
    assert choice.main(["--runner", "my-8-core-runner"]) == 1
    out = capsys.readouterr().out
    assert "is not configured" in out
    assert "Configured runner labels: ubuntu-latest" in out
    assert "config/runners.json" in out


def test_circleci_label_is_not_a_github_runner(capsys):
    assert choice.main(["--runner", "circleci-linuxvm-large"]) == 1
    out = capsys.readouterr().out
    assert "is not configured" in out


def test_unavailable_runner_fails(capsys, tmp_path):
    config = {
        "runners": [
            {"label": "ubuntu-latest", "available": True},
            {"label": "pending-runner", "available": False},
        ]
    }
    path = tmp_path / "runners.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    assert choice.main(["--runner", "pending-runner", "--config", str(path)]) == 1
    out = capsys.readouterr().out
    assert "marked not available" in out
    assert "pending-runner" in out
