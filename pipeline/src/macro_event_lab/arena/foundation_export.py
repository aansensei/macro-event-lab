"""Validate pinned foundation results and add them without recomputing existing forecasts."""

from __future__ import annotations

import math
from datetime import date
from typing import Any

import polars as pl

from macro_event_lab.arena import boosting, calibration, conformal, metrics
from macro_event_lab.arena.foundation import SPECS, context_jobs
from macro_event_lab.arena.harness import FORECAST_SCHEMA, add_intervals


def clean_crps(forecasts: pl.DataFrame, cutoff: date) -> dict[str, tuple[int, float | None]]:
    """Score post-cutoff distributions with the full public residual history at each origin."""
    result = {}
    for (target,), group in forecasts.group_by("target"):
        ordered = group.sort("period").to_dicts()
        scores = []
        for index, row in enumerate(ordered):
            if row["made_on"] <= cutoff:
                continue
            residuals = calibration._public_residuals(ordered, index)
            if len(residuals) < conformal.WINDOW:
                continue
            score = metrics.crps_sample(
                [row["value"] + err for err in residuals[-conformal.WINDOW:]], row["actual"],
            )
            if score is not None:
                scores.append(score)
        result[target] = (len(scores), round(sum(scores) / len(scores), 4) if scores else None)
    return result


def add_foundations(
    payload: dict[str, Any], targets: pl.DataFrame, origins: pl.DataFrame,
    results: list[dict[str, Any]], observations: pl.DataFrame | None = None,
) -> dict[str, Any]:
    """Reject changed inputs and report full and post-proxy windows separately."""
    from macro_event_lab.arena.export import _calibration, _regimes, _scores

    truth = {(r["target"], r["period"].isoformat()): r for r in targets.iter_rows(named=True)}
    by_period = {(r["target"], r["period"]): r for r in payload["forecasts"]}
    baseline = []
    for key, row in by_period.items():
        if row["values"].get("naive") is None:
            continue
        actual = truth[key]
        baseline.append({"target": key[0], "period": actual["period"], "contestant": "naive",
                         "made_on": date.fromisoformat(row["made_on"]),
                         "value": row["values"]["naive"], "actual": actual["first_print"],
                         "release_date": actual["release_date"], "lo": None, "hi": None})
    seen_models = set()
    for result in results:
        model = result["model"]
        if model in seen_models:
            raise ValueError("Duplicate foundation model result.")
        seen_models.add(model)
        is_foundation = model in SPECS
        spec = SPECS[model] if is_foundation else boosting.SPEC
        if not is_foundation:
            if model != "lightgbm" or observations is None:
                raise ValueError("Unknown optional model or missing indicator observations.")
            expected = {(j["target"], j["period"], j["made_on"]): j
                        for j in boosting.context_jobs(observations, targets, origins)}
        else:
            expected = {(j["target"], j["period"], j["made_on"]): j
                        for j in context_jobs(targets, origins)}
        name = spec["contestant"]
        if (result.get("schema_version") != 1 or result.get("revision") != spec["revision"]
                or result.get("model_id") != spec["model_id"]
                or result.get("cutoff") != spec["cutoff"]
                or result.get("point_rule") != ("median" if is_foundation else "conditional_mean")
                or result.get("package_version") != spec["version"]):
            raise ValueError("Foundation result metadata does not match the pinned experiment.")
        seen = set()
        rows = []
        for row in result["rows"]:
            key = (row["target"], row["period"], row["made_on"])
            job = expected.get(key)
            if key in seen or job is None or row["context_sha256"] != job["context_sha256"]:
                raise ValueError("Foundation origin context is duplicate, unknown or changed.")
            seen.add(key)
            if not isinstance(row["value"], (int, float)) or not math.isfinite(row["value"]):
                raise ValueError("Foundation points must be finite numbers.")
            actual = truth[(row["target"], row["period"])]
            rows.append({"target": row["target"], "period": actual["period"], "contestant": name,
                         "made_on": date.fromisoformat(row["made_on"]), "value": row["value"],
                         "actual": actual["first_print"], "release_date": actual["release_date"],
                         "lo": None, "hi": None})
        if not rows:
            raise ValueError("A foundation result must contain actual forecasts.")
        frame = add_intervals(pl.DataFrame(baseline + rows, schema=FORECAST_SCHEMA, orient="row"))
        own = frame.filter(pl.col("contestant") == name)
        for row in own.iter_rows(named=True):
            entry = by_period[(row["target"], row["period"].isoformat())]
            entry["values"][name] = round(row["value"], 4)
            if row["lo"] is not None:
                entry["intervals"][name] = {"level": 0.9, "lo": round(row["lo"], 4),
                                            "hi": round(row["hi"], 4)}
        full = [r for r in _scores(frame) if r["contestant"] == name and r["window"] == "all"]
        cutoff = date.fromisoformat(spec["cutoff"]) if is_foundation else date.min
        clean = [r for r in _scores(frame.filter(
            (pl.col("contestant") != name) | (pl.col("made_on") > cutoff)
        )) if r["contestant"] == name and r["window"] == "clean"]
        clean_targets = {r["target"] for r in clean}
        clean.extend({"target": r["target"], "contestant": name, "window": "clean", "n": 0,
                      "mae": None, "rmse": None, "coverage_90": None, "dm_vs_naive_p": None}
                     for r in full if r["target"] not in clean_targets)
        distributions = clean_crps(own, cutoff)
        for row in clean:
            n, crps = distributions[row["target"]]
            row["crps_n"], row["crps"] = n or None, crps
        payload["scores"].extend(full + clean)
        payload.setdefault("regimes", []).extend(
            r for r in _regimes(frame) if r["contestant"] == name)
        payload.setdefault("calibration", []).extend(
            r for r in _calibration(frame) if r["contestant"] == name)
        payload["contestants"].append({"id": name, "label": spec["label"],
            "kind": "foundation" if is_foundation else "classical",
            "note": ("Zero-shot median from public first prints. The clean window uses the first "
                     "public repository date as a proxy, not proof of no training overlap.")
                    if is_foundation else "Small gradient-boosted trees on the public indicator "
                    "panel, with the L2 penalty selected by an inner walk forward."})
        if is_foundation:
            before = own.filter(pl.col("made_on") <= cutoff).height
            payload["leakage"].append({"contestant": name, "cutoff_rule": "weights_release_date",
                "cutoff": spec["cutoff"], "n_before": before, "n_after": own.height - before,
                "rmse_before": None, "rmse_after": None})
    return payload
