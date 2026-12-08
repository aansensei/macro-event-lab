"""Does one pump price input improve the CPI forecasts?

Ridge, LASSO and LightGBM each run three ways: with the arena inputs, with gasoline public on
the arena forecast date (early), and with gasoline public before the release (late). The nine
variants were fixed before any result was seen. Every fit is walk forward and every penalty is
chosen inside the training window by the arena code.

The script reads the silver tables under MEL_DATA_DIR, the weekly price series from FRED and
the published arena table. It writes one record and refuses to overwrite it. LightGBM needs the
`trees` extra.
"""

import hashlib
import io
import json
import platform
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, date, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import numpy as np
import polars as pl

from macro_event_lab import config
from macro_event_lab.arena import boosting, contestants, metrics
from macro_event_lab.arena.harness import target_features, training_panel
from macro_event_lab.arena.targets import (
    ORIGIN_SCHEMA,
    add_months,
    build_origins,
    first_print_targets,
)

LIVE_PERIOD = date(2026, 11, 1)
AS_OF = date(2026, 12, 8)
GAS_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GASREGW"
ARENA_URL = "https://aansensei.dev/macro-event-lab/data/arena_forecasts.parquet"
RECORD = Path(__file__).resolve().parents[2] / "models" / "gasoline_cpi_20261208.json"
MODELS = {
    "ridge": contestants.ridge_forecast,
    "lasso": contestants.lasso_forecast,
    "lightgbm": boosting.forecast,
}


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "macro-event-lab"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def gasoline_weeks() -> list[tuple[date, float]]:
    lines = download(GAS_URL).decode().strip().splitlines()[1:]
    pairs = (line.split(",") for line in lines)
    weeks = [(date.fromisoformat(day), float(v)) for day, v in pairs if v not in ("", ".")]
    return [(day, value) for day, value in weeks if day < AS_OF]


def month_mean(weeks: dict, month: date, public_on: date | None = None) -> float | None:
    """Mean of the weekly readings dated in `month`, each public the day after its date."""
    values = [v for d, v in weeks.get(month, [])
              if public_on is None or d + timedelta(days=1) <= public_on]
    return float(np.mean(values)) if values else None


def gas_surprise(weeks: dict, period: date, clock: date) -> float:
    """Monthly pump price change in percent, less the usual change of that calendar month.

    The usual change is the average over up to ten earlier years and needs at least five.
    """
    now = month_mean(weeks, period, clock)
    before = month_mean(weeks, add_months(period, -1))
    if now is None or before is None:
        return np.nan
    usual = []
    for back in range(1, 11):
        month = add_months(period, -12 * back)
        a, b = month_mean(weeks, month), month_mean(weeks, add_months(month, -1))
        if a is not None and b is not None:
            usual.append(a / b - 1)
    if len(usual) < 5:
        return np.nan
    return 100 * (now / before - 1 - float(np.mean(usual)))


def run_one(job):
    name, variant, period, args = job
    return name, variant, period, MODELS[name](*args)


def main() -> None:
    if RECORD.exists():
        raise SystemExit(f"The record already exists and stays unchanged: {RECORD}")
    series = gasoline_weeks()
    weeks: dict = {}
    for day, value in series:
        weeks.setdefault(day.replace(day=1), []).append((day, value))

    silver = config.get_paths().root / "silver"
    observations = pl.read_parquet(silver / "alfred_observations.parquet")
    survey = pl.read_parquet(silver / "spf_forecasts.parquet")
    targets = first_print_targets(observations)
    origins = build_origins(targets, survey)
    features, matrix, y, releases, made = training_panel(observations, targets, origins, "cpi")
    cpi = targets.filter(pl.col("target") == "cpi").sort("period")
    truth = {r["period"]: r for r in cpi.iter_rows(named=True)}
    if LIVE_PERIOD in truth:
        raise SystemExit("The live month is already published, so this cannot be a forecast.")
    cpi_origins = origins.filter(pl.col("target") == "cpi").sort("period")
    periods = [r["period"] for r in cpi_origins.iter_rows(named=True)
               if r["period"] in truth and r["period"] in features]

    live_made_on = truth[add_months(LIVE_PERIOD, -1)]["release_date"] + timedelta(days=1)
    live_origin = pl.DataFrame(
        [{"target": "cpi", "period": LIVE_PERIOD, "made_on": live_made_on}],
        schema=ORIGIN_SCHEMA, orient="row",
    )
    live_x = target_features(observations, targets, live_origin, "cpi")[LIVE_PERIOD]

    clocks = {
        "early": {**dict(zip(periods, made, strict=True)), LIVE_PERIOD: live_made_on},
        "late": {**{p: truth[p]["release_date"] - timedelta(days=1) for p in periods},
                 LIVE_PERIOD: AS_OF},
    }
    panels = {"base": (matrix, live_x)}
    for variant, clock in clocks.items():
        gas = np.array([gas_surprise(weeks, p, clock[p]) for p in periods])
        panels[variant] = (
            np.column_stack([matrix, gas]),
            np.append(live_x, gas_surprise(weeks, LIVE_PERIOD, clock[LIVE_PERIOD])),
        )

    jobs = []
    for name in MODELS:
        for variant, (x, now_x) in panels.items():
            for i, period in enumerate(periods):
                jobs.append((name, variant, period, (x, y, releases, made, x[i], made[i])))
            jobs.append((name, variant, LIVE_PERIOD,
                         (x, y, releases, made, now_x, live_made_on)))

    results: dict = {}
    with ProcessPoolExecutor() as pool:
        for name, variant, period, value in pool.map(run_one, jobs, chunksize=4):
            results.setdefault((name, variant), {})[period] = value

    common = [p for p in periods if all(s[p] is not None for s in results.values())]
    windows = {"all": common, "last_60": common[-60:], "last_36": common[-36:]}
    scores: dict = {}
    for (name, variant), forecasts in results.items():
        for label, window in windows.items():
            errors = [forecasts[p] - truth[p]["first_print"] for p in window]
            entry = {"rmse": round(metrics.rmse(errors), 4), "mae": round(metrics.mae(errors), 4)}
            if variant != "base":
                base = [results[(name, "base")][p] - truth[p]["first_print"] for p in window]
                test = metrics.dm_test([e * e for e in errors], [e * e for e in base])
                entry["dm_p_against_base"] = round(test["p_value"], 4) if test else None
            scores.setdefault(f"{name}_{variant}", {})[label] = entry

    arena = pl.read_parquet(io.BytesIO(download(ARENA_URL)))
    id_column = "contestant_id" if "contestant_id" in arena.columns else "contestant"
    value_column = "forecast" if "forecast" in arena.columns else "value"
    reproduction = {}
    for name in MODELS:
        public = arena.filter((pl.col("target") == "cpi") & (pl.col(id_column) == name))
        gaps = [abs(r[value_column] - results[(name, "base")][r["period"]])
                for r in public.iter_rows(named=True) if r["period"] in results[(name, "base")]]
        reproduction[name] = {"compared": len(gaps), "largest_gap": round(max(gaps), 5)}

    record = {
        "recorded_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "reference_period": LIVE_PERIOD.isoformat(),
        "status": "experiment outside the arena and the forecast ledger",
        "gasoline_as_of": AS_OF.isoformat(),
        "other_inputs_as_of": live_made_on.isoformat(),
        "gasoline": {
            "source": GAS_URL,
            "series_sha256": hashlib.sha256(json.dumps(
                [[d.isoformat(), v] for d, v in series]).encode()).hexdigest(),
            "readings_since_october_2026": [
                [d.isoformat(), v] for d, v in series if d >= date(2026, 10, 1)],
            "november_input": {
                variant: round(gas_surprise(weeks, LIVE_PERIOD, clock[LIVE_PERIOD]), 3)
                for variant, clock in clocks.items()},
        },
        "november_forecasts_percent": {
            f"{name}_{variant}": round(forecasts[LIVE_PERIOD], 4)
            for (name, variant), forecasts in results.items()},
        "scored_months": {"first": common[0].isoformat(), "last": common[-1].isoformat(),
                          "count": len(common)},
        "scores_percentage_points": scores,
        "base_variants_against_published_arena": reproduction,
        "environment": {"python": platform.python_version(),
                        **{p: version(p) for p in ("numpy", "polars", "lightgbm")}},
    }
    with RECORD.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record["november_forecasts_percent"], indent=1))
    print(json.dumps({k: v["all"]["rmse"] for k, v in scores.items()}))
    print(json.dumps({k: v["last_36"]["rmse"] for k, v in scores.items()}))
    print(reproduction)


if __name__ == "__main__":
    main()
