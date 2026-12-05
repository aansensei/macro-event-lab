"""Train a dated tree experiment and preserve its evaluation and release forecasts."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import polars as pl

from macro_event_lab.arena import boosting, conformal, metrics
from macro_event_lab.arena.harness import target_features, training_panel
from macro_event_lab.arena.targets import (
    ORIGIN_SCHEMA,
    TARGETS,
    add_months,
    build_origins,
    data_as_of,
    first_print_targets,
)
from macro_event_lab.briefing import next_first_print
from macro_event_lab.config import get_paths


def snapshot(
    observations: pl.DataFrame, survey: pl.DataFrame | None, calendar: pl.DataFrame,
    *, now: datetime, evaluation_size: int = 12,
) -> dict[str, Any]:
    """Replay recent origins, then fit pending targets without moving their timestamps."""
    if now.tzinfo is None or evaluation_size < 4:
        raise ValueError("Use a timezone-aware clock and at least four evaluation origins.")
    if boosting.version("lightgbm") != boosting.SPEC["version"]:
        raise ValueError("Install the pinned LightGBM version before training.")
    now = now.astimezone(UTC)
    today = now.date()
    targets = first_print_targets(observations)
    origins = build_origins(targets, survey)
    jobs = boosting.context_jobs(observations, targets, origins)
    evaluations, forecasts, skipped = [], [], []
    for target, (_, label, unit, frequency) in TARGETS.items():
        frame = targets.filter(pl.col("target") == target)
        truth = {r["period"].isoformat(): r for r in frame.iter_rows(named=True)}
        eligible = [j for j in jobs if j["target"] == target
                    and truth[j["period"]]["release_date"] < today]
        selected = eligible[-evaluation_size:]
        points = []
        for job in selected:
            point = boosting.forecast(*job["inputs"])
            if point is None:
                continue
            x, y, releases, _, _, made = job["inputs"]
            public = frame.filter(
                (pl.col("release_date") <= made)
                & (pl.col("period") < date.fromisoformat(job["period"]))
            ).sort("period")
            if public.is_empty():
                continue
            baseline = public["first_print"][-1]
            points.append({k: v for k, v in job.items() if k != "inputs"} | {
                "value": point, "actual": truth[job["period"]]["first_print"],
                "naive": baseline, "train_rows": len(x),
            })
        errors = [p["actual"] - p["value"] for p in points]
        baseline_errors = [p["actual"] - p["naive"] for p in points]
        evaluations.append({"target": target, "unit": unit, "n": len(points),
                            "rmse": metrics.rmse(errors), "mae": metrics.mae(errors),
                            "naive_rmse": metrics.rmse(baseline_errors), "rows": points})
        known = data_as_of(frame, today)
        if known.is_empty():
            skipped.append({"target": target, "reason": "No released training target."})
            continue
        period = add_months(known["period"].max(), 3 if frequency == "quarterly" else 1)
        earliest = (today.replace(month=((today.month - 1) // 3) * 3 + 1, day=1)
                    if frequency == "quarterly" else add_months(today.replace(day=1), -1))
        if period < earliest:
            skipped.append({"target": target, "reason": "Training targets are stale; "
                            "no release forecast was issued."})
            continue
        scheduled = next_first_print(calendar, target, period)
        if scheduled and scheduled[0] <= today:
            skipped.append({"target": target, "reason": "Release date has arrived; refresh "
                            "the source data before forecasting the following period."})
            continue
        live_origins = pl.DataFrame([{"target": target, "period": period, "made_on": today}],
                                    schema=ORIGIN_SCHEMA)
        current = target_features(observations, targets, live_origins, target).get(period)
        _, x, y, releases, made = training_panel(observations, targets, origins, target)
        if current is None or x is None:
            skipped.append({"target": target, "reason": "No usable indicator panel."})
            continue
        point = boosting.forecast(x, y, releases, made, current, today)
        if point is None:
            skipped.append({"target": target, "reason": "Too few released training rows."})
            continue
        # A short evaluation window cannot supply the protocol's forty-error headline range.
        band = conformal.interval(point, conformal.conformal_half_width(errors))
        forecasts.append({"target": target, "label": label, "unit": unit,
                          "period": period.isoformat(), "value": point,
                          "recorded_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                          "release_date": scheduled[0].isoformat() if scheduled else None,
                          "schedule_confirmed": scheduled is not None,
                          "train_rows": sum(d <= today for d in releases),
                          "lo": band[0] if band else None, "hi": band[1] if band else None})
    return {"schema_version": 1, "model": "lightgbm", "package_version": boosting.SPEC["version"],
            "created_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "evaluation_rule": "Latest eligible origins per target, refitted independently "
            "with inner walk forward penalty selection. Descriptive replay, "
            "not an untouched holdout.",
            "evaluations": evaluations, "forecasts": forecasts, "skipped": skipped}


def main() -> None:
    """Save a separate experiment; refuse to replace an existing dated result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--evaluation-size", type=int, default=12)
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit("Choose a new output path; recorded experiments are immutable.")
    paths = get_paths()
    names = ["alfred_observations.parquet", "release_calendar.parquet", "spf_forecasts.parquet"]
    sources = {name: hashlib.sha256((paths.silver / name).read_bytes()).hexdigest()
               for name in names if (paths.silver / name).exists()}
    observations = pl.read_parquet(paths.silver / names[0])
    survey = pl.read_parquet(paths.silver / names[2]) if names[2] in sources else None
    started = datetime.now(UTC)
    payload = snapshot(observations, survey, pl.read_parquet(paths.silver / names[1]),
                       now=started, evaluation_size=args.evaluation_size)
    if sources != {name: hashlib.sha256((paths.silver / name).read_bytes()).hexdigest()
                   for name in sources}:
        raise SystemExit("Source files changed during training. No result saved.")
    payload["source_sha256"] = sources
    payload["latest_source_vintage"] = str(observations["realtime_start"].max())
    payload["started_at_utc"] = payload["created_at_utc"]
    payload["created_at_utc"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for forecast in payload["forecasts"]:
        forecast["recorded_at_utc"] = payload["created_at_utc"]
    payload["runtime"] = {"python": platform.python_version(),
                          "numpy": boosting.version("numpy"),
                          "polars": boosting.version("polars")}
    module = Path(__file__).parent
    payload["recipe_sha256"] = {
        name: hashlib.sha256((module / name).read_bytes()).hexdigest()
        for name in ("training_snapshot.py", "arena/boosting.py", "arena/selection.py",
                     "arena/harness.py", "arena/contestants.py", "arena/targets.py")}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print(f"Saved {len(payload['forecasts'])} release forecasts and "
          f"{sum(r['n'] for r in payload['evaluations'])} refitted evaluation points to {args.out}")


if __name__ == "__main__":
    main()
