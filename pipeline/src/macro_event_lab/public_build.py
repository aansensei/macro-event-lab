"""Public edition build: tables and website files from ALFRED alone, never from Kalshi.

The public website shows revisions and the GDP nowcast. Both come from ALFRED vintages, which
are public US government data, so this build can run on a schedule anywhere (a CI runner has no
Kalshi archive at all) and its output folder can be published as it is.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import polars as pl

from macro_event_lab.arena.export import write_arena
from macro_event_lab.briefing import write_briefing
from macro_event_lab.build import build_silver
from macro_event_lab.config import Paths
from macro_event_lab.first_release import revisions
from macro_event_lab.monitoring import write_monitoring
from macro_event_lab.nowcast import coefficient_table, live_nowcast, nowcast_rows, walk_forward
from macro_event_lab.nowcast_export import export_nowcast
from macro_event_lab.open_data import write_open_data
from macro_event_lab.public_validation import validate_public_inputs
from macro_event_lab.run_manifest import write_manifest
from macro_event_lab.status_export import build_status
from macro_event_lab.tableau_export import write_tableau_bundle
from macro_event_lab.web_export import _write_json, revisions_payload

# the only files the public website reads; anything else in the folder is a mistake
PUBLIC_FILES = (
    "revisions.json",
    "nowcast.json",
    "status.json",
    "arena.json",
    "briefing.json",
    "calendar.ics",
    "feed.xml",
    "arena_forecasts.parquet",
    "arena_scores.parquet",
    "revisions.parquet",
    "arena_forecasts.csv",
    "arena_scores.csv",
    "revisions.csv",
    "monitoring.json",
    "monitoring.csv",
    "run_manifest.json",
    "tableau_starter.zip",
)


def public_dir(paths: Paths) -> Path:
    return paths.root / "web_public"


def build_public(
    paths: Paths, today: date | None = None, model_results_dir: Path | None = None,
) -> dict[str, int]:
    """Rebuild silver, the ALFRED gold tables and the public website files.

    Returns row counts. `today` sets the information date of the live nowcast.
    """
    build_silver(paths)
    validate_public_inputs(paths.silver)
    observations = pl.read_parquet(paths.silver / "alfred_observations.parquet")
    paths.gold.mkdir(parents=True, exist_ok=True)
    rev = revisions(observations)
    rows = nowcast_rows(observations)
    tables = {
        "revisions": rev,
        "gdp_nowcast": walk_forward(rows),
        "gdp_nowcast_coefs": coefficient_table(rows),
    }
    for name, df in tables.items():
        df.write_parquet(paths.gold / f"{name}.parquet", compression="zstd")
    out = public_dir(paths)
    _write_json(out / "revisions.json", revisions_payload(rev))
    live = live_nowcast(observations, today or date.today())
    export_nowcast(paths, out_dir=out, live=live)
    information_date = today or date.today()
    write_arena(paths, information_date, out_dir=out, model_results_dir=model_results_dir)
    write_briefing(paths, information_date, out_dir=out)
    write_open_data(out)
    write_monitoring(out, paths.silver, model_results_dir)
    write_tableau_bundle(out)
    write_manifest(paths.silver, out, information_date.isoformat())
    _write_json(out / "status.json", build_status(paths, information_date))
    return {name: df.height for name, df in tables.items()} | {"live": int(live is not None)}
