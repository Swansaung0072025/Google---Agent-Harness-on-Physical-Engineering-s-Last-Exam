"""Tests for the artifact coverage check that submission-check runs."""

import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="the coverage check reads the dev set with PyYAML")

ROOT = Path(__file__).resolve().parents[1]

# A tiny stand-in for the official dev set, so the test needs no download.
DEV_SET = """tasks:
- id: alpha-task
  grading: checks
- id: beta-task
  grading: rubric
- id: gamma-task
  grading: checks
"""


def _load_coverage_module():
    path = ROOT / "scripts" / "check_artifact_coverage.py"
    spec = importlib.util.spec_from_file_location("check_artifact_coverage", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


coverage = _load_coverage_module()


def _make_entry(tmp_path, folders):
    (tmp_path / "artifacts").mkdir()
    for name in folders:
        (tmp_path / "artifacts" / name).mkdir()
    dev_set = tmp_path / "dev_set.yaml"
    dev_set.write_text(DEV_SET, encoding="utf-8")
    return tmp_path, dev_set


def test_full_tree_passes(tmp_path, capsys):
    entry, dev_set = _make_entry(tmp_path, ["alpha-task", "beta-task", "gamma-task"])

    assert coverage.check(entry, dev_set) == 0

    out = capsys.readouterr().out
    assert "dev tasks: 3; covered by artifacts/: 3" in out
    assert "artifacts/ covers every dev task: PASSED" in out


def test_missing_task_fails_and_names_it(tmp_path, capsys):
    entry, dev_set = _make_entry(tmp_path, ["alpha-task", "gamma-task"])

    assert coverage.check(entry, dev_set) == 1

    out = capsys.readouterr().out
    assert "ERROR: artifacts/ is missing 1 of 3 dev tasks:" in out
    assert "  - beta-task" in out
    assert "PASSED" not in out


def test_unknown_folder_only_warns(tmp_path, capsys):
    entry, dev_set = _make_entry(
        tmp_path, ["alpha-task", "beta-task", "gamma-task", "not-a-task"]
    )

    assert coverage.check(entry, dev_set) == 0

    out = capsys.readouterr().out
    assert "warning: folders not in the dev set: not-a-task" in out
    assert "PASSED" in out
