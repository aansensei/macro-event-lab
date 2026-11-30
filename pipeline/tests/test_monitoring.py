"""Rolling monitoring windows, checked by hand on short series."""

from __future__ import annotations

import csv
import io
import json
import math

from macro_event_lab import monitoring


def point(month, value, actual, lo=None, hi=None):
    return {"period": f"2020-{month:02d}-01", "value": value, "actual": actual, "lo": lo, "hi": hi}


def test_error_windows_use_only_their_own_periods_and_naive_on_the_same_ones():
    points = [point(1, 1.0, 2.0), point(2, 1.0, 4.0), point(3, 5.0, 5.0)]
    naive = {"2020-01-01": 2.0, "2020-02-01": 2.0, "2020-03-01": 1.0}
    first, second = monitoring.error_windows(points, naive, 2)
    # errors 1 and 3, so RMSE sqrt((1 + 9) / 2) and MAE 2; naive errors 0 and 2
    assert first == {"start": "2020-01-01", "end": "2020-02-01", "n": 2,
                     "rmse": round(math.sqrt(5), 4), "mae": 2.0,
                     "naive_rmse": round(math.sqrt(2), 4), "naive_mae": 1.0}
    assert (second["rmse"], second["naive_mae"]) == (round(math.sqrt(4.5), 4), 3.0)


def test_a_missing_naive_period_withholds_naive_errors_and_short_series_give_nothing():
    points = [point(1, 1.0, 2.0), point(2, 1.0, 2.0)]
    row = monitoring.error_windows(points, {"2020-01-01": 2.0}, 2)[0]
    assert row["naive_rmse"] is None and row["naive_mae"] is None and row["rmse"] == 1.0
    assert monitoring.error_windows(points, {}, 3) == []
    assert monitoring.coverage_windows(points, 1) == []


def test_a_later_period_never_changes_an_earlier_window():
    points = [point(m, 1.0, float(m), 0.0, 10.0) for m in range(1, 7)]
    assert monitoring.error_windows(points, {}, 3)[:2] == monitoring.error_windows(
        points[:4], {}, 3)
    assert monitoring.coverage_windows(points, 3)[:2] == monitoring.coverage_windows(points[:4], 3)


def test_coverage_skips_periods_without_an_interval_and_flags_by_the_upper_wilson_end():
    inside = [point(m % 12 + 1, 0.0, 0.0, -1.0, 1.0) for m in range(16)]
    outside = [point(m % 12 + 1, 0.0, 5.0, -1.0, 1.0) for m in range(5)]
    row = monitoring.coverage_windows([point(1, 0.0, 0.0)] + inside + outside[:4], 20)[0]
    # 16 of 20 inside: the Wilson upper end is about 0.919, which still reaches 0.90
    assert (row["coverage_90"], row["flagged"]) == (0.8, False)
    assert (row["mean_width"], row["n"]) == (2.0, 20)
    row = monitoring.coverage_windows(inside[:15] + outside, 20)[0]
    # 15 of 20 inside: the upper end is about 0.888, below 0.90
    assert (row["coverage_90"], row["flagged"]) == (0.75, True)


def test_an_actual_on_the_edge_counts_as_inside():
    points = [point(1, 0.2, -0.5, 0.2 - 0.7, 0.9)]
    assert monitoring.coverage_windows(points, 1)[0]["coverage_90"] == 1.0


def small_arena():
    forecasts = [{"target": "gdp", "period": f"{year}-01-01", "actual": 2.0,
                  "values": {"naive": 1.0, "ridge": 2.0},
                  "intervals": {"ridge": {"level": 0.9, "lo": 1.0, "hi": 3.0}}}
                 for year in range(2000, 2022)]
    forecasts.append({"target": "gdp", "period": "2022-01-01", "actual": None,
                      "values": {"naive": 1.0}, "intervals": {}})
    return {"information_date": "2026-01-01", "forecasts": forecasts,
            "contestants": [{"id": "naive"}, {"id": "ridge"}]}


def test_the_file_lists_each_series_with_its_window_and_writes_matching_csv(tmp_path):
    (tmp_path / "arena.json").write_text(json.dumps(small_arena()), encoding="utf-8")
    payload = monitoring.write_monitoring(tmp_path)
    assert [(s["target"], s["contestant"], s["window"]) for s in payload["series"]] == [
        ("gdp", "naive", 20), ("gdp", "ridge", 20)]
    ridge = payload["series"][1]
    # 22 periods with a known first print give 3 full windows; the unreleased period is left out
    assert len(ridge["errors"]) == 3 and len(ridge["coverage"]) == 3
    assert ridge["errors"][0]["rmse"] == 0.0 and ridge["errors"][0]["naive_rmse"] == 1.0
    assert payload["series"][0]["coverage"] == []
    assert {k: v["status"] for k, v in payload["studies"].items()} == {
        "intervals": "not_run", "ablation": "not_run"}
    assert json.loads((tmp_path / "monitoring.json").read_text(encoding="utf-8")) == payload
    lines = list(csv.DictReader(io.StringIO((tmp_path / "monitoring.csv").read_text("utf-8"))))
    assert len(lines) == 9
    assert [line["flagged"] for line in lines if line["kind"] == "coverage"] == ["false"] * 3
