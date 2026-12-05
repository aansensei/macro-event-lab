from datetime import UTC, date, datetime, timedelta

import numpy as np
import polars as pl
import pytest

from macro_event_lab import training_snapshot as experiment
from macro_event_lab.arena.targets import ORIGIN_SCHEMA, TARGET_SCHEMA

NOW = datetime(2026, 12, 5, 2, 30, tzinfo=UTC)


@pytest.fixture
def panel(monkeypatch):
    periods = [date(2026, m, 1) for m in range(1, 11)]
    targets = pl.DataFrame([{"target": "cpi", "period": p, "first_print": float(i),
                             "release_date": p + timedelta(days=35)}
                            for i, p in enumerate(periods)], schema=TARGET_SCHEMA)
    origins = pl.DataFrame([{"target": "cpi", "period": p,
                             "made_on": p - timedelta(days=1)} for p in periods],
                           schema=ORIGIN_SCHEMA)
    x = np.arange(40).reshape(20, 2)
    releases = [date(2026, 1, 1)] * 20
    jobs = [{"target": "cpi", "period": p.isoformat(),
             "made_on": (p + timedelta(days=15)).isoformat(),
             "context_sha256": "a" * 64,
             "inputs": (x, [1.] * 20, releases, releases, np.ones(2), p + timedelta(days=15))}
            for p in periods]
    monkeypatch.setattr(experiment, "TARGETS", {"cpi": ("", "Inflation", "% m/m", "monthly")})
    monkeypatch.setattr(experiment, "first_print_targets", lambda _: targets)
    monkeypatch.setattr(experiment, "build_origins", lambda *args: origins)
    monkeypatch.setattr(experiment.boosting, "context_jobs", lambda *args: jobs)
    monkeypatch.setattr(experiment.boosting, "version", lambda _: "4.6.0")
    monkeypatch.setattr(experiment.boosting, "forecast", lambda *args: 0.25)
    monkeypatch.setattr(experiment, "training_panel",
                        lambda *args: ({}, x, [1.] * 20, releases, releases))
    monkeypatch.setattr(experiment, "target_features",
                        lambda obs, targets, origins, target: {origins["period"][0]: np.ones(2)})
    monkeypatch.setattr(experiment, "next_first_print",
                        lambda *args: (date(2026, 12, 10), NOW))
    return targets


def test_replay_scores_identical_periods_and_preserves_real_recording_time(panel):
    result = experiment.snapshot(pl.DataFrame(), None, pl.DataFrame(), now=NOW, evaluation_size=4)
    row = result["evaluations"][0]
    assert row["n"] == 4
    assert row["rmse"] == pytest.approx(np.sqrt(np.mean((np.arange(6, 10) - .25) ** 2)))
    assert row["naive_rmse"] == 1.
    point = result["forecasts"][0]
    assert point["period"] == "2026-11-01"
    assert point["recorded_at_utc"] == "2026-12-05T02:30:00Z"
    assert point["release_date"] == "2026-12-10"
    assert point["lo"] is None and point["hi"] is None
    assert point["train_rows"] == 20


def test_release_day_and_stale_targets_cannot_be_new_predictions(panel, monkeypatch):
    monkeypatch.setattr(experiment, "next_first_print", lambda *args: (NOW.date(), NOW))
    result = experiment.snapshot(pl.DataFrame(), None, pl.DataFrame(), now=NOW)
    assert result["forecasts"] == []
    assert "arrived" in result["skipped"][0]["reason"]
    monkeypatch.setattr(experiment, "first_print_targets", lambda _: panel.head(1))
    monkeypatch.setattr(experiment.boosting, "context_jobs", lambda *args: [])
    result = experiment.snapshot(pl.DataFrame(), None, pl.DataFrame(), now=NOW)
    assert result["forecasts"] == []
    assert "stale" in result["skipped"][0]["reason"]


def test_unknown_schedule_is_explicit_and_not_a_confirmed_release(panel, monkeypatch):
    monkeypatch.setattr(experiment, "next_first_print", lambda *args: None)
    result = experiment.snapshot(pl.DataFrame(), None, pl.DataFrame(), now=NOW)
    assert result["forecasts"][0]["release_date"] is None
    assert result["forecasts"][0]["schedule_confirmed"] is False


@pytest.mark.parametrize("clock,size", [(NOW.replace(tzinfo=None), 12), (NOW, 3)])
def test_invalid_recording_context_is_rejected(clock, size):
    with pytest.raises(ValueError, match="timezone-aware"):
        experiment.snapshot(pl.DataFrame(), None, pl.DataFrame(), now=clock, evaluation_size=size)


def test_wrong_library_version_is_rejected(panel, monkeypatch):
    monkeypatch.setattr(experiment.boosting, "version", lambda _: "0.0.0")
    with pytest.raises(ValueError, match="pinned"):
        experiment.snapshot(pl.DataFrame(), None, pl.DataFrame(), now=NOW)


def test_main_refuses_to_overwrite_a_recorded_experiment(tmp_path, monkeypatch):
    path = tmp_path / "record.json"
    path.write_text("preserved")
    monkeypatch.setattr("sys.argv", ["training", "--out", str(path)])
    with pytest.raises(SystemExit, match="immutable"):
        experiment.main()
    assert path.read_text() == "preserved"
