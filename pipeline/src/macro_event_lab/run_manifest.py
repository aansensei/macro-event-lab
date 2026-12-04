"""A record of one public build: versions, model constants and content hashes of its inputs."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import polars as pl

from macro_event_lab import monitoring, nowcast
from macro_event_lab.arena import boosting, conformal, contestants

SCHEMA_VERSION = 1
PACKAGES = ("numpy", "polars", "duckdb", "httpx", "pyarrow", "pandera")
INPUT_TABLES = ("alfred_observations", "spf_forecasts", "release_calendar")


def model_constants() -> dict[str, Any]:
    """The tuning grids and fixed settings, read from the code that uses them."""
    return {
        "ridge_penalties": list(nowcast.LAMBDAS),
        "minimum_training_rows": nowcast.MIN_TRAIN,
        "inner_walk_forward_steps": nowcast.INNER,
        "factor_counts": list(contestants.FACTOR_COUNTS),
        "factor_penalties": list(contestants.FACTOR_PENALTIES),
        "tree_penalties": list(boosting.PENALTIES),
        "ar_maximum_lag": contestants.MAX_AR_LAG,
        "interval_level": conformal.LEVEL,
        "interval_window": conformal.WINDOW,
        "monitoring_windows": dict(monitoring.WINDOWS),
    }


def table_hash(frame: pl.DataFrame) -> str:
    """A hash of the rows and column names that does not depend on row order or file encoding."""
    columns = sorted(frame.columns)
    lines = sorted(
        json.dumps([row[c] for c in columns], default=str, separators=(",", ":"))
        for row in frame.iter_rows(named=True)
    )
    digest = hashlib.sha256(json.dumps(columns).encode())
    for line in lines:
        digest.update(b"\n" + line.encode())
    return digest.hexdigest()


def score_hash(scores: list[dict[str, Any]]) -> str:
    text = json.dumps(scores, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode()).hexdigest()


def package_versions() -> dict[str, str]:
    found = {}
    for name in PACKAGES:
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            continue
    return found


def source_commit(environ: dict[str, str] | None = None) -> str | None:
    """The commit the build runner reports, only when it looks like a full commit hash."""
    value = (os.environ if environ is None else environ).get("GITHUB_SHA", "")
    return value if re.fullmatch(r"[0-9a-f]{40}", value) else None


def build_manifest(
    silver: Path, arena: dict[str, Any], information_date: str,
    built_at: datetime | None = None, environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    inputs = []
    for name in INPUT_TABLES:
        path = silver / f"{name}.parquet"
        if not path.exists():
            continue
        frame = pl.read_parquet(path)
        inputs.append({"table": name, "rows": frame.height, "sha256": table_hash(frame)})
    moment = (built_at or datetime.now(UTC)).astimezone(UTC)
    return {
        "schema_version": SCHEMA_VERSION,
        "built_at_utc": moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "information_date": information_date,
        "source_commit": source_commit(environ),
        "python": platform.python_version(),
        "packages": package_versions(),
        "constants": model_constants(),
        "inputs": inputs,
        "scores": {"rows": len(arena["scores"]), "sha256": score_hash(arena["scores"])},
    }


def write_manifest(silver: Path, out_dir: Path, information_date: str) -> dict[str, Any]:
    arena = json.loads((out_dir / "arena.json").read_text(encoding="utf-8"))
    payload = build_manifest(silver, arena, information_date)
    text = json.dumps(payload, indent=2, allow_nan=False) + "\n"
    (out_dir / "run_manifest.json").write_text(text, encoding="utf-8")
    return payload
