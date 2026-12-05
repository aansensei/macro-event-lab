"""Explain a recorded release forecast by replaying its approved, hash-matched inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from macro_event_lab.arena import boosting, contestants, selection
from macro_event_lab.arena.harness import target_features, training_panel
from macro_event_lab.arena.targets import ORIGIN_SCHEMA, build_origins, first_print_targets
from macro_event_lab.training_snapshot import available_frame

LABELS = {
    "PAYEMS": "Payroll employment", "INDPRO": "Industrial production",
    "PCEC96": "Real consumption", "RRSFS": "Real retail sales",
    "HOUST": "Housing starts", "UNRATE": "Unemployment rate",
    "GDP_PREV": "Previous quarter GDP growth",
    "LAG_1": "Previous month's first print", "LAG_2": "First print two months earlier",
    "LAG_3": "First print three months earlier",
}
SOURCES = {"alfred_observations.parquet", "release_calendar.parquet", "spf_forecasts.parquet"}
RECIPES = {"training_snapshot.py", "arena/boosting.py", "arena/selection.py",
           "arena/harness.py", "arena/contestants.py", "arena/targets.py"}


def feature_names(target: str) -> tuple[str, ...]:
    """Follow the feature constructor's ordering rather than a separate display mapping."""
    return (*contestants.INDICATORS, "GDP_PREV") if target == "gdp" else (
        contestants.monthly_feature_names(target))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_digest(path: Path) -> str:
    """Match the committed JSON text across Windows and Linux line endings."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify_inputs(record: dict[str, Any], silver: Path) -> None:
    """Fail before fitting when inputs or any recorded recipe no longer match."""
    module = Path(__file__).parent
    for key, root, expected in (("source_sha256", silver, SOURCES),
                                ("recipe_sha256", module, RECIPES)):
        hashes = record.get(key, {})
        if set(hashes) != expected:
            raise ValueError(f"Incomplete {key} provenance.")
        for name, checksum in hashes.items():
            path = root / name
            if not path.is_file() or digest(path) != checksum:
                raise ValueError(f"Recorded {key} mismatch: {name}")
    if boosting.version("lightgbm") != record["package_version"]:
        raise ValueError("The recorded LightGBM version is required.")
    for package in ("numpy", "polars"):
        if boosting.version(package) != record["runtime"][package]:
            raise ValueError(f"The recorded {package} version is required.")


def decompose(
    x: np.ndarray, y: list[float], releases: list[date], origins: list[date],
    current: np.ndarray, made_on: date, expected: float,
) -> dict[str, Any]:
    """Replay the fixed tree recipe; explain only if its point matches the saved forecast."""
    from lightgbm import LGBMRegressor

    keep = [i for i, released in enumerate(releases) if released <= made_on]
    if len(keep) < 20:
        raise ValueError("Too few public training answers for an explanation.")
    train = x[keep]
    values = np.asarray([y[i] for i in keep])
    penalty = selection.select_candidate(
        boosting.PENALTIES, train, values, [releases[i] for i in keep],
        [origins[i] for i in keep], boosting.fit_predict,
    )
    # Keep the recorded recipe untouched. This final fit repeats its declared parameters;
    # the recorded recipe hash and point check below guard this retrospective replay.
    model = LGBMRegressor(
        n_estimators=100, learning_rate=0.05, num_leaves=7, max_depth=3,
        min_child_samples=5, reg_lambda=penalty, n_jobs=1, verbosity=-1,
        deterministic=True, force_col_wise=True, random_state=0,
    )
    model.fit(train, values)
    booster = model.booster_
    point = float(booster.predict(current.reshape(1, -1), num_threads=1)[0])
    if not math.isfinite(expected) or not math.isclose(point, expected, abs_tol=1e-10,
                                                       rel_tol=1e-12):
        raise ValueError("Replayed point does not match the recorded forecast.")
    parts = np.asarray(booster.predict(current.reshape(1, -1), pred_contrib=True,
                                      num_threads=1))[0]
    if len(parts) != len(current) + 1 or not np.isfinite(parts).all():
        raise ValueError("Invalid native contribution output.")
    reconstructed = math.fsum(float(v) for v in parts)
    if not math.isclose(reconstructed, point, abs_tol=1e-9, rel_tol=1e-12):
        raise ValueError("Contributions do not reconstruct the forecast.")
    return {"value": point, "base_value": float(parts[-1]),
            "contributions": [float(v) for v in parts[:-1]], "penalty": penalty,
            "train_rows": len(keep), "reconstruction_error": reconstructed - point,
            "booster_sha256": hashlib.sha256(booster.model_to_string().encode()).hexdigest()}


def transform_label(target: str, feature: str) -> str:
    if feature.startswith("LAG_"):
        return "Earlier first print, in the target's unit"
    if feature == "GDP_PREV":
        return "Previous quarter growth, annualized percent"
    if feature == "UNRATE":
        return "Change in quarterly mean, percentage points" if target == "gdp" else (
            "Monthly change, percentage points")
    return "Growth of quarterly mean, annualized percent" if target == "gdp" else (
        "Monthly growth, percent")


def explain_record(record_path: Path, silver: Path) -> dict[str, Any]:
    record_hash = record_digest(record_path)
    record = json.loads(record_path.read_text(encoding="utf-8"))
    verify_inputs(record, silver)
    cutoff = datetime.fromisoformat(record["availability"]["cutoff_utc"].replace("Z", "+00:00"))
    if cutoff.tzinfo is None:
        raise ValueError("The recorded publication cutoff requires a timezone.")
    observations = available_frame(pl.read_parquet(silver / "alfred_observations.parquet"), cutoff)
    survey = available_frame(pl.read_parquet(silver / "spf_forecasts.parquet"), cutoff)
    targets = first_print_targets(observations)
    origins = build_origins(targets, survey)
    made_on = cutoff.astimezone(UTC).date()
    rows = []
    for forecast in record["forecasts"]:
        target = forecast["target"]
        names = feature_names(target)
        if target not in {"gdp", "cpi", "payrolls"} or any(n not in LABELS for n in names):
            raise ValueError("Unknown forecast target or feature name.")
        period = date.fromisoformat(forecast["period"])
        live = pl.DataFrame([{"target": target, "period": period, "made_on": made_on}],
                            schema=ORIGIN_SCHEMA)
        current = target_features(observations, targets, live, target).get(period)
        _, x, y, releases, made = training_panel(observations, targets, origins, target)
        if current is None or x is None or len(names) != len(current):
            raise ValueError("Cannot reconstruct the recorded feature panel.")
        parts = decompose(x, y, releases, made, current, made_on, forecast["value"])
        if parts["train_rows"] != forecast["train_rows"]:
            raise ValueError("Training row count differs from the recorded forecast.")
        contributions = parts.pop("contributions")
        features = [{"feature": name, "label": LABELS[name], "contribution": contribution,
                     "input_value": float(value) if np.isfinite(value) else None,
                     "transform": transform_label(target, name)}
                    for name, value, contribution in zip(
                        names, current, contributions, strict=True)]
        rows.append({"target": target, "period": forecast["period"], "unit": forecast["unit"],
                     **parts, "features": features})
    if {row["target"] for row in rows} != {"gdp", "cpi", "payrolls"} or len(rows) != 3:
        raise ValueError("Expected one recorded release forecast for each target.")
    verify_inputs(record, silver)
    if record_digest(record_path) != record_hash:
        raise ValueError("The source record changed while explaining it.")
    return {"schema_version": 1, "model": "lightgbm", "package_version": record["package_version"],
            "method": "native_tree_shap", "created_at_utc": datetime.now(UTC).isoformat(),
            "source_record": record_path.name, "source_record_sha256": record_hash,
            "source_record_hash_rule": "utf8_bytes_crlf_to_lf",
            "source_record_created_at_utc": record["created_at_utc"],
            "information_cutoff_utc": record["availability"]["cutoff_utc"],
            "source_sha256": record["source_sha256"], "recipe_sha256": record["recipe_sha256"],
            "explanation_recipe_sha256": digest(Path(__file__)),
            "interpretation": "Retrospective deterministic replay, not the original saved booster. "
            "Native TreeSHAP expected value plus signed contributions reconstructs each fixed "
            "forecast. These model associations are not economic causal effects.",
            "forecasts": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--silver", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit("Explanations are dated records; choose a new output path.")
    payload = explain_record(args.record, args.silver)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print(f"Saved {len(payload['forecasts'])} matched forecast explanations to {args.out}")


if __name__ == "__main__":
    main()
