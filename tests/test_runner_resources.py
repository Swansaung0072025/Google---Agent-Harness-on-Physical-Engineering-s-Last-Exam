"""Tests for the runner resource check used by the probe stage."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    path = ROOT / "scripts" / "check_runner_resources.py"
    spec = importlib.util.spec_from_file_location("check_runner_resources", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


resources = _load()


def _failed(cpus, ram_mb, disk_mb, docker_ok):
    return [c.name for c in resources.checks(cpus, ram_mb, disk_mb, docker_ok) if not c.ok]


def test_standard_runner_fails_cpu_ram_and_disk():
    # GitHub-hosted ubuntu-latest: 4 CPUs, 16 GB RAM, 14 GB SSD.
    failed = _failed(4, 16000, 14000, True)
    assert failed == ["CPU", "RAM", "Disk"]
    ok, text = resources.report(4, 16000, 14000, True)
    assert ok is False
    assert "Runner feasibility: INSUFFICIENT" in text
    assert "8 CPUs, 32 GB RAM, 300 GB SSD" in text


def test_larger_runner_passes():
    # GitHub-hosted 8-vCPU larger runner: 8 CPUs, 32 GB RAM, 300 GB SSD.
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


def test_main_exit_status_and_output(capsys):
    assert resources.main(["--cpus", "4", "--ram-mb", "16000", "--disk-mb", "14000", "--docker-ok", "1"]) == 1
    out = capsys.readouterr().out
    assert "CPU check: FAIL" in out
    assert "Runner feasibility: INSUFFICIENT" in out

    assert resources.main(["--cpus", "8", "--ram-mb", "32768", "--disk-mb", "307200", "--docker-ok", "1"]) == 0
    out = capsys.readouterr().out
    assert "Runner feasibility: PASSED" in out
