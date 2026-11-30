"""The run manifest: stable hashes, constants from the code and nothing private."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime

import polars as pl

from macro_event_lab import nowcast, run_manifest


def silver(path, order):
    path.mkdir(exist_ok=True)
    frame = pl.DataFrame({"b": [2.0, 1.0], "a": ["y", "x"]})
    frame[order].write_parquet(path / "alfred_observations.parquet")
    return path


def build(path, moment=datetime(2026, 1, 1, tzinfo=UTC), environ=None):
    arena = {"scores": [{"target": "gdp", "rmse": 1.5}]}
    return run_manifest.build_manifest(path, arena, "2026-01-01", moment, environ or {})


def test_the_same_inputs_give_the_same_hashes_in_any_row_order(tmp_path):
    a = build(silver(tmp_path / "one", [0, 1]))
    b = build(silver(tmp_path / "two", [1, 0]), datetime(2027, 5, 5, tzinfo=UTC))
    assert a["inputs"] == b["inputs"] and a["scores"] == b["scores"]
    assert a["inputs"][0]["rows"] == 2 and re.fullmatch(r"[0-9a-f]{64}", a["inputs"][0]["sha256"])
    assert a["built_at_utc"] == "2026-01-01T00:00:00Z" != b["built_at_utc"]


def test_a_changed_value_name_or_score_changes_its_hash():
    one = run_manifest.table_hash(pl.DataFrame({"a": [1]}))
    assert one != run_manifest.table_hash(pl.DataFrame({"a": [2]}))
    assert one != run_manifest.table_hash(pl.DataFrame({"c": [1]}))
    assert run_manifest.score_hash([{"x": 1}]) != run_manifest.score_hash([{"x": 2}])


def test_constants_come_from_the_code(monkeypatch):
    monkeypatch.setattr(nowcast, "INNER", 99)
    constants = run_manifest.model_constants()
    assert constants["inner_walk_forward_steps"] == 99
    assert constants["tree_penalties"] == [0.1, 1.0, 10.0, 100.0]
    assert constants["monitoring_windows"] == {"gdp": 20, "cpi": 36, "payrolls": 36}


def test_the_commit_is_kept_only_when_it_is_a_full_hash():
    assert run_manifest.source_commit({"GITHUB_SHA": "a" * 40}) == "a" * 40
    assert run_manifest.source_commit({"GITHUB_SHA": "main"}) is None
    assert run_manifest.source_commit({}) is None


def test_the_file_holds_no_local_path_user_name_or_key(tmp_path, monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "not-a-real-key-123456")
    path = silver(tmp_path / "silver", [0, 1])
    text = json.dumps(build(path, environ={"FRED_API_KEY": "secret-value"}))
    assert str(tmp_path) not in text and tmp_path.name not in text
    assert "secret-value" not in text and "not-a-real-key" not in text
    assert not re.search(r"[A-Za-z]:\\\\|/home/|/Users/", text)


def test_the_manifest_is_written_beside_the_arena_file(tmp_path):
    (tmp_path / "arena.json").write_text(json.dumps({"scores": []}), encoding="utf-8")
    payload = run_manifest.write_manifest(tmp_path, tmp_path, "2026-01-01")
    assert json.loads((tmp_path / "run_manifest.json").read_text(encoding="utf-8")) == payload
    assert payload["inputs"] == [] and payload["scores"]["rows"] == 0
