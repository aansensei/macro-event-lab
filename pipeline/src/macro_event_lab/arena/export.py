"""Builds arena.json, the public file of the forecast arena, from the silver tables."""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import polars as pl

from macro_event_lab.arena import (
    calibration,
    conformal,
    contestants,
    gasoline,
    metrics,
    yield_curve,
)
from macro_event_lab.arena.ensemble import ensemble_forecast
from macro_event_lab.arena.harness import (
    origin_forecasts,
    run_walk_forward,
    target_features,
    training_panel,
)
from macro_event_lab.arena.targets import (
    ORIGIN_SCHEMA,
    TARGETS,
    add_months,
    build_origins,
    data_as_of,
    first_print_targets,
)
from macro_event_lab.config import Paths

SCHEMA_VERSION = 1
LEVEL = 0.9
DIGITS = 4
ORDER = ("naive", "ar", "ridge", "factor_ridge", "lasso", "ensemble", "spf", "yield_ridge",
         "gas_ridge", "foundation_a", "foundation_b", "lightgbm")
NESTED_PAIRS = (("naive", "ar"), ("ar", "ridge"))
REGIMES = (
    ("2000_2009", "2000 to 2009", 2000, 2009),
    ("2010_2019", "2010 to 2019", 2010, 2019),
    ("2020", "2020", 2020, 2020),
    ("2021_2023", "2021 to 2023", 2021, 2023),
    ("2024_on", "2024 onward", 2024, 9999),
)


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), DIGITS)


def _scores(forecasts: pl.DataFrame) -> list[dict[str, object]]:
    """Scores per target and contestant; no contestant here has a training cutoff, so the
    clean window equals the full window."""
    rows: list[dict[str, object]] = []
    naive_loss = {
        (r["target"], r["period"]): (r["actual"] - r["value"]) ** 2
        for r in forecasts.filter(pl.col("contestant") == "naive").iter_rows(named=True)
    }
    for (target, name), group in forecasts.group_by(["target", "contestant"], maintain_order=True):
        ordered = group.sort("period")
        ordered_rows = ordered.to_dicts()
        errors = [r["actual"] - r["value"] for r in ordered_rows]
        crps_values: list[float] = []
        for index, row in enumerate(ordered_rows):
            residuals = calibration._public_residuals(ordered_rows, index)
            if len(residuals) < conformal.WINDOW:
                continue
            point = float(row["value"])
            samples = [point + err for err in residuals[-conformal.WINDOW:]]
            score = metrics.crps_sample(samples, float(row["actual"]))
            if score is not None:
                crps_values.append(score)
        crps_n = len(crps_values) if crps_values else None
        crps = sum(crps_values) / len(crps_values) if crps_values else None
        covered = ordered.drop_nulls(["lo", "hi"])
        n_intervals = covered.height
        if n_intervals > 0:
            cov_actuals = covered["actual"].to_list()
            cov_los = covered["lo"].to_list()
            cov_vals = covered["value"].to_list()
            cov_his = covered["hi"].to_list()
            hits = sum(
                metrics.inside(y, lo, hi)
                for y, lo, hi in zip(cov_actuals, cov_los, cov_his, strict=True)
            )
            cov_lo, cov_hi = metrics.wilson_interval(hits, n_intervals)
            pinball_05 = metrics.pinball_loss(cov_actuals, cov_los, 0.05)
            pinball_50 = metrics.pinball_loss(cov_actuals, cov_vals, 0.5)
            pinball_95 = metrics.pinball_loss(cov_actuals, cov_his, 0.95)
            cov_90 = metrics.coverage(cov_actuals, cov_los, cov_his)
        else:
            cov_lo, cov_hi = None, None
            pinball_05, pinball_50, pinball_95 = None, None, None
            cov_90 = None
        aci = conformal.aci_coverage(errors)
        aci_cov = aci["coverage"]
        p_value = None
        if name != "naive":
            pairs = [
                ((r["actual"] - r["value"]) ** 2, naive_loss[(target, r["period"])])
                for r in ordered_rows
                if (target, r["period"]) in naive_loss
            ]
            test = metrics.dm_test([a for a, _ in pairs], [b for _, b in pairs]) if pairs else None
            p_value = None if test is None else test["p_value"]
        for window in ("all", "clean"):
            rows.append({
                "target": target,
                "contestant": name,
                "window": window,
                "n": len(errors),
                "mae": _round(metrics.mae(errors)),
                "rmse": _round(metrics.rmse(errors)),
                "coverage_90": _round(cov_90),
                "dm_vs_naive_p": _round(p_value),
                "n_intervals": n_intervals,
                "coverage_90_lo": _round(cov_lo),
                "coverage_90_hi": _round(cov_hi),
                "pinball_05": _round(pinball_05),
                "pinball_50": _round(pinball_50),
                "pinball_95": _round(pinball_95),
                "aci_n": aci["n"],
                "aci_coverage_90": _round(None if aci_cov is None else float(aci_cov)),
                "crps": _round(crps),
                "crps_n": crps_n,
            })
    return sorted(
        rows,
        key=lambda r: (str(r["target"]), ORDER.index(str(r["contestant"])), str(r["window"])),
    )


def _regimes(forecasts: pl.DataFrame) -> list[dict[str, object]]:
    """Describe fixed economic periods using errors on each contestant's matched periods."""
    baseline = {(r["target"], r["period"]): r["actual"] - r["value"]
                for r in forecasts.filter(pl.col("contestant") == "naive").iter_rows(named=True)}
    rows: list[dict[str, object]] = []
    for (target, name), group in forecasts.group_by(["target", "contestant"]):
        for regime, _label, first, last in REGIMES:
            points = [r for r in group.iter_rows(named=True) if first <= r["period"].year <= last]
            if not points:
                continue
            errors = [r["actual"] - r["value"] for r in points]
            paired = [baseline[(target, r["period"])] for r in points
                      if (target, r["period"]) in baseline]
            base = (metrics.rmse(paired) if name != "naive" and len(paired) == len(points)
                    else None)
            rmse = metrics.rmse(errors) if len(points) >= 4 else None
            rows.append({"target": target, "contestant": name, "regime": regime,
                         "n": len(points), "rmse": _round(rmse),
                         "mae": _round(metrics.mae(errors)) if len(points) >= 4 else None,
                         "naive_rmse": _round(base),
                         "vs_naive_pct": _round(100 * (rmse / base - 1))
                         if rmse is not None and base is not None and base > 0 else None})
    order = {r[0]: i for i, r in enumerate(REGIMES)}
    return sorted(rows, key=lambda r: (str(r["target"]), ORDER.index(str(r["contestant"])),
                                       order[str(r["regime"])]))


def _nested_tests(forecasts: pl.DataFrame) -> list[dict[str, object]]:
    """Clark and West nested model tests per target, pair and window."""
    if forecasts.is_empty():
        return []
    rows: list[dict[str, object]] = []
    by_target_contestant: dict[tuple[str, str], dict[date, tuple[float, float]]] = {}
    for row in forecasts.sort("period").iter_rows(named=True):
        by_target_contestant.setdefault(
            (str(row["target"]), str(row["contestant"])), {},
        )[row["period"]] = (float(row["value"]), float(row["actual"]))

    for target in sorted({str(t) for t in forecasts["target"].to_list()}):
        for restricted, larger in NESTED_PAIRS:
            r_map = by_target_contestant.get((target, restricted))
            l_map = by_target_contestant.get((target, larger))
            if not r_map or not l_map:
                continue
            common_periods = sorted(set(r_map) & set(l_map))
            if not common_periods:
                continue
            r_forecasts = [r_map[p][0] for p in common_periods]
            l_forecasts = [l_map[p][0] for p in common_periods]
            actuals = [r_map[p][1] for p in common_periods]
            test = metrics.clark_west_test(r_forecasts, l_forecasts, actuals)
            if test is None:
                continue
            for window in ("all", "clean"):
                rows.append({
                    "target": target,
                    "restricted": restricted,
                    "larger": larger,
                    "window": window,
                    "n": test["n"],
                    "statistic": _round(float(test["statistic"])),
                    "p_value": _round(float(test["p_value"])),
                })
    return rows


def _calibration(forecasts: pl.DataFrame) -> list[dict[str, object]]:
    rows = calibration.calibration_rows(forecasts)
    keys = ("coverage", "coverage_lo", "coverage_hi")
    return [{**row, **{key: _round(row[key]) for key in keys}} for row in rows]  # type: ignore[arg-type]


def _live_quantiles(
    forecasts: pl.DataFrame | None, target: str, raw: dict[str, float | None], as_of: date,
) -> dict[str, list[float | None]]:
    """Predictive quantiles of each contestant with enough past errors, rounded like the rest."""
    if forecasts is None:
        return {}
    out: dict[str, list[float | None]] = {}
    for name in ORDER:
        point = raw.get(name)
        if point is None:
            continue
        residuals = calibration.live_residuals(forecasts, target, name, as_of)
        values = calibration.predictive_quantiles(point, residuals)
        if values is not None:
            out[name] = [_round(v) for v in values]
    return out


def _contributions(
    target: str, parts: dict[str, tuple[float, float, list[float]]],
) -> dict[str, object]:
    """Preserve additive terms at full precision and check them against each forecast."""
    names = contestants.FEATURES if target == "gdp" else contestants.monthly_feature_names(target)
    output: dict[str, object] = {}
    for name, (forecast, baseline, terms) in parts.items():
        total = baseline + sum(terms)
        if not math.isfinite(total) or abs(total - forecast) > 1e-6:
            raise ValueError(f"Forecast contributions do not sum to the {name} forecast.")
        output[name] = {
            "baseline": baseline,
            "terms": [{"feature": key, "value": value}
                      for key, value in zip(names, terms, strict=True)],
        }
    return output


def _live(
    observations: pl.DataFrame, targets: pl.DataFrame, origins: pl.DataFrame,
    survey: pl.DataFrame | None, information_date: date, forecasts: pl.DataFrame | None = None,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for target, (_ticker, _label, _unit, frequency) in TARGETS.items():
        frame = targets.filter(pl.col("target") == target)
        if frame.is_empty():
            continue
        released = data_as_of(frame, information_date)
        latest_period = (released if not released.is_empty() else frame)["period"].max()
        step = 3 if frequency == "quarterly" else 1
        period = add_months(latest_period, step)
        _hist, train_x, train_y, train_release, train_made_on = training_panel(
            observations, targets, origins, target,
        )
        live_origin = pl.DataFrame(
            [{"target": target, "period": period, "made_on": information_date}],
            schema=ORIGIN_SCHEMA, orient="row",
        )
        x_now = target_features(observations, targets, live_origin, target).get(period)
        parts: dict[str, tuple[float, float, list[float]]] = {}
        raw = origin_forecasts(
            target, frame, survey, train_x, train_y, train_release, train_made_on,
            x_now, period, information_date, parts,
        )
        if train_x is not None and x_now is not None:
            historical_origins = origins.filter(pl.col("target") == target).sort("period")
            extended = yield_curve.extend_features(observations, historical_origins, _hist)
            truth_periods = set(frame["period"].to_list())
            train_periods = [r["period"] for r in historical_origins.iter_rows(named=True)
                             if r["period"] in truth_periods and r["period"] in _hist]
            current = yield_curve.extend_features(observations, live_origin, {period: x_now})
            raw["yield_ridge"] = yield_curve.forecast(
                np.vstack([extended[p] for p in train_periods]), train_y,
                train_release, train_made_on, current[period], information_date,
            )
            if target == "cpi":
                gas_hist = gasoline.extend_features(observations, historical_origins, _hist)
                gas_now = gasoline.extend_features(observations, live_origin, {period: x_now})
                raw["gas_ridge"] = gasoline.forecast(
                    np.vstack([gas_hist[p] for p in train_periods]), train_y,
                    train_release, train_made_on, gas_now[period], information_date,
                )
        if forecasts is not None:
            raw["ensemble"] = ensemble_forecast(forecasts, target, period, information_date, raw)
        values = {name: _round(raw[name]) for name in ORDER if raw.get(name) is not None}
        if values:
            entry: dict[str, object] = {
                "target": target, "period": period.isoformat(),
                "as_of": information_date.isoformat(), "values": values,
            }
            if parts:
                entry["contributions"] = _contributions(target, parts)
            quantiles = _live_quantiles(forecasts, target, raw, information_date)
            if quantiles:
                entry["quantiles"] = quantiles
            rows.append(entry)
    return rows


def build_arena(
    observations: pl.DataFrame, survey: pl.DataFrame | None, information_date: date,
    foundation_results: list[dict] | None = None,
) -> dict[str, object]:
    targets = first_print_targets(observations)
    origins = build_origins(targets, survey)
    forecasts = run_walk_forward(observations, survey, targets, origins)
    present = [name for name in ORDER if name in set(forecasts["contestant"])]
    by_period: dict[tuple[str, date], dict[str, object]] = {}
    for row in forecasts.iter_rows(named=True):
        key = (row["target"], row["period"])
        entry = by_period.setdefault(key, {
            "target": row["target"], "period": row["period"].isoformat(),
            "made_on": row["made_on"].isoformat(), "actual": _round(row["actual"]),
            "values": {}, "intervals": {},
        })
        entry["values"][row["contestant"]] = _round(row["value"])
        if row["lo"] is not None and row["hi"] is not None:
            entry["intervals"][row["contestant"]] = {
                "level": LEVEL, "lo": _round(row["lo"]), "hi": _round(row["hi"]),
            }
    payload = {
        "schema_version": SCHEMA_VERSION,
        "information_date": information_date.isoformat(),
        "targets": [
            {"id": key, "label": label, "unit": unit, "frequency": frequency}
            for key, (_ticker, label, unit, frequency) in TARGETS.items()
        ],
        "contestants": [
            {"id": name, "label": contestants.LABELS[name], "kind": contestants.KINDS[name],
             "note": contestants.NOTES[name]}
            for name in present
        ],
        "forecasts": [by_period[key] for key in sorted(by_period)],
        "scores": _scores(forecasts),
        "regimes": _regimes(forecasts),
        "nested_tests": _nested_tests(forecasts),
        "leakage": [],
        "calibration": _calibration(forecasts),
        "live": _live(observations, targets, origins, survey, information_date, forecasts),
    }
    if foundation_results:
        from macro_event_lab.arena.foundation_export import add_foundations

        add_foundations(payload, targets, origins, foundation_results, observations)
    return payload


def write_arena(
    paths: Paths, information_date: date, out_dir: Path | None = None,
    model_results_dir: Path | None = None,
) -> Path:
    observations = pl.read_parquet(paths.silver / "alfred_observations.parquet")
    survey_path = paths.silver / "spf_forecasts.parquet"
    survey = pl.read_parquet(survey_path) if survey_path.exists() else None
    results = [] if model_results_dir is None else [
        json.loads(path.read_text(encoding="utf-8"))
        for name in ("chronos2", "timesfm25", "lightgbm")
        if (path := model_results_dir / f"{name}.json").exists()]
    payload = build_arena(observations, survey, information_date, results)
    target_dir = out_dir or paths.root / "web_public"
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / "arena.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path
