from __future__ import annotations

import copy
import hashlib
import json
import sys
from datetime import date
from types import SimpleNamespace

import numpy as np
import polars as pl
import pytest

from macro_event_lab.arena import foundation
from macro_event_lab.arena.foundation_export import add_foundations, clean_crps
from macro_event_lab.arena.harness import FORECAST_SCHEMA
from macro_event_lab.arena.targets import add_months


@pytest.fixture
def inputs():
    periods = [add_months(date(2022, 1, 1), i) for i in range(48)]
    targets = pl.DataFrame({"target": ["cpi"] * 48, "period": periods,
        "first_print": [float(i % 5) / 10 for i in range(48)],
        "release_date": [add_months(p, 1).replace(day=10) for p in periods]})
    origins = pl.DataFrame({"target": ["cpi", "cpi"],
        "period": [date(2025, 9, 1), date(2025, 11, 1)],
        "made_on": [date(2025, 9, 11), date(2025, 11, 11)]})
    return targets, origins


def test_contexts_preserve_gaps_and_ignore_future_answers(inputs):
    targets, origins = inputs
    jobs = foundation.context_jobs(targets, origins)
    assert len(jobs) == 2
    assert len(jobs[0]["history"]) == 44
    mutated = targets.with_columns(pl.when(pl.col("release_date") > date(2025, 9, 11))
        .then(pl.lit(999.)).otherwise(pl.col("first_print")).alias("first_print"))
    assert foundation.context_jobs(mutated, origins)[0] == jobs[0]
    missing = targets.filter(pl.col("period") != date(2023, 1, 1))
    gap = foundation.context_jobs(missing, origins)[0]
    assert len(gap["history"]) == len(jobs[0]["history"])
    assert gap["history"][12] is None
    assert gap["context_sha256"] != jobs[0]["context_sha256"]
    assert foundation.context_jobs(targets.head(5), origins) == []


def test_predict_batches_independent_contexts_and_rejects_bad_outputs(inputs):
    jobs = foundation.context_jobs(*inputs)
    rows = foundation.predict_jobs(jobs, lambda batch: [float(len(x)) for x in batch])
    assert [r["value"] for r in rows] == [44, 46]
    assert "history" not in rows[0]
    for predictor in (lambda batch: [], lambda batch: [float("nan")] * len(batch)):
        with pytest.raises(ValueError, match="incomplete or non-finite"):
            foundation.predict_jobs(jobs, predictor)


def test_checkpoint_hash_and_revision_guard(tmp_path):
    spec = foundation.SPECS["chronos2"]
    hashes = {}
    for name in ("config.json", "model.safetensors"):
        (tmp_path / name).write_bytes(b"checkpoint fixture")
        hashes[name] = hashlib.sha256(b"checkpoint fixture").hexdigest()
    manifest = {"model_id": spec["model_id"], "revision": spec["revision"], "sha256": hashes}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    assert foundation.checkpoint_manifest("chronos2", tmp_path) == manifest
    (tmp_path / "config.json").write_text("modified")
    with pytest.raises(ValueError, match="hash"):
        foundation.checkpoint_manifest("chronos2", tmp_path)
    (tmp_path / "manifest.json").write_text(json.dumps(manifest | {"revision": "main"}))
    with pytest.raises(ValueError, match="revision"):
        foundation.checkpoint_manifest("chronos2", tmp_path)


def test_vendor_adapters_use_local_medians_and_no_cross_origin_learning(monkeypatch, tmp_path):
    calls = []

    class Pipeline:
        @classmethod
        def from_pretrained(cls, path, **kwargs):
            calls.append(kwargs)
            return cls()

        def predict_quantiles(self, batch, **kwargs):
            calls.append(kwargs)
            return [np.array([[[0.3]]]) for _ in batch], None

        def compile(self, config):
            calls.append(config)

        def forecast(self, **kwargs):
            calls.append(kwargs)
            return None, np.array([[[99, 1, 2, 3, 4, 0.4, 6, 7, 8, 9]]])

    monkeypatch.setitem(sys.modules, "chronos", SimpleNamespace(Chronos2Pipeline=Pipeline))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(set_num_threads=lambda count: None))
    monkeypatch.setitem(sys.modules, "timesfm", SimpleNamespace(
        TimesFM_2p5_200M_torch=Pipeline, ForecastConfig=lambda **kw: kw))
    monkeypatch.setattr(foundation, "version", lambda pkg:
                        "2.3.2" if pkg == "chronos-forecasting" else "2.0.2")
    assert foundation.load_predictor("chronos2", tmp_path)([np.ones(20)]) == [0.3]
    assert calls[0]["local_files_only"] is True
    assert calls[1]["cross_learning"] is False
    assert calls[1]["quantile_levels"] == [0.5]
    calls.clear()
    assert foundation.load_predictor("timesfm25", tmp_path)([np.ones(20)]) == [0.4]
    assert calls[0]["local_files_only"] is True
    assert calls[1]["infer_is_positive"] is False
    assert calls[1]["normalize_inputs"] is True


def test_run_model_retains_input_provenance_and_smoke_limit(inputs, monkeypatch, tmp_path):
    monkeypatch.setattr(foundation, "checkpoint_manifest", lambda *args: {"sha256": {"x": "a"}})
    monkeypatch.setattr(foundation, "load_predictor",
                        lambda *args: lambda batch: [0.3] * len(batch))
    monkeypatch.setattr(foundation, "version", lambda pkg: "2.3.2")
    result = foundation.run_model("chronos2", tmp_path, *inputs, limit=1)
    assert len(result["rows"]) == 1
    assert result["rows"][0]["period"] == "2025-11-01"
    assert result["point_rule"] == "median"
    assert result["training_cutoff_published"] is False
    for limit in (0, -1):
        with pytest.raises(ValueError, match="positive"):
            foundation.run_model("chronos2", tmp_path, *inputs, limit=limit)


def test_export_has_distinct_clean_window_and_preserves_all_existing_records(inputs):
    targets, origins = inputs
    jobs = foundation.context_jobs(targets, origins)
    forecasts = [{"target": j["target"], "period": j["period"], "made_on": j["made_on"],
                  "actual": 0.1, "values": {"naive": 0.2}, "intervals": {}}
                 for j in jobs]
    payload = {"forecasts": forecasts, "scores": [], "contestants": [], "leakage": []}
    spec = foundation.SPECS["chronos2"]
    result = {"schema_version": 1, "model": "chronos2", "model_id": spec["model_id"],
        "revision": spec["revision"], "package_version": spec["version"],
        "cutoff": spec["cutoff"], "point_rule": "median",
        "rows": foundation.predict_jobs(jobs, lambda batch: [0.3] * len(batch))}
    original = copy.deepcopy(payload)
    augmented = add_foundations(copy.deepcopy(payload), targets, origins, [result])
    scores = {r["window"]: r for r in augmented["scores"]}
    assert scores["all"]["n"] == 2
    assert scores["clean"]["n"] == 1
    assert augmented["leakage"][0]["n_before"] == 1
    assert augmented["leakage"][0]["n_after"] == 1
    for old, new in zip(original["forecasts"], augmented["forecasts"], strict=True):
        assert new["values"]["naive"] == old["values"]["naive"]
        assert new["made_on"] == old["made_on"]
    for changes in ({"revision": "main"}, {"rows": []},
                    {"rows": [result["rows"][0]] * 2},
                    {"rows": [result["rows"][0] | {"context_sha256": "changed"}]}):
        with pytest.raises(ValueError):
            add_foundations(copy.deepcopy(payload), targets, origins, [result | changes])


def test_clean_distribution_score_keeps_pre_cutoff_public_residuals():
    periods = [add_months(date(2020, 1, 1), i) for i in range(41)]
    rows = [{"target": "cpi", "period": p, "contestant": "foundation_a",
             "made_on": p, "value": 0.3, "actual": 0.4,
             "release_date": p, "lo": None, "hi": None} for p in periods]
    frame = pl.DataFrame(rows, schema=FORECAST_SCHEMA, orient="row")
    assert clean_crps(frame, periods[-2]) == {"cpi": (1, 0.0)}
    # An answer published after the scored origin cannot calibrate its distribution.
    rows[0]["release_date"] = add_months(periods[-1], 1)
    unavailable = pl.DataFrame(rows, schema=FORECAST_SCHEMA, orient="row")
    assert clean_crps(unavailable, periods[-2]) == {"cpi": (0, None)}
