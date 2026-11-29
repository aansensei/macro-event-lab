"""Optional LightGBM contestant with penalties selected inside each public training window."""

from __future__ import annotations

import hashlib
import json
import math
import platform
from datetime import UTC, date, datetime
from importlib.metadata import version
from typing import Any

import numpy as np
import polars as pl

from macro_event_lab.arena import selection

PENALTIES = (0.1, 1.0, 10.0, 100.0)
SPEC = {"contestant": "lightgbm", "label": "LightGBM", "model_id": "lightgbm",
        "revision": "4.6.0", "cutoff": None, "package": "lightgbm", "version": "4.6.0"}


def fit_predict(penalty: float, x: np.ndarray, y: np.ndarray, now: np.ndarray) -> float:
    """Fit the fixed small CPU tree model; missing features use LightGBM's native handling."""
    from lightgbm import LGBMRegressor

    model = LGBMRegressor(
        n_estimators=100, learning_rate=0.05, num_leaves=7, max_depth=3,
        min_child_samples=5, reg_lambda=penalty, n_jobs=1, verbosity=-1,
        deterministic=True, force_col_wise=True, random_state=0,
    )
    model.fit(x, y)
    # Predict through the native booster to avoid a feature-name warning on NumPy inputs.
    return float(model.booster_.predict(now, num_threads=1)[0])


def forecast(
    x: np.ndarray, y: list[float], releases: list[date], origins: list[date],
    now: np.ndarray, made_on: date,
) -> float | None:
    """Select the L2 penalty by earlier public answers, then fit on all public rows."""
    keep = [i for i, d in enumerate(releases) if d <= made_on]
    if len(keep) < 20:
        return None
    train = x[keep]
    values = np.asarray([y[i] for i in keep])
    dates = [releases[i] for i in keep]
    forecasts = [origins[i] for i in keep]
    penalty = selection.select_candidate(PENALTIES, train, values, dates, forecasts, fit_predict)
    value = fit_predict(penalty, train, values, now.reshape(1, -1))
    if not math.isfinite(value):
        raise ValueError("LightGBM returned a non-finite point forecast.")
    return value


def context_jobs(
    observations: pl.DataFrame, targets: pl.DataFrame, origins: pl.DataFrame,
) -> list[dict[str, Any]]:
    """Fingerprint the exact public panel used by each independent fit."""
    from macro_event_lab.arena.harness import training_panel

    jobs = []
    for target in ("gdp", "cpi", "payrolls"):
        features, x, y, releases, made = training_panel(observations, targets, origins, target)
        if x is None:
            continue
        for row in origins.filter(pl.col("target") == target).sort("period").iter_rows(named=True):
            keep = [i for i, d in enumerate(releases) if d <= row["made_on"]]
            if len(keep) < 20 or row["period"] not in features:
                continue
            panel = {"x": [[float(v) if np.isfinite(v) else None for v in r] for r in x[keep]],
                     "y": [y[i] for i in keep], "releases": [str(releases[i]) for i in keep],
                     "origins": [str(made[i]) for i in keep],
                     "now": [float(v) if np.isfinite(v) else None for v in features[row["period"]]]}
            digest = hashlib.sha256(json.dumps(panel, sort_keys=True, allow_nan=False,
                                              separators=(",", ":")).encode()).hexdigest()
            jobs.append({"target": target, "period": row["period"].isoformat(),
                         "made_on": row["made_on"].isoformat(), "context_sha256": digest,
                         "inputs": (x[keep], [y[i] for i in keep],
                                    [releases[i] for i in keep], [made[i] for i in keep],
                                    features[row["period"]], row["made_on"])})
    return jobs


def run_model(
    observations: pl.DataFrame, targets: pl.DataFrame, origins: pl.DataFrame,
    *, limit: int | None = None,
) -> dict[str, Any]:
    """Run the optional experiment and save points with reproducible input fingerprints."""
    if version("lightgbm") != SPEC["version"]:
        raise ValueError("Install lightgbm==4.6.0 in the model environment.")
    jobs = context_jobs(observations, targets, origins)
    if limit is not None:
        if limit < 1:
            raise ValueError("The smoke limit must be positive.")
        jobs = jobs[-limit:]
    if not jobs:
        raise ValueError("No LightGBM origin has enough public history.")
    rows = []
    for job in jobs:
        value = forecast(*job["inputs"])
        if value is not None:
            rows.append({k: v for k, v in job.items() if k != "inputs"} | {"value": value})
    return {"schema_version": 1, "model": "lightgbm", "model_id": SPEC["model_id"],
            "revision": SPEC["revision"], "package_version": SPEC["version"],
            "runtime": {"python": platform.python_version(), "numpy": version("numpy")},
            "point_rule": "conditional_mean", "cutoff_rule": "none", "cutoff": None,
            "created_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "rows": rows}
