"""A separate ridge contestant with the last public 10 year minus 2 year yield spread."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import polars as pl

from macro_event_lab.arena import contestants
from macro_event_lab.nowcast import vintage


def extend_features(
    observations: pl.DataFrame, origins: pl.DataFrame, features: dict[date, np.ndarray],
) -> dict[date, np.ndarray]:
    """Append a same-day yield pair available before the origin; never use its closing yields."""
    yields = {s: observations.filter(pl.col("series_id") == s) for s in ("DGS2", "DGS10")}
    result = {}
    for origin in origins.iter_rows(named=True):
        period, made_on = origin["period"], origin["made_on"]
        if period not in features:
            continue
        previous = made_on - timedelta(days=1)
        values = {s: vintage(frame, previous) for s, frame in yields.items()}
        common = {d for d in values["DGS2"].keys() & values["DGS10"].keys() if d < made_on}
        latest = max(common) if common else None
        spread = values["DGS10"][latest] - values["DGS2"][latest] if latest else np.nan
        result[period] = np.append(features[period], spread)
    return result


def forecast(
    train_x: np.ndarray, train_y: list[float], train_release: list[date],
    train_made_on: list[date], x_now: np.ndarray, made_on: date,
) -> float | None:
    """Fit a new ridge on rows with observed spreads; preserve the existing ridge contestant."""
    if not np.isfinite(x_now[-1]):
        return None
    keep = [i for i, row in enumerate(train_x) if np.isfinite(row[-1])]
    return contestants.ridge_forecast(
        train_x[keep], [train_y[i] for i in keep], [train_release[i] for i in keep],
        [train_made_on[i] for i in keep], x_now, made_on,
    )
