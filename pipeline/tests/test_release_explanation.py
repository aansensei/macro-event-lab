import hashlib
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from macro_event_lab import release_explanation as explain
from macro_event_lab.arena import boosting

ROOT = Path(__file__).resolve().parents[2]


def test_saved_explanations_bind_to_the_unchanged_record_and_sum_to_every_point():
    path = ROOT / "models/lightgbm_release_20261205_review.json"
    record = json.loads(path.read_text())
    report = json.loads((ROOT / "models/lightgbm_release_20261205_explanations.json").read_text())
    assert report["source_record_sha256"] == explain.record_digest(path)
    assert report["source_record_hash_rule"] == "utf8_bytes_crlf_to_lf"
    assert report["source_record_created_at_utc"] == record["created_at_utc"]
    assert report["information_cutoff_utc"] == record["availability"]["cutoff_utc"]
    assert report["source_sha256"] == record["source_sha256"]
    assert report["recipe_sha256"] == record["recipe_sha256"]
    assert report["explanation_recipe_sha256"] == explain.digest(Path(explain.__file__))
    points = {r["target"]: r for r in record["forecasts"]}
    assert len(report["forecasts"]) == len(points) == 3
    for row in report["forecasts"]:
        original = points[row["target"]]
        assert (row["period"], row["unit"], row["train_rows"]) == (
            original["period"], original["unit"], original["train_rows"])
        assert row["value"] == original["value"]
        assert [f["feature"] for f in row["features"]] == list(explain.feature_names(row["target"]))
        parts = [row["base_value"], *(f["contribution"] for f in row["features"])]
        assert all(math.isfinite(v) for v in parts)
        assert math.fsum(parts) == pytest.approx(row["value"], abs=1e-9)
        assert abs(row["reconstruction_error"]) < 1e-9
        assert row["penalty"] in boosting.PENALTIES
        assert len(row["booster_sha256"]) == 64
        for feature in row["features"]:
            assert feature["input_value"] is None or math.isfinite(feature["input_value"])


def test_provenance_rejects_incomplete_or_changed_inputs_before_fitting(tmp_path):
    with pytest.raises(ValueError, match="Incomplete"):
        explain.verify_inputs({"source_sha256": {"../outside": "x"}}, tmp_path)
    hashes = {}
    for name in explain.SOURCES:
        source = tmp_path / name
        source.write_bytes(b"original")
        hashes[name] = explain.digest(source)
    (tmp_path / "alfred_observations.parquet").write_bytes(b"changed")
    with pytest.raises(ValueError, match="mismatch"):
        explain.verify_inputs({"source_sha256": hashes}, tmp_path)


def test_record_hash_survives_git_line_endings_but_rejects_changed_values(tmp_path):
    path = tmp_path / "record.json"
    path.write_bytes(b'{\r\n  "value": 1.25\r\n}\r\n')
    expected = hashlib.sha256(b'{\n  "value": 1.25\n}\n').hexdigest()
    assert explain.record_digest(path) == expected
    path.write_bytes(b'{\n  "value": 1.25\n}\n')
    assert explain.record_digest(path) == expected
    path.write_bytes(b'{\n  "value": 1.26\n}\n')
    assert explain.record_digest(path) != expected


def test_main_refuses_to_overwrite_an_explanation(tmp_path, monkeypatch):
    path = tmp_path / "explanation.json"
    path.write_text("preserved")
    monkeypatch.setattr("sys.argv", ["explain", "--record", "missing", "--silver", "missing",
                                    "--out", str(path)])
    with pytest.raises(SystemExit, match="dated records"):
        explain.main()
    assert path.read_text() == "preserved"


def test_native_parts_reproduce_the_contestant_and_ignore_future_training_answers():
    pytest.importorskip("lightgbm")
    rng = np.random.default_rng(14)
    x = rng.normal(size=(45, 3))
    x[::4, 1] = np.nan
    y = (2 * x[:, 0] + rng.normal(size=45) * .1).tolist()
    day = date(2026, 12, 5)
    dates = [day - timedelta(days=45-i) for i in range(45)]
    origins = [d - timedelta(days=1) for d in dates]
    dates[-1] = day + timedelta(days=1)
    current = np.array([.5, np.nan, -.1])
    expected = boosting.forecast(x, y, dates, origins, current, day)
    parts = explain.decompose(x, y, dates, origins, current, day, expected)
    assert parts["train_rows"] == 44
    assert parts["base_value"] + sum(parts["contributions"]) == pytest.approx(expected)
    y[-1] = 1e9
    changed = explain.decompose(x, y, dates, origins, current, day, expected)
    assert changed == parts
    with pytest.raises(ValueError, match="does not match"):
        explain.decompose(x, y, dates, origins, current, day, expected + 1)


def test_replay_rejects_an_incomplete_target_set(tmp_path, monkeypatch):
    path = tmp_path / "record.json"
    path.write_text(json.dumps({"availability": {"cutoff_utc": "2026-12-05T00:00:00Z"},
                               "forecasts": []}))
    monkeypatch.setattr(explain, "verify_inputs", lambda *args: None)
    monkeypatch.setattr(explain.pl, "read_parquet", lambda *args: None)
    monkeypatch.setattr(explain, "available_frame", lambda *args: None)
    monkeypatch.setattr(explain, "first_print_targets", lambda *args: None)
    monkeypatch.setattr(explain, "build_origins", lambda *args: None)
    with pytest.raises(ValueError, match="one recorded release forecast"):
        explain.explain_record(path, tmp_path)
