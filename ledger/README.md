# Forecast ledger

`ledger/forecast_ledger.jsonl` is an append-only JSON Lines log of live point forecasts recorded before official data releases. Each line is a single JSON object linked to the previous line by a SHA-256 hash chain, so any edit, deletion or reordering breaks verification.

## Row fields

| Field | Meaning |
| --- | --- |
| `sequence` | One-based integer position of the row in the ledger. |
| `forecast_id` | Deterministic identifier formatted as `fc_<YYYYMMDD>_<target>_<model_id>`. |
| `target` | Economic target (`gdp`, `cpi` or `payrolls`). |
| `reference_period` | Reference month or quarter start date (`YYYY-MM-01`). |
| `model_id` | Contestant identifier, including `ensemble`, `yield_ridge` and prospective `author` records. |
| `point_forecast` | Recorded point forecast rounded to four decimal places. |
| `as_of` | Information date of the forecast (`YYYY-MM-DD`). |
| `recorded_at_utc` | UTC timestamp when the row was appended (`YYYY-MM-DDTHH:MM:SSZ`). |
| `prev_hash` | SHA-256 hex digest of the preceding row, or 64 zeros on row 1. |
| `entry_hash` | SHA-256 hex digest of the row's canonical JSON excluding `entry_hash`. |

## How to verify

From the repository root, run:

```bash
python -m macro_event_lab verify-ledger
```

To verify a specific file path, pass `--file`:

```bash
python -m macro_event_lab verify-ledger --file ledger/forecast_ledger.jsonl
```

The command exits 0 and prints `OK: <N> rows` when every genesis condition, `entry_hash`, `sequence` increment, `prev_hash` link and non-decreasing `recorded_at_utc` timestamp holds. It prints `PROBLEM` lines and exits 1 if any check fails.

## One row per forecast

A forecast is recorded once for each target, reference period and contestant, the first time the daily build produces it. Later builds for the same period do not add rows, so a row shows the first forecast the project made for that period, not the latest one.

## What a row proves

A row records a forecast and its hash chain. The public commit establishes when it was published; a self-reported timestamp alone is not independent proof. The separate `ledger-track` command scores eligible rows against first published outcomes. The ledger itself ranks nobody.

## Record a forecast from a public reasoning note

From the repository root, with the ingested release calendar present:

```powershell
.\.venv\Scripts\python.exe -m macro_event_lab record-author --target payrolls --period 2026-11-01 --point 100 --note notes/2026-12-04_payrolls_november.md
.\.venv\Scripts\python.exe -m macro_event_lab verify-ledger
```

Use the author's own number and the appropriate target units. The command records current UTC time, the scheduled release date, `note_path` and `note_sha256`. These optional fields enter the same hash chain without changing any older row. It refuses empty notes, paths outside `notes/`, non-finite points, duplicates, broken chains and submissions on or after the UTC release date. Note filenames use only letters, numbers, underscores and hyphens directly inside `notes/`. There is no backdating option. Commit and push before the release; the daily workflow then exports and scores this record. A later dated post-release addition to the note does not replace the originally recorded note hash or point forecast.
