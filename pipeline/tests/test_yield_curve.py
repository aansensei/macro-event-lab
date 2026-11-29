from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from macro_event_lab.arena import contestants, yield_curve

DAY = date(2026, 11, 20)
SCHEMA = {"series_id": pl.String, "observation_date": pl.Date, "value": pl.Float64,
          "realtime_start": pl.Date, "realtime_end": pl.Date}


def test_spread_requires_a_common_day_before_the_origin_and_ignores_future_revisions():
    rows = [("DGS2", DAY - timedelta(days=1), 4.0, DAY - timedelta(days=1), None),
            ("DGS10", DAY - timedelta(days=1), 4.5, DAY - timedelta(days=1), None),
            ("DGS2", DAY, 1.0, DAY, None), ("DGS10", DAY, 9.0, DAY, None),
            ("DGS10", DAY - timedelta(days=1), 999.0, DAY + timedelta(days=1), None)]
    observations = pl.DataFrame(rows, schema=SCHEMA, orient="row")
    period = date(2026, 12, 1)
    origins = pl.DataFrame({"period": [period], "made_on": [DAY]})
    features = {period: np.array([1.0, 2.0])}
    result = yield_curve.extend_features(observations, origins, features)
    np.testing.assert_equal(result[period], [1, 2, 0.5])
    np.testing.assert_equal(features[period], [1, 2])
    without_future = observations.filter(pl.col("realtime_start") < DAY)
    np.testing.assert_equal(yield_curve.extend_features(without_future, origins, features)[period],
                            result[period])
    missing = observations.filter(pl.col("series_id") == "DGS2")
    assert np.isnan(yield_curve.extend_features(missing, origins, features)[period][-1])
    assert yield_curve.extend_features(observations, origins, {}) == {}


def test_no_forecast_without_a_current_spread_and_missing_training_spreads_are_removed(monkeypatch):
    x = np.array([[1.0, 0.5], [2.0, np.nan], [3.0, -0.1]])
    called = []

    def fit(train_x, y, releases, made_on, current, now):
        called.append((train_x.copy(), y, releases, made_on, current, now))
        return 42.0

    monkeypatch.setattr(contestants, "ridge_forecast", fit)
    args = (x, [1., 2., 3.], [DAY] * 3, [DAY] * 3)
    assert yield_curve.forecast(*args, np.array([4., np.nan]), DAY) is None
    assert not called
    assert yield_curve.forecast(*args, np.array([4., 0.2]), DAY) == 42
    np.testing.assert_equal(called[0][0], [[1, 0.5], [3, -0.1]])
    assert called[0][1] == [1, 3]


def test_real_ridge_with_yields_is_finite_and_cannot_train_on_unreleased_answers():
    rng = np.random.default_rng(9)
    x = rng.normal(size=(40, 3))
    y = (x @ [0.5, -0.3, 0.8]).tolist()
    releases = [DAY - timedelta(days=40-i) for i in range(40)]
    origins = [d - timedelta(days=1) for d in releases]
    point = yield_curve.forecast(x, y, releases, origins, np.array([1., 2., 0.3]), DAY)
    assert point is not None and np.isfinite(point)
    assert yield_curve.forecast(x, y, [DAY + timedelta(days=1)] * 40,
                                origins, np.ones(3), DAY) is None
    changed = x.copy()
    changed[-1] = 999
    future_releases = releases[:-1] + [DAY + timedelta(days=1)]
    baseline = yield_curve.forecast(x, y, future_releases, origins, np.ones(3), DAY)
    mutated = yield_curve.forecast(changed, y[:-1] + [999], future_releases, origins,
                                   np.ones(3), DAY)
    assert mutated == pytest.approx(baseline)
