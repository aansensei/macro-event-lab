from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np
import polars as pl
import pytest

from macro_event_lab import config, quality
from macro_event_lab.arena import contestants, export, gasoline
from macro_event_lab.arena.harness import run_walk_forward
from macro_event_lab.arena.targets import add_months, build_origins, first_print_targets
from macro_event_lab.build import build_silver
from macro_event_lab.raw_store import save_raw
from macro_event_lab.sources import fred_daily

SCHEMA = {
    "series_id": pl.String, "observation_date": pl.Date, "value": pl.Float64,
    "realtime_start": pl.Date, "realtime_end": pl.Date,
}


def _weekly_gas_rows(start: date, end: date, seed: int = 11) -> list[tuple]:
    rng = np.random.default_rng(seed)
    rows = []
    day = start
    price = 2.5
    while day <= end:
        price = max(1.0, price * float(1.0 + rng.normal(0.001, 0.015)))
        rows.append(("GASREGW", day, round(price, 3), day, None))
        day += timedelta(days=7)
    return rows


def _monthly_series(series_id: str, levels: list[float], start: date) -> pl.DataFrame:
    rows = []
    for i, level in enumerate(levels):
        period = add_months(start, i)
        published = add_months(period, 1).replace(day=15)
        rows.append((series_id, period, float(level), published, None))
    return pl.DataFrame(rows, schema=SCHEMA, orient="row")


def _quarterly_gdp(n_quarters: int, start: date) -> tuple[pl.DataFrame, pl.DataFrame]:
    rng = np.random.default_rng(19)
    levels = list(1000.0 * np.cumprod(1 + rng.normal(0.005, 0.004, n_quarters)))
    obs_rows = []
    survey_rows = []
    for i, level in enumerate(levels):
        period = add_months(start, 3 * i)
        release = add_months(period, 3).replace(day=28)
        obs_rows.append(("GDPC1", period, float(level), release, None))
        if i >= 1:
            known = datetime(
                add_months(period, 1).year, add_months(period, 1).month, 15, 15, 0, tzinfo=UTC,
            )
            survey_rows.append({
                "survey_year": period.year,
                "survey_quarter": (period.month - 1) // 3 + 1,
                "variable": "gdp", "horizon": 0, "statistic": "median",
                "value": 2.0, "unit": "pct", "known_from": known,
                "known_from_source": "test",
            })
    return pl.DataFrame(obs_rows, schema=SCHEMA, orient="row"), pl.DataFrame(survey_rows)


def _arena_panel(n_months: int = 40) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    rng = np.random.default_rng(23)
    start = date(2005, 1, 1)
    frames = [
        _monthly_series(
            "CPIAUCSL", list(100.0 * np.cumprod(1 + rng.normal(0.002, 0.003, n_months))), start,
        ),
        _monthly_series(
            "PAYEMS", list(130000.0 + np.cumsum(rng.normal(150.0, 50.0, n_months))), start,
        ),
        _monthly_series("UNRATE", list(5.0 + np.cumsum(rng.normal(0.0, 0.1, n_months))), start),
    ]
    for name in ("INDPRO", "PCEC96", "RRSFS", "HOUST"):
        frames.append(
            _monthly_series(
                name, list(100.0 * np.cumprod(1 + rng.normal(0.002, 0.005, n_months))), start,
            )
        )
    gdp_obs, survey = _quarterly_gdp(32, date(2001, 1, 1))
    frames.append(gdp_obs)
    base_obs = pl.concat(frames)
    gas_obs = pl.DataFrame(
        _weekly_gas_rows(date(1999, 1, 4), add_months(start, n_months + 2)),
        schema=SCHEMA, orient="row",
    )
    return base_obs, pl.concat([base_obs, gas_obs]), survey


def test_early_gas_surprise_excludes_weeks_on_or_after_forecast_date() -> None:
    period = date(2026, 11, 1)
    made_on = date(2026, 11, 11)
    rows = []
    # Six prior years give a known 0 percent usual November change.
    for year in range(2020, 2026):
        rows.append(("GASREGW", date(year, 10, 5), 3.0, date(year, 10, 5), None))
        rows.append(("GASREGW", date(year, 11, 2), 3.0, date(year, 11, 2), None))
    rows.extend([
        ("GASREGW", date(2026, 10, 5), 4.0, date(2026, 10, 5), None),
        ("GASREGW", date(2026, 11, 2), 4.2, date(2026, 11, 2), None),
        ("GASREGW", date(2026, 11, 9), 4.6, date(2026, 11, 9), None),
        # Dated on made_on: public the next day, so it must not enter.
        ("GASREGW", date(2026, 11, 11), 9.0, date(2026, 11, 11), None),
        # Dated after made_on: late week, must not enter.
        ("GASREGW", date(2026, 11, 16), 12.0, date(2026, 11, 16), None),
        # Future revision of an earlier week: must not enter.
        ("GASREGW", date(2026, 11, 2), 99.0, date(2026, 11, 12), None),
    ])
    observations = pl.DataFrame(rows, schema=SCHEMA, orient="row")
    origins = pl.DataFrame({"period": [period], "made_on": [made_on]})
    features = {period: np.array([1.0, 2.0])}

    extended = gasoline.extend_features(observations, origins, features)
    expected = 100.0 * (((4.2 + 4.6) / 2.0) / 4.0 - 1.0)
    assert extended[period][-1] == pytest.approx(expected)
    np.testing.assert_equal(features[period], [1.0, 2.0])

    # Mutating weeks on or after made_on leaves the feature identical.
    mutated_rows = [
        (s, d, 999.0 if d >= made_on else v, rs, re) for s, d, v, rs, re in rows
    ]
    mutated = pl.DataFrame(mutated_rows, schema=SCHEMA, orient="row")
    np.testing.assert_equal(
        gasoline.extend_features(mutated, origins, features)[period], extended[period],
    )

    # Fewer than five earlier years yields NaN.
    short = observations.filter(pl.col("observation_date") >= date(2023, 1, 1))
    assert np.isnan(gasoline.extend_features(short, origins, features)[period][-1])


def test_no_forecast_without_current_surprise_and_missing_training_rows_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    day = date(2026, 11, 11)
    x = np.array([[1.0, 0.5], [2.0, np.nan], [3.0, -0.4]])
    called = []

    def fit(train_x, y, releases, made_on, current, now):
        called.append((train_x.copy(), y, releases, made_on, current, now))
        return 0.15

    monkeypatch.setattr(contestants, "ridge_forecast", fit)
    args = (x, [0.1, 0.2, 0.3], [day] * 3, [day] * 3)
    assert gasoline.forecast(*args, np.array([4.0, np.nan]), day) is None
    assert not called
    assert gasoline.forecast(*args, np.array([4.0, -1.2]), day) == 0.15
    np.testing.assert_equal(called[0][0], [[1.0, 0.5], [3.0, -0.4]])
    assert called[0][1] == [0.1, 0.3]


def test_gas_ridge_is_cpi_only_cutoff_safe_and_leaves_existing_contestants_unchanged() -> None:
    base_obs, with_gas, survey = _arena_panel(40)
    info_date = date(2008, 6, 10)

    base_targets = first_print_targets(base_obs)
    base_origins = build_origins(base_targets, survey)
    base_wf = run_walk_forward(base_obs, survey, base_targets, base_origins)

    gas_targets = first_print_targets(with_gas)
    gas_origins = build_origins(gas_targets, survey)
    gas_wf = run_walk_forward(with_gas, survey, gas_targets, gas_origins)

    cpi_gas = gas_wf.filter((pl.col("target") == "cpi") & (pl.col("contestant") == "gas_ridge"))
    assert cpi_gas.height > 0
    assert gas_wf.filter(
        (pl.col("target").is_in(["payrolls", "gdp"])) & (pl.col("contestant") == "gas_ridge")
    ).is_empty()

    # Every existing contestant gives the exact same numbers as before.
    existing_with_gas = gas_wf.filter(pl.col("contestant") != "gas_ridge")
    assert existing_with_gas.equals(base_wf)

    # Changing a weekly gasoline price after a forecast date leaves that forecast identical.
    last_cpi = cpi_gas.sort("period").row(-1, named=True)
    cutoff = last_cpi["made_on"]
    later_gas = with_gas.with_columns(
        pl.when((pl.col("series_id") == "GASREGW") & (pl.col("observation_date") >= cutoff))
        .then(pl.lit(999.0))
        .otherwise(pl.col("value"))
        .alias("value")
    )
    mutated_wf = run_walk_forward(
        later_gas, survey, first_print_targets(later_gas), build_origins(gas_targets, survey),
    )
    mutated_point = mutated_wf.filter(
        (pl.col("target") == "cpi")
        & (pl.col("contestant") == "gas_ridge")
        & (pl.col("period") == last_cpi["period"])
    ).row(0, named=True)["value"]
    assert mutated_point == pytest.approx(last_cpi["value"])

    # Arena export lists gas_ridge with its label and family, only for CPI in live and scores.
    payload = export.build_arena(with_gas, survey, info_date)
    roster = {c["id"]: c for c in payload["contestants"]}
    assert roster["gas_ridge"]["label"] == "Ridge with gasoline"
    assert roster["gas_ridge"]["kind"] == "classical"
    live_by_target = {row["target"]: row["values"] for row in payload["live"]}
    assert "gas_ridge" in live_by_target["cpi"]
    assert "gas_ridge" not in live_by_target["payrolls"]
    assert "gas_ridge" not in live_by_target["gdp"]


def test_gasregw_builds_into_silver_and_passes_missing_observations_check(tmp_path: Path) -> None:
    assert "GASREGW" in config.GASOLINE_SERIES
    paths = config.Paths(tmp_path)
    payload = {
        "count": 3,
        "observations": [
            {"date": "2026-10-26", "value": "4.269"},
            {"date": "2026-11-02", "value": "4.153"},
            {"date": "2026-11-09", "value": "3.995"},
        ],
    }
    save_raw(
        paths.raw,
        fred_daily.KIND,
        "https://api.stlouisfed.org/fred/series/observations",
        {"series_id": "GASREGW", "offset": 0},
        json.dumps(payload).encode("utf-8"),
        meta={"series_id": "GASREGW", "offset": 0},
    )
    counts = build_silver(paths)
    assert counts["alfred_observations"] == 3
    silver = pl.read_parquet(paths.silver / "alfred_observations.parquet")
    assert silver["series_id"].to_list() == ["GASREGW"] * 3

    with duckdb.connect() as con:
        con.register("alfred_observations", silver)
        checks = [c for c in quality.CHECKS if c.name == "missing_observations"]
        results = quality.run_checks(con, checks=checks, anomalies=[])
        assert results[0].status == "PASS"
