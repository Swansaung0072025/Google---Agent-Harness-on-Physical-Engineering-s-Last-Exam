"""Tests for the runner resource check used by the probe and eval stages."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name, rel):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


resources = _load("check_runner_resources", "scripts/check_runner_resources.py")
classify_module = _load("classify_tasks", "scripts/classify_tasks.py")


def _failed(cpus, ram_mb, disk_mb, docker_ok):
    return [c.name for c in resources.checks(cpus, ram_mb, disk_mb, docker_ok) if not c.ok]


def test_standard_runner_fails_full_set_on_cpu_ram_and_disk():
    # GitHub-hosted ubuntu-latest on a public repository: 4 CPUs, 16 GB RAM, 14 GB SSD.
    failed = _failed(4, 16000, 14000, True)
    assert failed == ["CPU", "RAM", "Disk"]
    ok, text = resources.report(4, 16000, 14000, True)
    assert ok is False
    assert "Runner feasibility: INSUFFICIENT" in text


def test_larger_runner_passes_full_set():
    # A hypothetical 8-CPU runner that meets the official requirements.
    ok, text = resources.report(8, 32768, 300 * 1024, True)
    assert ok is True
    assert "Runner feasibility: PASSED" in text
    assert _failed(8, 32768, 300 * 1024, True) == []


def test_exact_thresholds_pass():
    ok, _ = resources.report(
        resources.MIN_CPUS, resources.MIN_RAM_MB, resources.MIN_DISK_MB, True
    )
    assert ok is True
    assert resources.MIN_CPUS == 6
    assert resources.MIN_RAM_MB == 16640
    assert resources.MIN_DISK_MB == 27648


def test_missing_docker_daemon_fails_even_with_big_resources():
    failed = _failed(8, 32768, 300 * 1024, False)
    assert failed == ["Docker"]


def test_checks_task_uses_upper_bounds_until_exact_values_exist():
    ok, text = resources.report(
        4, 16000, 14000, True, tasks=["roof-deck-design"], catalog={}
    )
    assert ok is False
    assert "upper bound" in text
    assert "roof-deck-design Disk check: PASS" in text
    assert "roof-deck-design CPU check: FAIL" in text
    assert "roof-deck-design RAM check: FAIL" in text


def test_rubric_task_requires_the_world_image_disk():
    need = resources.task_requirement("fire-test-validation-memo", "rubric", {})
    assert need["world"] is True
    assert need["disk_mb"] == resources.MIN_DISK_MB
    ok, text = resources.report(
        6, resources.MIN_RAM_MB, 20000, True,
        tasks=["fire-test-validation-memo"], catalog={},
    )
    assert ok is False
    assert "fire-test-validation-memo Disk check: FAIL" in text
    assert "17 GB world image" in text


def test_exact_small_task_passes_the_standard_runner():
    catalog = {
        "roof-deck-design": {"cpus": 2, "memory_mb": 4096, "world": False}
    }
    need = resources.task_requirement("roof-deck-design", "checks", catalog)
    assert need["source"] == "exact"
    assert need["cpus"] == 4
    assert need["ram_mb"] == 4096 + resources.SERVE_EGRESS_MB
    assert need["disk_mb"] == 10 * 1024
    ok, text = resources.report(
        4, 16000, 14000, True, tasks=["roof-deck-design"], catalog=catalog
    )
    assert ok is True
    assert "Runner feasibility: PASSED" in text


def test_exact_large_task_fails_the_standard_runner():
    catalog = {
        "roof-deck-design": {"cpus": 4, "memory_mb": 12288, "world": False}
    }
    ok, text = resources.report(
        4, 16000, 14000, True, tasks=["roof-deck-design"], catalog=catalog
    )
    assert ok is False
    assert "Runner feasibility: INSUFFICIENT" in text


def test_task_catalog_overrides_and_unknown_task_fails():
    catalog = {
        "roof-deck-design": {"cpus": 2, "memory_mb": 4096, "world": False}
    }
    need = resources.task_requirement(
        "roof-deck-design", "checks", catalog, task_cpus=3, task_ram_mb=8192, world=True
    )
    assert need["cpus"] == 5
    assert need["ram_mb"] == 8192 + resources.SERVE_EGRESS_MB
    assert need["world"] is True
    try:
        resources.requirements_for(["made-up-task"])
    except SystemExit as exc:
        assert "not in the official dev set" in str(exc)
    else:
        raise AssertionError("an unknown task must stop the check")


def test_main_exit_status_and_output(capsys):
    assert resources.main(
        ["--cpus", "4", "--ram-mb", "16000", "--disk-mb", "14000", "--docker-ok", "1"]
    ) == 1
    out = capsys.readouterr().out
    assert "CPU check: FAIL" in out
    assert "Runner feasibility: INSUFFICIENT" in out

    assert resources.main(
        ["--cpus", "8", "--ram-mb", "32768", "--disk-mb", "307200", "--docker-ok", "1"]
    ) == 0
    out = capsys.readouterr().out
    assert "Runner feasibility: PASSED" in out

    assert resources.main(
        ["--task", "roof-deck-design", "--task-cpus", "2", "--task-ram-mb", "4096",
         "--world", "0", "--cpus", "4", "--ram-mb", "16000", "--disk-mb", "14000",
         "--docker-ok", "1", "--catalog", str(ROOT / "config" / "task_resources.json")]
    ) == 0
    out = capsys.readouterr().out
    assert "roof-deck-design CPU check: PASS" in out


def test_classification_on_ubuntu_latest_marks_world_tasks_unsupported():
    config = json.loads((ROOT / "config" / "runners.json").read_text(encoding="utf-8"))
    runner = next(r for r in config["runners"] if r["label"] == "ubuntu-latest")
    rows = classify_module.classify(runner, {})
    assert len(rows) == 29
    by_status = {}
    for row in rows:
        by_status.setdefault(row["status"], []).append(row)
    assert len(by_status.get("FULLY SUPPORTED", [])) == 0
    # With no exact task values, non-world tasks are only partially supported.
    assert len(by_status.get("PARTIALLY SUPPORTED", [])) == 15
    # Rubric tasks are treated as world tasks and fail the 14 GB disk.
    assert len(by_status.get("NOT SUPPORTED", [])) == 14
    assert all("Disk" in row["failed"] for row in by_status["NOT SUPPORTED"])


def test_classification_marks_a_runner_below_the_lowest_task_demand_unsupported():
    config = json.loads((ROOT / "config" / "runners.json").read_text(encoding="utf-8"))
    runner = next(r for r in config["runners"] if r["label"] == "ubuntu-latest")
    tiny = dict(runner, cpus=2, ram_mb=4096)
    rows = classify_module.classify(tiny, {})
    assert len(rows) == 29
    # No exact values and below the lowest task demand (4 CPUs, 8.25 GB with
    # serve and egress), so even a partial fit is impossible.
    assert all(row["infra_status"] == "NOT SUPPORTED" for row in rows)


def test_classification_with_exact_small_task_is_fully_supported():
    config = json.loads((ROOT / "config" / "runners.json").read_text(encoding="utf-8"))
    runner = next(r for r in config["runners"] if r["label"] == "ubuntu-latest")
    catalog = {
        "roof-deck-design": {"cpus": 2, "memory_mb": 4096, "world": False}
    }
    rows = classify_module.classify(runner, catalog)
    row = next(r for r in rows if r["task"] == "roof-deck-design")
    assert row["status"] == "FULLY SUPPORTED"
