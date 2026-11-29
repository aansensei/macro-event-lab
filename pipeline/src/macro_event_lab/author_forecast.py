"""Record an author's prospective forecast with the hash of its published reasoning."""

from __future__ import annotations

import hashlib
import math
import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from macro_event_lab import ledger


def record_author_forecast(
    ledger_path: Path, *, repo_root: Path, note_path: Path, target: str,
    period: date, point: float, release_date: date, now: datetime,
) -> dict[str, Any]:
    """Append one current, finite forecast; refuse late, duplicate or unverifiable records."""
    if now.tzinfo is None:
        raise ValueError("The recording time must include a timezone.")
    now = now.astimezone(UTC)
    if target not in ("gdp", "cpi", "payrolls"):
        raise ValueError("Unknown forecast target.")
    if period.day != 1 or (target == "gdp" and period.month not in (1, 4, 7, 10)):
        raise ValueError("Use the first day of the reference month or GDP quarter.")
    if release_date <= period or now.date() >= release_date:
        raise ValueError("Record the forecast before the UTC date of its first release.")
    if not math.isfinite(point):
        raise ValueError("The point forecast must be finite.")
    root = repo_root.resolve()
    note = (root / note_path).resolve()
    if not note.is_relative_to(root / "notes") or note.suffix != ".md":
        raise ValueError("The reasoning must be a Markdown file inside notes/.")
    relative_note = note.relative_to(root).as_posix()
    if not re.fullmatch(r"notes/[a-zA-Z0-9_-]+\.md", relative_note):
        raise ValueError("Use a simple Markdown filename directly inside notes/.")
    content = note.read_bytes()
    if not content.strip():
        raise ValueError("The reasoning note is empty.")
    rows = ledger.read_ledger(ledger_path)
    if ledger.verify_ledger(rows):
        raise ValueError("The existing forecast ledger failed verification.")
    if any((r["target"], r["reference_period"], r["model_id"]) ==
           (target, period.isoformat(), "author") for r in rows):
        raise ValueError("An author forecast is already recorded for this target and period.")
    recorded = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    if rows and recorded < rows[-1]["recorded_at_utc"]:
        raise ValueError("The recording time precedes the ledger head.")
    fields = {
        "target": target, "reference_period": period.isoformat(), "model_id": "author",
        "point_forecast": round(point, 4), "as_of": now.date().isoformat(),
        "recorded_at_utc": recorded, "release_date": release_date.isoformat(),
        "note_path": relative_note,
        "note_sha256": hashlib.sha256(content).hexdigest(),
    }
    new_rows = ledger.build_rows(
        [fields], str(rows[-1]["entry_hash"]) if rows else ledger.GENESIS_HASH,
        int(rows[-1]["sequence"]) if rows else 0,
    )
    ledger.append_rows(ledger_path, new_rows)
    return new_rows[0]
