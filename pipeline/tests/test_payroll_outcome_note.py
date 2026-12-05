import hashlib
import json
from pathlib import Path


def test_recorded_payroll_reasoning_is_preserved_before_the_dated_outcome_addition():
    root = Path(__file__).resolve().parents[2]
    records = [json.loads(line) for line in
               (root / "ledger/forecast_ledger.jsonl").read_text().splitlines()]
    record = next(r for r in records if r["target"] == "payrolls" and r["model_id"] == "author")
    content = (root / record["note_path"]).read_bytes()
    prefix, outcome = content.split(b"\n## 6. Outcome recorded on 5 December 2026 UTC\n", 1)
    assert hashlib.sha256(prefix).hexdigest() == record["note_sha256"]
    assert record["point_forecast"] == 100
    assert b"minus 6 thousand jobs" in outcome
    assert b"106 thousand jobs" in outcome
    assert b"https://www.bls.gov/news.release/archives/empsit_12042026.htm" in outcome
