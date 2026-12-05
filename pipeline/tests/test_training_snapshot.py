from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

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


def test_exact_publication_cutoff_excludes_later_values_on_the_same_utc_date():
    frame = pl.DataFrame({"value": [1., 2., 999.], "known_from": [
        NOW - timedelta(seconds=1), NOW, NOW + timedelta(seconds=1)]})
    kept = experiment.available_frame(frame, NOW)
    assert kept["value"].to_list() == [1., 2.]
    assert experiment.available_frame(frame, NOW.astimezone(ZoneInfo("America/Chicago"))).equals(
        kept)
    with pytest.raises(ValueError, match="timezone"):
        experiment.available_frame(frame, NOW.replace(tzinfo=None))


@pytest.mark.parametrize("frame", [
    pl.DataFrame({"value": [1.]}),
    pl.DataFrame({"known_from": [datetime(2026, 12, 1)]}),
    pl.DataFrame({"known_from": [None]}, schema={"known_from": pl.Datetime("us", "UTC")}),
])
def test_unknown_or_ambiguous_publication_time_stops_training(frame):
    with pytest.raises(ValueError, match="timestamp"):
        experiment.available_frame(frame, NOW)


def test_snapshot_filters_future_observations_and_surveys_before_constructing_panels(
    panel, monkeypatch,
):
    calls = []
    data = pl.DataFrame({"known_from": [NOW, NOW + timedelta(seconds=1)], "value": [1, 999]})
    monkeypatch.setattr(experiment, "first_print_targets", lambda obs: calls.append(obs) or panel)
    monkeypatch.setattr(experiment, "build_origins", lambda targets, survey:
                        calls.append(survey) or pl.DataFrame(schema=ORIGIN_SCHEMA))
    report = experiment.snapshot(data, data, pl.DataFrame(), now=NOW)
    assert [f["value"].to_list() for f in calls] == [[1], [1]]
    assert report["availability"]["withheld_observation_rows"] == 1
    assert report["availability"]["withheld_survey_rows"] == 1
    assert report["evaluations"][0]["recent_12"]["n"] == 9


def test_forty_public_errors_produce_a_range_and_separate_recent_diagnostics(panel, monkeypatch):
    periods = pl.date_range(date(2023, 1, 1), date(2026, 10, 1), "1mo", eager=True).to_list()
    frame = pl.DataFrame([{"target": "cpi", "period": p, "first_print": float(i),
                           "release_date": p + timedelta(days=35)}
                          for i, p in enumerate(periods)], schema=TARGET_SCHEMA)
    jobs = [{"target": "cpi", "period": p.isoformat(),
             "made_on": (p + timedelta(days=15)).isoformat(), "context_sha256": "a" * 64,
             "inputs": (np.ones((20, 2)), [1.] * 20, [date(2023, 1, 1)] * 20,
                        [date(2023, 1, 1)] * 20, np.ones(2), p + timedelta(days=15))}
            for p in periods]
    monkeypatch.setattr(experiment, "first_print_targets", lambda _: frame)
    monkeypatch.setattr(experiment.boosting, "context_jobs", lambda *args: jobs)
    calendar = pl.DataFrame({"release": ["cpi"], "release_date": [date(2026, 12, 10)],
                             "source": ["https://www.bls.gov/schedule/"]})
    report = experiment.snapshot(pl.DataFrame(), None, calendar, now=NOW, evaluation_size=40)
    point = report["forecasts"][0]
    assert point["lo"] < point["value"] < point["hi"]
    assert point["calibration_n"] == 40 and point["interval_level"] == .9
    assert point["release_sources"] == ["https://www.bls.gov/schedule/"]
    assert report["evaluations"][0]["n"] == 40
    assert report["evaluations"][0]["recent_12"]["n"] == 12


def test_source_change_during_training_prevents_a_saved_result(tmp_path, monkeypatch):
    from types import SimpleNamespace

    silver = tmp_path / "silver"
    silver.mkdir()
    source = silver / "alfred_observations.parquet"
    source.write_bytes(b"initial")
    (silver / "release_calendar.parquet").write_bytes(b"calendar")
    output = tmp_path / "result.json"
    monkeypatch.setattr("sys.argv", ["training", "--out", str(output)])
    monkeypatch.setattr(experiment, "get_paths", lambda: SimpleNamespace(silver=silver))
    monkeypatch.setattr(experiment.pl, "read_parquet", lambda _: pl.DataFrame())

    def mutate(*args, **kwargs):
        source.write_bytes(b"changed")
        return {}

    monkeypatch.setattr(experiment, "snapshot", mutate)
    with pytest.raises(SystemExit, match="Source files changed"):
        experiment.main()
    assert not output.exists()


def test_saved_review_preserves_original_points_and_recomputes_matched_errors_and_ranges():
    import json
    import math
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    original = json.loads((root / "models/lightgbm_release_20261205.json").read_text())
    review = json.loads((root / "models/lightgbm_release_20261205_review.json").read_text())
    assert {r["target"]: r["value"] for r in original["forecasts"]} == {
        r["target"]: r["value"] for r in review["forecasts"]}
    assert review["availability"]["cutoff_utc"] <= review["created_at_utc"]
    for evaluation in review["evaluations"]:
        rows = evaluation["rows"]
        errors = [r["actual"] - r["value"] for r in rows]
        baseline = [r["actual"] - r["naive"] for r in rows]
        assert evaluation["n"] == len(rows) == 40
        assert evaluation["rmse"] == pytest.approx(math.sqrt(sum(e * e for e in errors) / 40))
        assert evaluation["naive_rmse"] == pytest.approx(
            math.sqrt(sum(e * e for e in baseline) / 40))
        point = next(f for f in review["forecasts"] if f["target"] == evaluation["target"])
        width = sorted(abs(e) for e in errors)[math.ceil(41 * .9) - 1]
        assert point["lo"] == pytest.approx(point["value"] - width)
        assert point["hi"] == pytest.approx(point["value"] + width)
        assert point["release_date"] > review["created_at_utc"][:10]
    gdp = next(e for e in review["evaluations"] if e["target"] == "gdp")
    assert any(row["period"].startswith("2020-") for row in gdp["rows"])
    assert gdp["recent_12"]["rmse"] > gdp["recent_12"]["naive_rmse"]
