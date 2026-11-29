"""Isolated, pinned zero-shot inference over point-in-time first-print contexts."""

from __future__ import annotations

import hashlib
import json
import math
import platform
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from macro_event_lab.arena.targets import add_months

CONTEXT = 512
MIN_CONTEXT = 20
BATCH_SIZE = 8
SPECS = {
    "chronos2": {
        "contestant": "foundation_a", "label": "Chronos-2", "model_id": "amazon/chronos-2",
        "revision": "29ec3766d36d6f73f0696f85560a422f50e8498c", "cutoff": "2025-10-30",
        "package": "chronos-forecasting", "version": "2.3.2",
    },
    "timesfm25": {
        "contestant": "foundation_b", "label": "TimesFM 2.5",
        "model_id": "google/timesfm-2.5-200m-pytorch",
        "revision": "1d952420fba87f3c6dee4f240de0f1a0fbc790e3", "cutoff": "2025-09-02",
        "package": "timesfm", "version": "2.0.2",
    },
}


def context_jobs(targets: pl.DataFrame, origins: pl.DataFrame) -> list[dict[str, Any]]:
    """Keep regular calendar positions, missing values and only already released first prints."""
    jobs = []
    for origin in origins.sort("target", "period").iter_rows(named=True):
        target, period, made_on = origin["target"], origin["period"], origin["made_on"]
        known = targets.filter(
            (pl.col("target") == target) & (pl.col("period") < period)
            & (pl.col("release_date") <= made_on)
        ).sort("period")
        if known.height < MIN_CONTEXT:
            continue
        step = 3 if target == "gdp" else 1
        values = dict(zip(known["period"], known["first_print"], strict=True))
        first = max(known["period"].min(), add_months(period, -step * CONTEXT))
        periods = []
        while first < period:
            periods.append(first)
            first = add_months(first, step)
        history = [values.get(p) for p in periods]
        if not history or history[-1] is None:
            continue
        if any(v is not None and not math.isfinite(v) for v in history):
            raise ValueError("Foundation contexts need finite observations or missing values.")
        payload = {"periods": [p.isoformat() for p in periods], "values": history}
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False,
                                          separators=(",", ":")).encode()).hexdigest()
        jobs.append({"target": target, "period": period.isoformat(),
                     "made_on": made_on.isoformat(), "context_sha256": digest,
                     "history": history})
    return jobs


def checkpoint_manifest(model: str, checkpoint: Path) -> dict[str, Any]:
    """Verify the local pinned checkpoint instead of resolving a mutable remote model name."""
    spec = SPECS[model]
    manifest = json.loads((checkpoint / "manifest.json").read_text(encoding="utf-8"))
    if manifest["model_id"] != spec["model_id"] or manifest["revision"] != spec["revision"]:
        raise ValueError("The checkpoint does not match the pinned model revision.")
    for name in ("config.json", "model.safetensors"):
        with (checkpoint / name).open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != manifest["sha256"][name]:
                raise ValueError(f"The checkpoint hash is invalid: {name}")
    return manifest


def load_predictor(model: str, checkpoint: Path) -> Callable[[list[np.ndarray]], list[float]]:
    """Load only local weights; foundation dependencies never enter the default pipeline."""
    spec = SPECS[model]
    if version(spec["package"]) != spec["version"]:
        raise ValueError(f"Install {spec['package']}=={spec['version']} in the model environment.")
    import torch

    torch.set_num_threads(2)
    if model == "chronos2":
        from chronos import Chronos2Pipeline

        pipeline = Chronos2Pipeline.from_pretrained(
            str(checkpoint), device_map="cpu", local_files_only=True,
        )

        def predict(inputs: list[np.ndarray]) -> list[float]:
            quantiles, _ = pipeline.predict_quantiles(
                inputs, prediction_length=1, quantile_levels=[0.5],
                batch_size=BATCH_SIZE, context_length=CONTEXT, cross_learning=False,
            )
            return [float(q[0, 0, 0].item()) for q in quantiles]

        return predict
    import timesfm

    pipeline = timesfm.TimesFM_2p5_200M_torch.from_pretrained(
        str(checkpoint), local_files_only=True,
    )
    pipeline.compile(timesfm.ForecastConfig(
        max_context=CONTEXT, max_horizon=128, per_core_batch_size=BATCH_SIZE,
        normalize_inputs=True, infer_is_positive=False, force_flip_invariance=True,
        use_continuous_quantile_head=True, fix_quantile_crossing=True,
    ))

    def predict(inputs: list[np.ndarray]) -> list[float]:
        _, quantiles = pipeline.forecast(horizon=1, inputs=inputs)
        # Channel zero is the mean; channels one through nine are quantiles .1 through .9.
        return [float(q[0, 5]) for q in quantiles]

    return predict


def predict_jobs(
    jobs: list[dict[str, Any]], predict: Callable[[list[np.ndarray]], list[float]],
) -> list[dict[str, Any]]:
    """Batch independent contexts, reject incomplete results and keep full point precision."""
    rows = []
    for start in range(0, len(jobs), BATCH_SIZE):
        batch = jobs[start:start + BATCH_SIZE]
        values = predict([np.asarray(j["history"], dtype=np.float32) for j in batch])
        if len(values) != len(batch) or any(not math.isfinite(v) for v in values):
            raise ValueError("The foundation model returned incomplete or non-finite predictions.")
        rows.extend({k: v for k, v in job.items() if k != "history"} | {"value": float(value)}
                    for job, value in zip(batch, values, strict=True))
    return rows


def run_model(
    model: str, checkpoint: Path, targets: pl.DataFrame, origins: pl.DataFrame,
    *, limit: int | None = None,
) -> dict[str, Any]:
    """Run a reproducible local experiment, recording checkpoint, package and context hashes."""
    manifest = checkpoint_manifest(model, checkpoint)
    jobs = context_jobs(targets, origins)
    if limit is not None:
        if limit < 1:
            raise ValueError("The smoke limit must be positive.")
        jobs = jobs[-limit:]
    if not jobs:
        raise ValueError("No foundation context has enough published history.")
    predict = load_predictor(model, checkpoint)
    rows = predict_jobs(jobs, predict)
    spec = SPECS[model]
    return {"schema_version": 1, "model": model, "model_id": spec["model_id"],
            "revision": spec["revision"], "checkpoint_sha256": manifest["sha256"],
            "package_version": version(spec["package"]), "context_length": CONTEXT,
            "runtime": {"python": platform.python_version(), "numpy": version("numpy"),
                        "torch": version("torch")},
            "point_rule": "median", "cutoff_rule": "weights_release_date",
            "cutoff": spec["cutoff"], "training_cutoff_published": False,
            "created_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "rows": rows}
