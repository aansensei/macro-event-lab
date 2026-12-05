"""Issue one immutable, saved and explained LightGBM fit per new release period."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from macro_event_lab import ledger
from macro_event_lab.arena import boosting, conformal, selection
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
from macro_event_lab.config import REPO_ROOT, get_paths
from macro_event_lab.release_explanation import LABELS, feature_names, transform_label
from macro_event_lab.training_snapshot import available_frame

SOURCES = ("alfred_observations.parquet", "spf_forecasts.parquet", "release_calendar.parquet")
RECIPES = ("auto_lightgbm.py", "training_snapshot.py", "arena/boosting.py",
           "arena/selection.py", "arena/harness.py", "arena/contestants.py", "arena/targets.py",
           "release_explanation.py", "arena/conformal.py")


def stamp(now: datetime) -> str:
    if now.tzinfo is None:
        raise ValueError("A timezone-aware clock is required.")
    return now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")
                          if path.suffix in {".py", ".json"} else path.read_bytes()).hexdigest()


def fresh(status: dict[str, Any], now: datetime) -> bool:
    """Fail closed on absent, old or explicitly unhealthy source status."""
    sources = {s["id"]: s for s in status.get("sources", [])}
    return (status.get("information_date") == now.astimezone(UTC).date().isoformat()
            and all(sources.get(name, {}).get("is_fresh") is True
                    for name in ("alfred", "spf")))


def fit_saved(
    x: np.ndarray, y: list[float], releases: list[date], origins: list[date],
    current: np.ndarray, made_on: date,
) -> dict[str, Any]:
    """Fit the fixed recipe once; preserve its trees and native signed attribution."""
    from lightgbm import LGBMRegressor

    if boosting.version("lightgbm") != boosting.SPEC["version"]:
        raise ValueError("Install the pinned LightGBM version.")
    keep = [i for i, released in enumerate(releases) if released <= made_on]
    if len(keep) < 20:
        raise ValueError("At least twenty public training answers are required.")
    train = x[keep]
    values = np.asarray([y[i] for i in keep])
    dates = [releases[i] for i in keep]
    made = [origins[i] for i in keep]
    penalty = selection.select_candidate(boosting.PENALTIES, train, values, dates,
                                         made, boosting.fit_predict)
    model = LGBMRegressor(
        n_estimators=100, learning_rate=0.05, num_leaves=7, max_depth=3,
        min_child_samples=5, reg_lambda=penalty, n_jobs=1, verbosity=-1,
        deterministic=True, force_col_wise=True, random_state=0,
    )
    model.fit(train, values)
    booster = model.booster_
    point = float(booster.predict(current.reshape(1, -1), num_threads=1)[0])
    parts = np.asarray(booster.predict(current.reshape(1, -1), pred_contrib=True,
                                      num_threads=1))[0]
    if (not math.isfinite(point) or len(parts) != len(current) + 1
            or not np.isfinite(parts).all()
            or not math.isclose(math.fsum(parts), point, abs_tol=1e-9, rel_tol=1e-12)):
        raise ValueError("Native contributions must reconstruct a finite forecast.")
    text = booster.model_to_string()
    clean = lambda row: [float(v) if np.isfinite(v) else None for v in row]  # noqa: E731
    return {"value": point, "base_value": float(parts[-1]),
            "contributions": [float(v) for v in parts[:-1]], "penalty": penalty,
            "train_rows": len(keep), "booster_text": text,
            "booster_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "training_panel": {"x": [clean(row) for row in train], "y": values.tolist(),
                               "release_dates": [str(d) for d in dates],
                               "origin_dates": [str(d) for d in made]},
            "current_input": clean(current)}


def plan_forecasts(
    targets: pl.DataFrame, calendar: pl.DataFrame, existing: list[dict[str, Any]],
    now: datetime,
) -> list[dict[str, Any]]:
    """Only advance to a new period, with a future first-print schedule."""
    today = now.astimezone(UTC).date()
    planned = []
    for target, (_, label, unit, frequency) in TARGETS.items():
        known = data_as_of(targets.filter(pl.col("target") == target), today)
        row: dict[str, Any] = {"target": target, "label": label, "unit": unit}
        if known.is_empty():
            planned.append(row | {"status": "withheld", "reason": "No released target history."})
            continue
        period = add_months(known["period"].max(), 3 if frequency == "quarterly" else 1)
        row["period"] = str(period)
        previous = [r for r in existing if r["target"] == target
                    and r["reference_period"] == str(period) and r["model_id"] == "lightgbm"]
        if previous:
            planned.append(row | {"status": "preserved", "reason":
                                  "A forecast is already recorded for this period; "
                                  "it is unchanged."})
            continue
        earliest = (today.replace(month=((today.month - 1) // 3) * 3 + 1, day=1)
                    if frequency == "quarterly" else add_months(today.replace(day=1), -1))
        scheduled = next_first_print(calendar, target, period)
        if period < earliest or not scheduled or scheduled[0] <= today:
            planned.append(row | {"status": "withheld", "reason":
                                  "Fresh target history and a future release date are required."})
            continue
        planned.append(row | {"status": "ready", "release_date": str(scheduled[0])})
    return planned


def archive_export(root: Path, existing: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Publish explanations only when the saved trees and ledger agree."""
    from lightgbm import Booster

    records = []
    for path in sorted((root / "models/auto_lightgbm").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        forecast = record["forecast"]
        expected_path = f"models/auto_lightgbm/{forecast['target']}_{forecast['period']}.json"
        if path.relative_to(root).as_posix() != expected_path:
            raise ValueError("Unexpected automatic model archive path.")
        matches = [r for r in existing if r["target"] == forecast["target"]
                   and r["reference_period"] == forecast["period"]
                   and r["model_id"] == "lightgbm"]
        if (len(matches) != 1
                or matches[0]["point_forecast"] != round(forecast["value"], 4)
                or matches[0]["recorded_at_utc"] != record["created_at_utc"]
                or record["created_at_utc"][:10] >= forecast["release_date"]):
            raise ValueError("Saved automatic model is not bound to a timely ledger entry.")
        text = record["booster_text"]
        if hashlib.sha256(text.encode()).hexdigest() != record["booster_sha256"]:
            raise ValueError("Saved tree checksum mismatch.")
        booster = Booster(model_str=text)
        current = np.asarray(record["current_input"], dtype=float).reshape(1, -1)
        point = float(booster.predict(current, num_threads=1)[0])
        parts = np.asarray(booster.predict(current, pred_contrib=True, num_threads=1))[0]
        features = forecast["features"]
        names = feature_names(forecast["target"])
        cutoff = datetime.fromisoformat(record["availability"]["cutoff_utc"].replace("Z", "+00:00"))
        recorded = datetime.fromisoformat(record["created_at_utc"].replace("Z", "+00:00"))
        if (cutoff.tzinfo is None or recorded.tzinfo is None or cutoff > recorded
                or [f["feature"] for f in features] != list(names)
                or [f["input_value"] for f in features] != record["current_input"]
                or forecast["unit"] != TARGETS[forecast["target"]][2]):
            raise ValueError("Saved explanation metadata does not match the fitted inputs.")
        if (len(parts) != len(features) + 1
                or not math.isclose(point, forecast["value"], abs_tol=1e-10, rel_tol=1e-12)
                or not np.allclose(parts, [f["contribution"] for f in features]
                                   + [forecast["base_value"]], atol=1e-10, rtol=1e-12)
                or not math.isclose(math.fsum(parts), point, abs_tol=1e-9, rel_tol=1e-12)):
            raise ValueError("Saved trees do not reproduce the point and contributions.")
        records.append({"source_record": expected_path,
                        "source_record_sha256": sha(path),
                        "source_record_hash_rule": "utf8_bytes_crlf_to_lf",
                        "source_record_created_at_utc": record["created_at_utc"],
                        "schema_version": 1, "model": "lightgbm", "method": "native_tree_shap",
                        "forecasts": [forecast]})
    return records


def run(
    root: Path, silver: Path, status: dict[str, Any], *, now: datetime,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> dict[str, Any]:
    """Stage immutable model records and ledger rows together for one bot commit."""
    stamp(now)
    now = now.astimezone(UTC)
    ledger_path = root / "ledger/forecast_ledger.jsonl"
    existing = ledger.read_ledger(ledger_path)
    if ledger.verify_ledger(existing):
        raise ValueError("Refusing to extend an invalid ledger.")
    # Detect orphaned/tampered records even on a day with no new forecast.
    records = archive_export(root, existing)
    if not fresh(status, now):
        return {"schema_version": 1, "checked_at_utc": stamp(now), "records": records,
                "states": [{"target": target, "status": "withheld", "reason":
                            "Today's source freshness checks have not passed."}
                           for target in TARGETS]}
    hashes = {name: sha(silver / name) for name in SOURCES}
    observations = available_frame(pl.read_parquet(silver / SOURCES[0]), now)
    survey = available_frame(pl.read_parquet(silver / SOURCES[1]), now)
    calendar = pl.read_parquet(silver / SOURCES[2])
    targets = first_print_targets(observations)
    states = plan_forecasts(targets, calendar, existing, now)
    pending = [r for r in states if r["status"] == "ready"]
    artifacts = []
    if pending:
        origins = build_origins(targets, survey)
        jobs = boosting.context_jobs(observations, targets, origins)
        module = Path(__file__).parent
        recipe = {name: sha(module / name) for name in RECIPES}
        for state in pending:
            target, period = state["target"], date.fromisoformat(state["period"])
            live = pl.DataFrame([{"target": target, "period": period, "made_on": now.date()}],
                                schema=ORIGIN_SCHEMA)
            current = target_features(observations, targets, live, target).get(period)
            _, x, y, releases, made = training_panel(observations, targets, origins, target)
            if current is None or x is None or sum(d <= now.date() for d in releases) < 20:
                state.update(status="withheld", reason="Too few usable public training rows.")
                continue
            fitted = fit_saved(x, y, releases, made, current, now.date())
            truth = {str(r["period"]): r for r in targets.filter(pl.col("target") == target)
                     .iter_rows(named=True)}
            eligible = [j for j in jobs if j["target"] == target
                        and truth[j["period"]]["release_date"] < now.date()][-conformal.WINDOW:]
            calibration = []
            for job in eligible:
                point = boosting.forecast(*job["inputs"])
                if point is not None:
                    actual = truth[job["period"]]["first_print"]
                    calibration.append({k: v for k, v in job.items() if k != "inputs"}
                                       | {"value": point, "actual": actual,
                                          "error": actual - point})
            band = conformal.interval(fitted["value"], conformal.conformal_half_width(
                [r["error"] for r in calibration]))
            names = feature_names(target)
            if len(names) != len(current):
                raise ValueError("Feature names do not match the fitted panel.")
            forecast = {k: state[k] for k in ("target", "period", "label", "unit", "release_date")}
            forecast.update(value=fitted["value"], base_value=fitted["base_value"],
                            train_rows=fitted["train_rows"], calibration_n=len(calibration),
                            lo=band[0] if band else None, hi=band[1] if band else None,
                            interval_level=conformal.LEVEL if band else None,
                            features=[{"feature": name, "label": LABELS[name],
                                       "transform": transform_label(target, name),
                                       "input_value": fitted["current_input"][i],
                                       "contribution": fitted["contributions"][i]}
                                      for i, name in enumerate(names)])
            artifacts.append({"schema_version": 1, "model": "lightgbm", "forecast": forecast,
                              "availability": {"cutoff_utc": stamp(now)},
                              "source_sha256": hashes, "recipe_sha256": recipe,
                              "runtime": {"python": platform.python_version(),
                                          **{p: boosting.version(p) for p in
                                             ("lightgbm", "scikit-learn", "numpy", "polars")}},
                              "calibration": calibration, **fitted})
            state.update(status="recorded",
                         reason="Saved model, forecast and signed contributions.")
    finished = clock().astimezone(UTC) if artifacts else now.astimezone(UTC)
    if finished < now.astimezone(UTC):
        raise ValueError("The recording clock moved backwards.")
    if hashes != {name: sha(silver / name) for name in SOURCES}:
        raise ValueError("Sources changed during training; nothing was saved.")
    fields = []
    for record in artifacts:
        forecast = record["forecast"]
        if str(finished.date()) >= forecast["release_date"]:
            raise ValueError("Release date arrived during training; nothing was saved.")
        record["created_at_utc"] = stamp(finished)
        fields.append({"target": forecast["target"], "reference_period": forecast["period"],
                       "model_id": "lightgbm", "point_forecast": round(forecast["value"], 4),
                       "as_of": now.date().isoformat(), "recorded_at_utc": stamp(finished),
                       "release_date": forecast["release_date"]})
    rows = ledger.build_rows(fields,
                             existing[-1]["entry_hash"] if existing else ledger.GENESIS_HASH,
                             existing[-1]["sequence"] if existing else 0)
    if ledger.verify_ledger(existing + rows):
        raise ValueError("New forecasts would invalidate the ledger.")
    for record in artifacts:
        forecast = record["forecast"]
        path = root / f"models/auto_lightgbm/{forecast['target']}_{forecast['period']}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record, indent=2, allow_nan=False) + "\n")
    if rows:
        ledger.append_rows(ledger_path, rows)
    return {"schema_version": 1, "checked_at_utc": stamp(finished), "states": states,
            "records": archive_export(root, existing + rows)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    paths = get_paths()
    output = args.out or paths.root / "web_public/auto_lightgbm.json"
    status = json.loads((paths.root / "web_public/status.json").read_text(encoding="utf-8"))
    payload = run(args.root, paths.silver, status, now=datetime.now(UTC))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"states": payload["states"], "saved_records": len(payload["records"])}))


if __name__ == "__main__":
    main()
