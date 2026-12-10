"""A separate CPI ridge contestant with the early weekly gasoline price surprise."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import polars as pl

from macro_event_lab.arena import contestants
from macro_event_lab.arena.targets import add_months
from macro_event_lab.nowcast import vintage

SERIES_ID = "GASREGW"


def _group_weeks(values: dict[date, float]) -> dict[date, list[tuple[date, float]]]:
    weeks: dict[date, list[tuple[date, float]]] = {}
    for day, value in sorted(values.items()):
        weeks.setdefault(day.replace(day=1), []).append((day, value))
    return weeks


def month_mean(
    weeks: dict[date, list[tuple[date, float]]], month: date, public_on: date | None = None,
) -> float | None:
    """Mean of the weekly readings dated in `month`, each public the day after its date."""
    values = [
        v for d, v in weeks.get(month, [])
        if public_on is None or d + timedelta(days=1) <= public_on
    ]
    return float(np.mean(values)) if values else None


def gas_surprise(
    weeks: dict[date, list[tuple[date, float]]], period: date, clock: date,
) -> float:
    """Monthly pump price change in percent, less the usual change of that calendar month."""
    now = month_mean(weeks, period, clock)
    before = month_mean(weeks, add_months(period, -1), clock)
    if now is None or before is None or before == 0:
        return np.nan
    usual = []
    for back in range(1, 11):
        month = add_months(period, -12 * back)
        a = month_mean(weeks, month, clock)
        b = month_mean(weeks, add_months(month, -1), clock)
        if a is not None and b is not None and b != 0:
            usual.append(a / b - 1)
    if len(usual) < 5:
        return np.nan
    return 100 * (now / before - 1 - float(np.mean(usual)))


def extend_features(
    observations: pl.DataFrame, origins: pl.DataFrame, features: dict[date, np.ndarray],
) -> dict[date, np.ndarray]:
    """Append the early gasoline surprise public on each origin's forecast date."""
    gas = observations.filter(pl.col("series_id") == SERIES_ID)
    result: dict[date, np.ndarray] = {}
    if gas.is_empty():
        for origin in origins.iter_rows(named=True):
            period = origin["period"]
            if period in features:
                result[period] = np.append(features[period], np.nan)
        return result
    for origin in origins.iter_rows(named=True):
        period, made_on = origin["period"], origin["made_on"]
        if period not in features:
            continue
        values = vintage(gas, made_on - timedelta(days=1))
        weeks = _group_weeks(values)
        result[period] = np.append(features[period], gas_surprise(weeks, period, made_on))
    return result


def forecast(
    train_x: np.ndarray, train_y: list[float], train_release: list[date],
    train_made_on: list[date], x_now: np.ndarray, made_on: date,
) -> float | None:
    """Fit a separate ridge on rows with observed gasoline surprises."""
    if not np.isfinite(x_now[-1]):
        return None
    keep = [i for i, row in enumerate(train_x) if np.isfinite(row[-1])]
    return contestants.ridge_forecast(
        train_x[keep], [train_y[i] for i in keep], [train_release[i] for i in keep],
        [train_made_on[i] for i in keep], x_now, made_on,
    )
