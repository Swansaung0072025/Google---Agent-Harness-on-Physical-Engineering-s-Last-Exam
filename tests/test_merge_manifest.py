"""Tests for the manifest merge that the import step runs."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_merge_module():
    path = ROOT / "scripts" / "merge_manifest.py"
    spec = importlib.util.spec_from_file_location("merge_manifest", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


merge_manifest = _load_merge_module()


def _manifest(tree="tree-a", dev_set="dev-a", tasks=None, created="2026-12-29T00:00:00Z"):
    return {
        "format": 1,
        "dev_set": dev_set,
        "created": created,
        "harness": {"name": "h", "model_api": "m", "tree": tree, "files": {"serve.py": "blob"}},
        "tasks": tasks or {},
    }


def _task(name, tree="tree-a", blob="blob-1"):
    return {
        "run": "run-name",
        "trial": f"{name}__a1B2",
        "ended": "ok",
        "reward": 0.5,
        "tree": tree,
        "final_message": "fm-blob",
        "files": {f"app/{name}.txt": blob},
    }


def _setup(tmp_path, folders):
    (tmp_path / "artifacts").mkdir()
    for name in folders:
        (tmp_path / "artifacts" / name).mkdir()
    return tmp_path


def _write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def _read(entry):
    return json.loads((entry / "artifacts" / "manifest.json").read_text(encoding="utf-8"))


def test_first_run_writes_header_and_entry(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design"])
    source = _write(tmp_path / "run1.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design")}))

    assert merge_manifest.merge(entry, "111", source, ["roof-deck-design"]) == 0

    written = _read(entry)
    assert written["format"] == 1
    assert written["dev_set"] == "dev-a"
    assert written["harness"]["tree"] == "tree-a"
    assert list(written["tasks"]) == ["roof-deck-design"]
    out = capsys.readouterr().out
    assert "manifest: roof-deck-design merged from run 111" in out
    assert "manifest.json: 1 task(s) recorded" in out


def test_second_run_merges_its_own_tasks(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design", "pump-shed"])
    first = _write(tmp_path / "run1.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design")}))
    second = _write(
        tmp_path / "run2.json",
        _manifest(tasks={"pump-shed": _task("pump-shed")}, created="2026-12-29T01:00:00Z"),
    )

    assert merge_manifest.merge(entry, "111", first, ["roof-deck-design"]) == 0
    assert merge_manifest.merge(entry, "222", second, ["pump-shed"]) == 0

    written = _read(entry)
    assert sorted(written["tasks"]) == ["pump-shed", "roof-deck-design"]
    assert written["tasks"]["pump-shed"]["files"] == {"app/pump-shed.txt": "blob-1"}
    assert written["tasks"]["roof-deck-design"]["trial"] == "roof-deck-design__a1B2"
    assert written["created"] == "2026-12-29T01:00:00Z"
    out = capsys.readouterr().out
    assert "manifest: pump-shed merged from run 222" in out
    assert "manifest.json: 2 task(s) recorded" in out


def test_identical_entry_is_kept(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design"])
    source = _write(tmp_path / "run1.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design")}))

    assert merge_manifest.merge(entry, "111", source, ["roof-deck-design"]) == 0
    before = (entry / "artifacts" / "manifest.json").read_text(encoding="utf-8")
    capsys.readouterr()

    assert merge_manifest.merge(entry, "333", source, ["roof-deck-design"]) == 0

    assert (entry / "artifacts" / "manifest.json").read_text(encoding="utf-8") == before
    out = capsys.readouterr().out
    assert "manifest: roof-deck-design already recorded and identical, kept" in out
    assert "manifest.json: unchanged (1 task(s) recorded)" in out


def test_conflicting_entry_is_refused_and_file_unchanged(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design"])
    first = _write(tmp_path / "run1.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design", blob="blob-1")}))
    second = _write(tmp_path / "run2.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design", blob="blob-2")}))

    assert merge_manifest.merge(entry, "111", first, ["roof-deck-design"]) == 0
    before = (entry / "artifacts" / "manifest.json").read_text(encoding="utf-8")
    capsys.readouterr()

    assert merge_manifest.merge(entry, "222", second, ["roof-deck-design"]) == 1

    assert (entry / "artifacts" / "manifest.json").read_text(encoding="utf-8") == before
    out = capsys.readouterr().out
    assert "ERROR: manifest: tasks.roof-deck-design is recorded and the entry from run 222 differs" in out


def test_copied_task_without_entry_is_refused(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design"])
    source = _write(tmp_path / "run1.json", _manifest(tasks={}))

    assert merge_manifest.merge(entry, "111", source, ["roof-deck-design"]) == 1

    assert not (entry / "artifacts" / "manifest.json").exists()
    out = capsys.readouterr().out
    assert "ERROR: run 111 copied artifacts/roof-deck-design without a tasks.roof-deck-design entry" in out
    assert "Refusing a run whose manifest does not cover its own artifacts." in out


def test_harness_tree_mismatch_is_refused(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design", "pump-shed"])
    first = _write(tmp_path / "run1.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design")}))
    other = _write(
        tmp_path / "run2.json",
        _manifest(tree="tree-b", tasks={"pump-shed": _task("pump-shed", tree="tree-b")}),
    )

    assert merge_manifest.merge(entry, "111", first, ["roof-deck-design"]) == 0
    capsys.readouterr()

    assert merge_manifest.merge(entry, "222", other, ["pump-shed"]) == 1

    out = capsys.readouterr().out
    assert "ERROR: harness.tree differs: kept tree-a, run 222 has tree-b" in out
    assert "pump-shed" not in _read(entry)["tasks"]


def test_dev_set_mismatch_is_refused(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design", "pump-shed"])
    first = _write(tmp_path / "run1.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design")}))
    other = _write(
        tmp_path / "run2.json",
        _manifest(dev_set="dev-b", tasks={"pump-shed": _task("pump-shed")}),
    )

    assert merge_manifest.merge(entry, "111", first, ["roof-deck-design"]) == 0
    capsys.readouterr()

    assert merge_manifest.merge(entry, "222", other, ["pump-shed"]) == 1

    out = capsys.readouterr().out
    assert "ERROR: dev_set differs: kept 'dev-a', run 222 has 'dev-b'" in out
    assert "pump-shed" not in _read(entry)["tasks"]


def test_task_tree_mismatch_is_refused(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design"])
    source = _write(
        tmp_path / "run1.json",
        _manifest(tree="tree-a", tasks={"roof-deck-design": _task("roof-deck-design", tree="tree-b")}),
    )

    assert merge_manifest.merge(entry, "111", source, ["roof-deck-design"]) == 1

    out = capsys.readouterr().out
    assert "ERROR: tasks.roof-deck-design.tree tree-b does not match run 111 harness.tree tree-a" in out
    assert not (entry / "artifacts" / "manifest.json").exists()


def test_folder_without_entry_warns(tmp_path, capsys):
    entry = _setup(tmp_path, ["roof-deck-design", "pump-shed"])
    source = _write(tmp_path / "run1.json", _manifest(tasks={"roof-deck-design": _task("roof-deck-design")}))

    assert merge_manifest.merge(entry, "111", source, ["roof-deck-design"]) == 0

    out = capsys.readouterr().out
    assert "warning: no manifest entry yet for: pump-shed" in out
