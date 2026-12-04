"""Package the public CSV exports and their import guide without recalculating results."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from macro_event_lab.monitoring import CSV_COLUMNS
from macro_event_lab.open_data import FORECAST_HEADER, REVISIONS_HEADER, SCORE_HEADER

TABLEAU_FILES = {
    "arena_forecasts.csv": FORECAST_HEADER,
    "arena_scores.csv": SCORE_HEADER,
    "revisions.csv": REVISIONS_HEADER,
    "monitoring.csv": CSV_COLUMNS,
}


def write_tableau_bundle(out_dir: Path) -> Path:
    """Write a reproducible archive of the existing public tables with hashes and row counts."""
    arena = json.loads((out_dir / "arena.json").read_text(encoding="utf-8"))
    information_date = date.fromisoformat(arena["information_date"]).isoformat()
    contents = {}
    entries = []
    for name, header in TABLEAU_FILES.items():
        path = out_dir / name
        if path.is_symlink():
            raise ValueError(f"Public export must be a regular file: {name}")
        raw = path.read_bytes()
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
        if next(rows, None) != list(header):
            raise ValueError(f"Unexpected public export columns: {name}")
        count = 0
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"Unexpected public export row width: {name}")
            count += 1
        contents[name] = raw
        entries.append({
            "file": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "rows": count, "columns": list(header),
        })
    guide = (Path(__file__).parent / "templates" / "tableau.md").read_bytes()
    contents["README.md"] = guide
    contents["manifest.json"] = (json.dumps({
        "schema_version": 1, "information_date": information_date, "files": entries,
        "guide_sha256": hashlib.sha256(guide).hexdigest(),
    }, indent=2, allow_nan=False) + "\n").encode("utf-8")
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in contents.items():
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
    target = out_dir / "tableau_starter.zip"
    target.write_bytes(buffer.getvalue())
    return target
