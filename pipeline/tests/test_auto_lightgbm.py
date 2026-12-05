import json
from datetime import UTC, date, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from macro_event_lab import auto_lightgbm as auto
from macro_event_lab import ledger
from macro_event_lab.arena import boosting
from macro_event_lab.arena.targets import ORIGIN_SCHEMA, TARGET_SCHEMA, add_months

pytest.importorskip("lightgbm")
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
STATUS = {"information_date": "2026-12-05", "sources": [
    {"id": "alfred", "is_fresh": True}, {"id": "spf", "is_fresh": True}]}


@pytest.fixture(scope="module")
def native_fit():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(81, 9))
    y = (x[:, 0] * 2 - x[:, 3] + .1 * rng.normal(size=81)).tolist()
    releases = [add_months(date(2010, 2, 1), i) for i in range(80)] + [date(2027, 1, 1)]
    origins = [d - timedelta(days=20) for d in releases]
    current = x[7].copy()
    current[2] = np.nan
    fitted = auto.fit_saved(x, y, releases, origins, current, NOW.date())
    expected = boosting.forecast(x, y, releases, origins, current, NOW.date())
    assert fitted["value"] == pytest.approx(expected, abs=1e-12)
    assert fitted["train_rows"] == 80  # The unpublished answer is not fitted.
    assert sum(fitted["contributions"]) + fitted["base_value"] == pytest.approx(expected)
    assert fitted["current_input"][2] is None
    return fitted, x, y, releases, origins, current


@pytest.fixture
def staged(tmp_path, monkeypatch, native_fit):
    fitted, x, y, releases, origins, current = native_fit
    silver = tmp_path / "silver"
    silver.mkdir()
    for name in auto.SOURCES:
        pl.DataFrame().write_parquet(silver / name)
    periods = [add_months(date(2020, 1, 1), i) for i in range(40)] + [date(2026, 10, 1)]
    targets = pl.DataFrame([{"target": "cpi", "period": p, "first_print": float(i),
                             "release_date": p + timedelta(days=40)}
                            for i, p in enumerate(periods)], schema=TARGET_SCHEMA)
    monkeypatch.setattr(auto, "first_print_targets", lambda _: targets)
    monkeypatch.setattr(auto, "build_origins", lambda *args: pl.DataFrame(schema=ORIGIN_SCHEMA))
    monkeypatch.setattr(auto, "next_first_print",
                        lambda *args: (date(2026, 12, 10), NOW))
    monkeypatch.setattr(auto, "training_panel",
                        lambda *args: ({}, x, y, releases, origins))
    monkeypatch.setattr(auto, "target_features",
                        lambda obs, targets, live, target: {live["period"][0]: current})
    monkeypatch.setattr(auto, "fit_saved", lambda *args: fitted.copy())
    monkeypatch.setattr(auto.boosting, "forecast", lambda *args: 0.)
    monkeypatch.setattr(auto.boosting, "context_jobs", lambda *args: [
        {"target": "cpi", "period": str(p), "made_on": str(p - timedelta(days=1)),
         "context_sha256": "a" * 64, "inputs": ()} for p in periods[:-1]])
    return tmp_path, silver


def run(staged, **kwargs):
    root, silver = staged
    return auto.run(root, silver, STATUS, now=NOW, clock=lambda: NOW + timedelta(minutes=2),
                    **kwargs)


def test_new_cycle_saves_reproducible_trees_and_explanation_once(staged, monkeypatch):
    root, _ = staged
    first = run(staged)
    saved = first["records"][0]
    point = saved["forecasts"][0]
    assert point["period"] == "2026-11-01"
    assert point["calibration_n"] == 40
    assert point["lo"] == pytest.approx(point["value"] - 36.)
    assert point["hi"] == pytest.approx(point["value"] + 36.)
    path = root / saved["source_record"]
    artifact = path.read_bytes()
    ledger_path = root / "ledger/forecast_ledger.jsonl"
    original_ledger = ledger_path.read_bytes()
    assert ledger.verify_ledger(ledger.read_ledger(ledger_path)) == []
    row = ledger.read_ledger(ledger_path)[0]
    assert row["recorded_at_utc"] == "2026-12-05T12:02:00Z"
    assert row["as_of"] == "2026-12-05"
    assert json.loads(artifact)["availability"]["cutoff_utc"] == "2026-12-05T12:00:00Z"
    monkeypatch.setattr(auto, "fit_saved", lambda *args: pytest.fail("Existing period refitted"))
    second = run(staged)
    assert second["states"][1]["status"] == "preserved"  # TARGETS order: GDP, CPI, payrolls.
    assert ledger_path.read_bytes() == original_ledger
    assert path.read_bytes() == artifact
    assert second["records"] == first["records"]


@pytest.mark.parametrize("field", ["booster_text", "contribution", "ledger", "feature", "input"])
def test_corrupt_saved_trees_explanation_or_ledger_cannot_be_exported(staged, field):
    root, _ = staged
    result = run(staged)
    path = root / result["records"][0]["source_record"]
    record = json.loads(path.read_text())
    rows = ledger.read_ledger(root / "ledger/forecast_ledger.jsonl")
    if field == "booster_text":
        record["booster_text"] += "changed"
    elif field == "contribution":
        record["forecast"]["features"][0]["contribution"] += 100
    elif field == "feature":
        record["forecast"]["features"][0]["feature"] = "wrong"
    elif field == "input":
        record["forecast"]["features"][0]["input_value"] = 999.
    else:
        rows[0]["point_forecast"] += 1
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        auto.archive_export(root, rows)


def test_an_existing_manual_point_is_preserved_without_fitting(staged, monkeypatch):
    root, _ = staged
    fields = [{"target": "cpi", "reference_period": "2026-11-01", "model_id": "lightgbm",
               "point_forecast": .136, "as_of": "2026-12-04",
               "recorded_at_utc": "2026-12-04T20:00:00Z"}]
    path = root / "ledger/forecast_ledger.jsonl"
    ledger.append_rows(path, ledger.build_rows(fields, ledger.GENESIS_HASH, 0))
    previous = path.read_bytes()
    monkeypatch.setattr(auto, "fit_saved", lambda *args: pytest.fail("Manual forecast replaced"))
    result = run(staged)
    assert result["records"] == []
    assert path.read_bytes() == previous


@pytest.mark.parametrize("schedule", [None, (NOW.date(), NOW)])
def test_unknown_or_arrived_release_withholds_fit(staged, monkeypatch, schedule):
    monkeypatch.setattr(auto, "next_first_print", lambda *args: schedule)
    monkeypatch.setattr(auto, "fit_saved", lambda *args: pytest.fail("Unscheduled model fitted"))
    assert run(staged)["records"] == []


@pytest.mark.parametrize("change", ["source", "late", "clock"])
def test_changed_sources_or_late_recording_save_nothing(staged, change):
    root, silver = staged

    def clock():
        if change == "source":
            (silver / auto.SOURCES[0]).write_bytes(b"changed")
        if change == "late":
            return NOW + timedelta(days=5)
        if change == "clock":
            return NOW - timedelta(seconds=1)
        return NOW

    with pytest.raises(ValueError):
        auto.run(root, silver, STATUS, now=NOW, clock=clock)
    assert not (root / "ledger/forecast_ledger.jsonl").exists()
    assert not list((root / "models/auto_lightgbm").glob("*.json"))


@pytest.mark.parametrize("status", [{}, STATUS | {"information_date": "2026-12-04"},
                                   STATUS | {"sources": [{"id": "alfred", "is_fresh": False}]}])
def test_stale_status_fails_closed_without_reading_training_data(tmp_path, status):
    result = auto.run(tmp_path, tmp_path / "absent", status, now=NOW)
    assert {s["status"] for s in result["states"]} == {"withheld"}
    assert result["records"] == []


def test_short_calibration_never_issues_a_range(staged, monkeypatch):
    monkeypatch.setattr(auto.boosting, "context_jobs", lambda *args: [])
    point = run(staged)["records"][0]["forecasts"][0]
    assert point["lo"] is None and point["hi"] is None
    assert point["calibration_n"] == 0


def test_orphan_archive_stops_before_any_fit(staged):
    root, _ = staged
    run(staged)
    with pytest.raises(ValueError, match="ledger entry"):
        auto.archive_export(root, [])


def test_naive_clock_rejected(tmp_path):
    with pytest.raises(ValueError, match="timezone-aware"):
        auto.run(tmp_path, tmp_path, STATUS, now=NOW.replace(tzinfo=None))
