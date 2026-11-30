"""Two exploratory studies defined in the dated protocol note: quantile trees beside the conformal
interval of LightGBM, and ridge and LASSO refit without one group of indicators at a time.

The slow fits run once with `python -m macro_event_lab.study`, which saves their points with a
hash of the exact public panel of every origin. The regular build only checks those hashes and
scores the saved points, so it needs no optional package.
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from macro_event_lab.arena import boosting, contestants, metrics, selection
from macro_event_lab.nowcast import FEATURES

SCHEMA_VERSION = 1
QUANTILES = (0.05, 0.5, 0.95)
ABLATION_MODELS = ("ridge", "lasso")
GROUPS: dict[str, tuple[str, ...]] = {
    "labor": ("PAYEMS", "UNRATE"),
    "production_housing": ("INDPRO", "HOUST"),
    "spending": ("PCEC96", "RRSFS"),
    "own_past": ("GDP_PREV", "LAG_1", "LAG_2", "LAG_3"),
}
FILES = {"intervals": "lightgbm_quantiles.json", "ablation": "indicator_ablation.json"}
DIGITS = 4


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), DIGITS)


def feature_names(target: str) -> tuple[str, ...]:
    return tuple(FEATURES) if target == "gdp" else contestants.monthly_feature_names(target)


def kept_columns(target: str, group: str) -> list[int]:
    """The positions of the features that stay when one group is removed."""
    removed = set(GROUPS[group])
    return [i for i, name in enumerate(feature_names(target)) if name not in removed]


def published(arena: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(r["target"], r["period"]): r for r in arena["forecasts"] if r["actual"] is not None}


def quantile_fit_predict(
    quantile: float, penalty: float, x: np.ndarray, y: np.ndarray, now: np.ndarray,
) -> float:
    """The fixed small tree model of the contestant, fitted to one quantile."""
    from lightgbm import LGBMRegressor

    model = LGBMRegressor(
        objective="quantile", alpha=quantile, n_estimators=100, learning_rate=0.05,
        num_leaves=7, max_depth=3, min_child_samples=5, reg_lambda=penalty, n_jobs=1,
        verbosity=-1, deterministic=True, force_col_wise=True, random_state=0,
    )
    model.fit(x, y)
    return float(model.booster_.predict(now, num_threads=1)[0])


def select_by_pinball(
    quantile: float, penalties: Iterable[float], x: np.ndarray, y: np.ndarray,
    releases: list[date], origins: list[date], fit_predict: Callable[..., float],
) -> float:
    """The penalty with the smallest pinball loss over the inner walk forward."""
    candidates = list(penalties)
    splits = selection.inner_splits(len(y), releases, origins)
    if not splits:
        return candidates[-1]
    best, best_loss = candidates[0], math.inf
    for penalty in candidates:
        guesses = [fit_predict(quantile, penalty, x[train], y[train], x[i : i + 1])
                   for train, i in splits]
        loss = metrics.pinball_loss([float(y[i]) for _train, i in splits], guesses, quantile)
        if loss is not None and loss < best_loss:
            best, best_loss = penalty, loss
    return best


def run_intervals(
    jobs: list[dict[str, Any]], arena: dict[str, Any],
    fit_predict: Callable[..., float] = quantile_fit_predict,
    report: Callable[[str], None] = print,
) -> list[dict[str, Any]]:
    """Three quantiles at every origin where the published LightGBM forecast has an interval."""
    truth = published(arena)
    wanted = [j for j in jobs
              if "lightgbm" in truth.get((j["target"], j["period"]), {}).get("intervals", {})]
    rows = []
    for number, job in enumerate(wanted, 1):
        x, y, releases, origins, now, _made_on = job["inputs"]
        values = np.asarray(y, dtype=float)
        points = []
        for quantile in QUANTILES:
            penalty = select_by_pinball(
                quantile, boosting.PENALTIES, x, values, releases, origins, fit_predict)
            points.append(fit_predict(quantile, penalty, x, values, now.reshape(1, -1)))
        rows.append({"target": job["target"], "period": job["period"],
                     "context_sha256": job["context_sha256"], "quantiles": points})
        if number % 50 == 0:
            report(f"intervals {number}/{len(wanted)}")
    return rows


def run_ablation(
    jobs: list[dict[str, Any]], arena: dict[str, Any], report: Callable[[str], None] = print,
) -> list[dict[str, Any]]:
    """Each reduced ridge and LASSO model at every origin of the published full model."""
    truth = published(arena)
    fits = {"ridge": contestants.ridge_forecast, "lasso": contestants.lasso_forecast}
    rows = []
    for number, job in enumerate(jobs, 1):
        x, y, releases, origins, now, made_on = job["inputs"]
        full = truth.get((job["target"], job["period"]), {}).get("values", {})
        points: dict[str, dict[str, float]] = {}
        for model in ABLATION_MODELS:
            if model not in full:
                continue
            for group in GROUPS:
                columns = kept_columns(job["target"], group)
                if len(columns) == len(feature_names(job["target"])):
                    continue
                value = fits[model](x[:, columns], y, releases, origins, now[columns], made_on)
                if value is not None:
                    points.setdefault(model, {})[group] = float(value)
        if points:
            rows.append({"target": job["target"], "period": job["period"],
                         "context_sha256": job["context_sha256"], "points": points})
        if number % 50 == 0:
            report(f"ablation {number}/{len(jobs)}")
    return rows


def checked_rows(
    result: dict[str, Any], contexts: dict[tuple[str, str], str],
) -> list[dict[str, Any]] | None:
    """The saved rows when every one still belongs to the panel it was fitted on, else None."""
    seen: set[tuple[str, str]] = set()
    for row in result["rows"]:
        key = (row["target"], row["period"])
        if key in seen or contexts.get(key) != row["context_sha256"]:
            return None
        seen.add(key)
    return result["rows"] or None


def _method_scores(
    actuals: list[float], lows: list[float], mids: list[float], highs: list[float],
) -> dict[str, Any]:
    n = len(actuals)
    hits = sum(metrics.inside(y, lo, hi)
               for y, lo, hi in zip(actuals, lows, highs, strict=True))
    low, high = metrics.wilson_interval(hits, n)
    return {
        "coverage": _round(hits / n), "coverage_lo": _round(low), "coverage_hi": _round(high),
        "mean_width": _round(sum(h - lo for lo, h in zip(lows, highs, strict=True)) / n),
        "pinball_05": _round(metrics.pinball_loss(actuals, lows, 0.05)),
        "pinball_50": _round(metrics.pinball_loss(actuals, mids, 0.5)),
        "pinball_95": _round(metrics.pinball_loss(actuals, highs, 0.95)),
    }


def summarise_intervals(rows: list[dict[str, Any]], arena: dict[str, Any]) -> list[dict[str, Any]]:
    """Both interval methods on identical origins, with and without 2020."""
    truth = published(arena)
    out = []
    for target in ("gdp", "cpi", "payrolls"):
        for scope in ("all", "ex2020"):
            chosen = [r for r in rows if r["target"] == target
                      and (scope == "all" or not r["period"].startswith("2020"))]
            if not chosen:
                continue
            entries = [truth[(target, r["period"])] for r in chosen]
            actuals = [e["actual"] for e in entries]
            ordered = [sorted(r["quantiles"]) for r in chosen]
            bands = [e["intervals"]["lightgbm"] for e in entries]
            out.append({
                "target": target, "scope": scope, "n": len(chosen),
                "crossings": sum(list(r["quantiles"]) != sorted(r["quantiles"]) for r in chosen),
                "conformal": _method_scores(
                    actuals, [b["lo"] for b in bands],
                    [e["values"]["lightgbm"] for e in entries], [b["hi"] for b in bands]),
                "quantile": _method_scores(
                    actuals, [q[0] for q in ordered], [q[1] for q in ordered],
                    [q[2] for q in ordered]),
            })
    return out


def _change(
    periods: list[str], actuals: list[float], full: list[float], reduced: list[float],
) -> dict[str, Any]:
    full_errors = [a - f for a, f in zip(actuals, full, strict=True)]
    less_errors = [a - r for a, r in zip(actuals, reduced, strict=True)]
    moved = [abs(b * b - a * a) for a, b in zip(full_errors, less_errors, strict=True)]
    total = sum(moved)
    worst = max(range(len(moved)), key=moved.__getitem__)
    return {
        "n": len(periods),
        "rmse_full": _round(metrics.rmse(full_errors)),
        "rmse_change": _round(metrics.rmse(less_errors) - metrics.rmse(full_errors)),
        "mae_full": _round(metrics.mae(full_errors)),
        "mae_change": _round(metrics.mae(less_errors) - metrics.mae(full_errors)),
        "largest_period": periods[worst] if total > 0 else None,
        "largest_share": _round(moved[worst] / total) if total > 0 else None,
    }


def summarise_ablation(rows: list[dict[str, Any]], arena: dict[str, Any]) -> list[dict[str, Any]]:
    """The change in error when a group is removed; positive means the error grew without it."""
    truth = published(arena)
    out = []
    for target in ("gdp", "cpi", "payrolls"):
        for model in ABLATION_MODELS:
            for group in GROUPS:
                chosen = [r for r in rows if r["target"] == target
                          and group in r["points"].get(model, {})]
                if not chosen:
                    continue
                removed = [n for n in feature_names(target) if n in GROUPS[group]]
                entry = {"target": target, "model": model, "group": group, "removed": removed}
                for scope in ("all", "ex2020"):
                    part = sorted((r for r in chosen
                                   if scope == "all" or not r["period"].startswith("2020")),
                                  key=lambda r: r["period"])
                    found = [truth[(target, r["period"])] for r in part]
                    entry[scope] = _change(
                        [r["period"] for r in part], [e["actual"] for e in found],
                        [e["values"][model] for e in found],
                        [r["points"][model][group] for r in part],
                    ) if part else None
                out.append(entry)
    return out


def build_studies(
    arena: dict[str, Any], results_dir: Path | None, contexts: dict[tuple[str, str], str],
) -> dict[str, Any]:
    """What the website shows for each study: its table, or the reason it has none."""
    summaries = {"intervals": summarise_intervals, "ablation": summarise_ablation}
    out: dict[str, Any] = {}
    for kind, name in FILES.items():
        path = None if results_dir is None else results_dir / name
        if path is None or not path.exists():
            out[kind] = {"status": "not_run", "created_at_utc": None, "rows": []}
            continue
        result = json.loads(path.read_text(encoding="utf-8"))
        if result.get("schema_version") != SCHEMA_VERSION or result.get("study") != kind:
            raise ValueError(f"Unknown study file: {name}")
        rows = checked_rows(result, contexts)
        out[kind] = ({"status": "inputs_changed", "created_at_utc": result["created_at_utc"],
                      "rows": []} if rows is None else
                     {"status": "ready", "created_at_utc": result["created_at_utc"],
                      "rows": summaries[kind](rows, arena)})
    return out


def study_inputs(silver: Path) -> list[dict[str, Any]]:
    """The exact public panel of every origin, with its hash."""
    from macro_event_lab.arena.targets import build_origins, first_print_targets

    observations = pl.read_parquet(silver / "alfred_observations.parquet")
    survey_path = silver / "spf_forecasts.parquet"
    survey = pl.read_parquet(survey_path) if survey_path.exists() else None
    targets = first_print_targets(observations)
    return boosting.context_jobs(observations, targets, build_origins(targets, survey))


def context_map(jobs: list[dict[str, Any]]) -> dict[tuple[str, str], str]:
    return {(j["target"], j["period"]): j["context_sha256"] for j in jobs}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one exploratory study and save its points.")
    parser.add_argument("study", choices=tuple(FILES))
    parser.add_argument("--silver", type=Path, default=Path("data/silver"))
    parser.add_argument("--arena", type=Path, default=Path("data/web_public/arena.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    arena = json.loads(args.arena.read_text(encoding="utf-8"))
    runner = run_intervals if args.study == "intervals" else run_ablation
    rows = runner(study_inputs(args.silver), arena,
                  report=lambda line: print(line, flush=True))
    payload = {"schema_version": SCHEMA_VERSION, "study": args.study,
               "created_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "rows": rows}
    args.out.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False) + "\n",
                        encoding="utf-8")
    print(f"saved {len(rows)} rows to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
