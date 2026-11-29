from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl
import pytest

from macro_event_lab import author_forecast, cli, config, ledger
from macro_event_lab.ledger_track import score_ledger

NOW = datetime(2026, 11, 28, 5, tzinfo=UTC)


@pytest.fixture
def recording(tmp_path):
    note = tmp_path / "notes" / "2026-12-04_payrolls_november.md"
    note.parent.mkdir()
    note.write_text("# My prediction\n100 thousand jobs.\n", encoding="utf-8")
    return {
        "ledger_path": tmp_path / "ledger.jsonl", "repo_root": tmp_path,
        "note_path": note.relative_to(tmp_path), "target": "payrolls",
        "period": date(2026, 11, 1), "point": 100.0,
        "release_date": date(2026, 12, 4), "now": NOW,
    }


def test_record_preserves_chain_and_scores_without_rewriting_history(recording):
    row = author_forecast.record_author_forecast(**recording)
    path = recording["ledger_path"]
    original = path.read_bytes()
    assert ledger.verify_ledger(ledger.read_ledger(path)) == []
    assert row["note_sha256"] == hashlib.sha256(
        (recording["repo_root"] / recording["note_path"]).read_bytes()
    ).hexdigest()
    assert row["as_of"] == "2026-11-28"
    pending = score_ledger([row], [])
    assert pending["author_forecasts"][0]["status"] == "pending"
    actual = [{"target": "payrolls", "reference_period": "2026-11-01",
               "release_date": "2026-12-04", "first_print": 130}]
    scored = score_ledger([row], actual)
    assert scored["summary"][0]["mae"] == 30
    assert scored["author_forecasts"][0]["status"] == "scored"
    with pytest.raises(ValueError, match="already recorded"):
        author_forecast.record_author_forecast(**recording)
    assert path.read_bytes() == original
    tampered = [{**row, "note_sha256": "0" * 64}]
    assert ledger.verify_ledger(tampered)[0]["code"] == "HASH_MISMATCH"


@pytest.mark.parametrize(("changes", "message"), [
    ({"point": float("nan")}, "finite"), ({"point": float("inf")}, "finite"),
    ({"target": "unknown"}, "target"), ({"period": date(2026, 11, 2)}, "first day"),
    ({"target": "gdp", "period": date(2026, 11, 1)}, "quarter"),
    ({"now": datetime(2026, 12, 4, tzinfo=UTC)}, "before"),
    ({"now": datetime(2026, 12, 5, tzinfo=UTC)}, "before"),
    ({"now": datetime(2026, 11, 28)}, "timezone"),
    ({"note_path": Path("../outside.md")}, "inside notes"),
    ({"note_path": Path("notes/reason.txt")}, "Markdown"),
])
def test_invalid_input_never_creates_a_ledger(recording, changes, message):
    with pytest.raises(ValueError, match=message):
        author_forecast.record_author_forecast(**(recording | changes))
    assert not recording["ledger_path"].exists()


@pytest.mark.parametrize("name", ["nested/reason.md", "forecast with spaces.md", "forecast.1.md"])
def test_note_paths_must_be_readable_by_the_public_track_record(recording, name):
    relative = Path("notes") / name
    note = recording["repo_root"] / relative
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("Forecast: 100", encoding="utf-8")
    with pytest.raises(ValueError, match="directly inside notes"):
        author_forecast.record_author_forecast(**(recording | {"note_path": relative}))
    assert not recording["ledger_path"].exists()


def test_empty_note_invalid_chain_and_reversed_clock_are_rejected(recording):
    note = recording["repo_root"] / recording["note_path"]
    note.write_text(" ")
    with pytest.raises(ValueError, match="empty"):
        author_forecast.record_author_forecast(**recording)
    note.write_text("Forecast: 100")
    author_forecast.record_author_forecast(**recording)
    with pytest.raises(ValueError, match="precedes"):
        author_forecast.record_author_forecast(**(recording | {
            "target": "cpi", "now": datetime(2026, 11, 27, tzinfo=UTC),
        }))
    path = recording["ledger_path"]
    path.write_text(path.read_text().replace('"point_forecast":100.0', '"point_forecast":999.0'))
    original = path.read_bytes()
    with pytest.raises(ValueError, match="verification"):
        author_forecast.record_author_forecast(**recording)
    assert path.read_bytes() == original


def test_cli_uses_calendar_and_has_no_backdating_argument(recording, monkeypatch, capsys):
    root = recording["repo_root"]
    paths = config.Paths(root / "data")
    paths.silver.mkdir(parents=True)
    pl.DataFrame({"release": ["employment_situation"], "release_date": [date(2099, 12, 4)],
                  "release_ts": [datetime(2099, 12, 4, 13, 30, tzinfo=UTC)]}).write_parquet(
                      paths.silver / "release_calendar.parquet")
    monkeypatch.setattr(config, "get_paths", lambda: paths)
    monkeypatch.setattr(config, "REPO_ROOT", root)
    args = ["record-author", "--target", "payrolls", "--period", "2099-11-01",
            "--point", "100", "--note", str(recording["note_path"]),
            "--file", str(recording["ledger_path"])]
    cli.main(args)
    row = ledger.read_ledger(recording["ledger_path"])[0]
    assert row["release_date"] == "2099-12-04"
    assert "Commit and push" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="already recorded"):
        cli.main(args)
    with pytest.raises(SystemExit):
        cli.main(args + ["--recorded-at", "2026-11-01T00:00:00Z"])
