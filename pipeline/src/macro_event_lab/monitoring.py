"""Rolling error and interval coverage of each contestant, following the dated protocol note."""

from __future__ import annotations

import csv
import io
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from macro_event_lab import study
from macro_event_lab.arena import metrics

SCHEMA_VERSION = 1
LEVEL = 0.9
# a window holds five years of quarters or three years of months of one contestant's own forecasts
WINDOWS = {"gdp": 20, "cpi": 36, "payrolls": 36}
DIGITS = 4
CSV_COLUMNS = (
    "target", "contestant", "kind", "start", "end", "n", "rmse", "mae", "naive_rmse",
    "naive_mae", "coverage_90", "coverage_90_lo", "coverage_90_hi", "mean_width", "flagged",
)


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), DIGITS)


def error_windows(
    points: list[dict[str, Any]], naive: dict[str, float], size: int,
) -> list[dict[str, Any]]:
    """Errors of every full window of consecutive scored periods, oldest first. `points` holds
    period, value and actual in period order; `naive` maps a period to the naive forecast."""
    rows = []
    for end in range(size, len(points) + 1):
        window = points[end - size : end]
        errors = [p["actual"] - p["value"] for p in window]
        matched = [p["actual"] - naive[p["period"]] for p in window if p["period"] in naive]
        full = len(matched) == size
        rows.append({
            "start": window[0]["period"], "end": window[-1]["period"], "n": size,
            "rmse": _round(metrics.rmse(errors)), "mae": _round(metrics.mae(errors)),
            "naive_rmse": _round(metrics.rmse(matched)) if full else None,
            "naive_mae": _round(metrics.mae(matched)) if full else None,
        })
    return rows


def coverage_windows(points: list[dict[str, Any]], size: int) -> list[dict[str, Any]]:
    """Coverage of every full window of consecutive periods that have an interval. A window is
    flagged when even the upper end of its Wilson interval stays below the nominal level."""
    banded = [p for p in points if p.get("lo") is not None and p.get("hi") is not None]
    rows = []
    for end in range(size, len(banded) + 1):
        window = banded[end - size : end]
        hits = sum(metrics.inside(p["actual"], p["lo"], p["hi"]) for p in window)
        low, high = metrics.wilson_interval(hits, size)
        rows.append({
            "start": window[0]["period"], "end": window[-1]["period"], "n": size,
            "coverage_90": _round(hits / size), "coverage_90_lo": _round(low),
            "coverage_90_hi": _round(high),
            "mean_width": _round(sum(p["hi"] - p["lo"] for p in window) / size),
            "flagged": high < LEVEL,
        })
    return rows


def series_points(arena: dict[str, Any]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """The scored forecasts of each target and contestant in period order."""
    points: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in sorted(arena["forecasts"], key=lambda r: (r["target"], r["period"])):
        if row.get("actual") is None:
            continue
        for name, value in row["values"].items():
            if value is None:
                continue
            band = row.get("intervals", {}).get(name) or {}
            points[(row["target"], name)].append({
                "period": row["period"], "value": value, "actual": row["actual"],
                "lo": band.get("lo"), "hi": band.get("hi"),
            })
    return points


def build_monitoring(arena: dict[str, Any]) -> dict[str, Any]:
    """The monitoring file of the website, computed from the published arena forecasts."""
    points = series_points(arena)
    order = {c["id"]: i for i, c in enumerate(arena["contestants"])}
    series = []
    for (target, name) in sorted(points, key=lambda k: (k[0], order.get(k[1], len(order)), k[1])):
        size = WINDOWS[target]
        naive = {p["period"]: p["value"] for p in points.get((target, "naive"), [])}
        series.append({
            "target": target, "contestant": name, "window": size,
            "errors": error_windows(points[(target, name)], naive, size),
            "coverage": coverage_windows(points[(target, name)], size),
        })
    return {
        "schema_version": SCHEMA_VERSION, "information_date": arena["information_date"],
        "level": LEVEL, "windows": WINDOWS, "series": series,
    }


def monitoring_csv(payload: dict[str, Any]) -> str:
    """One line per window, error windows first and coverage windows after them."""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for item in payload["series"]:
        for kind, rows in (("error", item["errors"]), ("coverage", item["coverage"])):
            for row in rows:
                cells = {"target": item["target"], "contestant": item["contestant"], "kind": kind}
                cells.update({k: ("" if v is None else v) for k, v in row.items()})
                if "flagged" in row:
                    cells["flagged"] = "true" if row["flagged"] else "false"
                writer.writerow(cells)
    return out.getvalue()


def write_monitoring(
    out_dir: Path, silver: Path | None = None, results_dir: Path | None = None,
) -> dict[str, Any]:
    """Read arena.json in the folder and write monitoring.json and monitoring.csv beside it.
    The saved study points are scored only when their input panels can be checked."""
    arena = json.loads((out_dir / "arena.json").read_text(encoding="utf-8"))
    payload = build_monitoring(arena)
    saved = silver is not None and results_dir is not None and any(
        (results_dir / name).exists() for name in study.FILES.values())
    contexts = study.context_map(study.study_inputs(silver)) if saved else {}
    payload["studies"] = study.build_studies(arena, results_dir if saved else None, contexts)
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False) + "\n"
    (out_dir / "monitoring.json").write_text(text, encoding="utf-8")
    (out_dir / "monitoring.csv").write_text(monitoring_csv(payload), encoding="utf-8", newline="")
    return payload
