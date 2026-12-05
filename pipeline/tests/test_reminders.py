import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from macro_event_lab import reminders as r

NOW = datetime(2026, 12, 11, 15, tzinfo=UTC)


@pytest.fixture
def inputs(tmp_path):
    (tmp_path / "notes").mkdir()
    status = {"generated_at": NOW.isoformat(), "sources": [{"id": "alfred", "is_fresh": True}]}
    track = {"schema_version": 1, "scored": [
        {"target": "cpi", "reference_period": "2026-11-01", "release_date": "2026-12-10",
         "recorded_at_utc": "2026-11-28T06:55:48Z", "model_id": model,
         "forecast": point, "actual": .2} for model, point in [("author", .3), ("ridge", .25)]
    ]}
    return track, status, {"schema_version": 1, "reviews": []}, tmp_path


def make_plan(inputs):
    track, status, reviews, root = inputs
    return r.plan(track, status, reviews, root=root, owner="aansensei", now=NOW)


def acknowledge(inputs):
    _, _, reviews, root = inputs
    note = root / "notes/cpi_review.md"
    note.write_text("# CPI review\n\nThe first estimate was compared with the recorded forecast.\n")
    reviews["reviews"] = [{"target": "cpi", "reference_period": "2026-11-01",
        "release_date": "2026-12-10", "first_print": .2, "note_path": "notes/cpi_review.md",
        "note_sha256": hashlib.sha256(note.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "reviewed_at_utc": "2026-12-11T10:00:00Z"}]


def test_one_stable_task_per_observed_release_across_models(inputs):
    actions = make_plan(inputs)
    assert len(actions) == 1
    assert "@aansensei" in actions[0]["body"]
    assert "author | 0.3 | 0.1000" in actions[0]["body"]
    assert "percent m/m" in actions[0]["body"]
    track, status, reviews, root = inputs
    later = r.plan(track, status, reviews, root=root, owner="aansensei", now=NOW+timedelta(hours=1))
    assert later == actions


@pytest.mark.parametrize("mutation", [
    lambda row: row.update(actual=float("nan")),
    lambda row: row.update(forecast=True),
    lambda row: row.update(model_id="@someone"),
    lambda row: row.update(recorded_at_utc="2026-12-10T01:00:00Z"),
    lambda row: row.update(release_date="2026-12-12"),
    lambda row: row.update(reference_period="2026-11-02"),
])
def test_invalid_or_not_yet_observed_values_stop_all_notifications(inputs, mutation):
    mutation(inputs[0]["scored"][1])
    with pytest.raises(ValueError):
        make_plan(inputs)


def test_pending_schedule_never_implies_an_actual_release(inputs):
    inputs[0]["scored"] = []
    inputs[0]["pending"] = [{"target": "cpi", "reference_period": "2026-11-01", "rows": 2}]
    assert make_plan(inputs) == []


def test_conflicting_first_estimates_and_duplicate_models_are_rejected(inputs):
    inputs[0]["scored"][1]["actual"] = .25
    with pytest.raises(ValueError, match="Conflicting"):
        make_plan(inputs)
    inputs[0]["scored"][1] = deepcopy(inputs[0]["scored"][0])
    with pytest.raises(ValueError, match="duplicate"):
        make_plan(inputs)


@pytest.mark.parametrize("change", ["old", "future", "stale_source"])
def test_unavailable_or_stale_exports_cannot_issue_release_alerts(inputs, change):
    if change == "old":
        inputs[1]["generated_at"] = (NOW-timedelta(hours=49)).isoformat()
    elif change == "future":
        inputs[1]["generated_at"] = (NOW+timedelta(seconds=1)).isoformat()
    else:
        inputs[1]["sources"][0]["is_fresh"] = False
    with pytest.raises(ValueError):
        make_plan(inputs)


def test_only_a_matching_published_review_can_complete_the_task(inputs):
    acknowledge(inputs)
    assert make_plan(inputs)[0]["kind"] == "reviewed"
    inputs[2]["reviews"][0]["first_print"] = .4
    with pytest.raises(ValueError, match="different first estimate"):
        make_plan(inputs)
    inputs[2]["reviews"][0]["first_print"] = .2
    (inputs[3] / "notes/cpi_review.md").write_text("Changed")
    with pytest.raises(ValueError, match="hash"):
        make_plan(inputs)


class FakeGitHub:
    def __init__(self, rows=None):
        self.rows = rows or []
        for row in self.rows:
            row.setdefault("user", {"login": "github-actions[bot]"})
        self.writes = []

    def issues(self):
        return list(self.rows)

    def call(self, method, path, payload):
        self.writes.append((method, path, payload))
        if method == "POST":
            row = {"number": len(self.rows)+1, "state": "open",
                   "user": {"login": "github-actions[bot]"}, **payload}
            self.rows.append(row)
            return row
        row = next(row for row in self.rows if path == f"issues/{row['number']}")
        row.update(payload)
        return row


def test_repeated_runs_create_once_then_a_matching_review_closes_once(inputs):
    api = FakeGitHub()
    r.synchronize(api, make_plan(inputs))
    api.rows[0]["body"] = api.rows[0]["body"].replace("- [ ] Check", "- [x] Check")
    r.synchronize(api, make_plan(inputs))
    assert len(api.writes) == 1
    assert "- [x] Check" in api.rows[0]["body"]
    acknowledge(inputs)
    r.synchronize(api, make_plan(inputs))
    r.synchronize(api, make_plan(inputs))
    assert len(api.writes) == 2
    assert api.rows[0]["state"] == "closed"
    assert "cpi_review" in api.rows[0]["body"]


def test_manual_dismissal_is_respected_and_completed_reviews_do_not_create_tasks(inputs):
    action = make_plan(inputs)[0]
    api = FakeGitHub([{"number": 1, "state": "closed", "body": action["body"]}])
    r.synchronize(api, [action])
    assert api.writes == []
    acknowledge(inputs)
    api = FakeGitHub()
    r.synchronize(api, make_plan(inputs))
    assert api.writes == []


def test_an_untrusted_issue_cannot_suppress_a_real_notification(inputs):
    action = make_plan(inputs)[0]
    api = FakeGitHub([{"number": 1, "state": "closed", "body": action["body"],
                       "user": {"login": "stranger"}}])
    r.synchronize(api, [action])
    assert len(api.writes) == 1
    assert api.writes[0][0] == "POST"


def test_monitor_problem_is_deduplicated_and_does_not_duplicate_build_alerts():
    api = FakeGitHub()
    r.report_problem(api, "aansensei")
    r.report_problem(api, "aansensei")
    assert len(api.writes) == 1
    r.synchronize(api, [])
    assert api.rows[0]["state"] == "closed"
    build = FakeGitHub([{"number": 3, "state": "open", "title": "Daily build problem"}])
    r.report_problem(build, "aansensei")
    assert build.writes == []


def test_dry_run_has_no_github_writes(inputs, monkeypatch, capsys):
    for name, value in (("track", inputs[0]), ("status", inputs[1]), ("reviews", inputs[2])):
        path = inputs[3] / ("notes/reviews.json" if name == "reviews" else f"{name}.json")
        path.write_text(json.dumps(value))
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    monkeypatch.setattr(r, "datetime", Clock)
    monkeypatch.setattr("sys.argv", ["reminders", "--root", str(inputs[3]),
        "--track", str(inputs[3]/"track.json"), "--status", str(inputs[3]/"status.json")])
    monkeypatch.setattr(r.GitHub, "call", lambda *args: pytest.fail("Unexpected GitHub call"))
    r.main()
    assert json.loads(capsys.readouterr().out)["apply"] is False


def test_existing_payroll_review_is_acknowledged_without_editing_its_frozen_forecast():
    root = Path(__file__).resolve().parents[2]
    document = json.loads((root / "notes/reviews.json").read_text())
    result = r.review_records(document, root, NOW)
    assert result["payrolls:2026-11-01:2026-12-04"].endswith("november_review.md")


def test_workflow_uses_default_branch_and_only_the_existing_workflow_token():
    root = Path(__file__).resolve().parents[2]
    workflow = (root / ".github/workflows/reminders.yml").read_text()
    assert 'workflows: ["Public site"]' in workflow
    assert "types: [completed]" in workflow
    assert "issues: write" in workflow
    assert "persist-credentials: false" in workflow
    assert "ref: main" in workflow
    assert "head_repository.full_name == github.repository" in workflow
    assert "GH_TOKEN: ${{ github.token }}" in workflow
    assert "pull_request_target" not in workflow
