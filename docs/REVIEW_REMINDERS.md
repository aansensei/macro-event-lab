# Release and review notifications

The Release reminders workflow creates a GitHub issue and mentions `@aansensei` when a
first-published CPI, GDP or payroll outcome becomes available for a prospective forecast
in the public ledger. One issue groups every scored forecaster for that release. It
includes the fixed points, first estimate, errors, source links and a review checklist.

This checks observed results, not just the calendar. A scheduled release with no outcome
in the pipeline does not become a claimed new result. The normal data pipeline runs daily
at 14:30 UTC. Notifications follow the Public site workflow's completion, with a daily
15:17 UTC fallback and manual dispatch. GitHub scheduling and source ingestion can be
delayed; this is not an immediate-release wire service.

## Delivery and duplicate prevention

The workflow uses its existing GITHUB_TOKEN with contents read and issues write. No new
service account, email credentials or external webhook is required. Notifications appear
in GitHub for the mentioned account; email and mobile delivery depend on the account's
notification settings. The workflow must exist on main and GitHub Actions must be enabled.

An issue marker identifies target, reference period and first release date. Open and closed
issues are paginated before any new issue is created. Concurrency serializes monitor runs.
An identical check does nothing, and there are no repeated reminder comments. Manually
closing an issue dismisses it; the workflow does not reopen it. Reopen it manually to
resume automatic completion when the review is published.

## Mark a review complete

Publish a separately dated Markdown review and add an entry to `notes/reviews.json` with
target, reference_period, release_date, first_print, note_path, note_sha256 and
reviewed_at_utc. The hash is SHA-256 of UTF-8 note bytes with CRLF normalized to LF. The
workflow verifies the path, file hash, first estimate and timezone-aware review timestamp
before closing its issue with a link to the published note. Merely adding a placeholder
heading or changing an old forecast does not complete the task.

The November payroll review is already acknowledged. Initial activation will not create
a reminder for that completed work. The registry does not modify sealed forecast notes,
their ledger hashes or the recorded prediction values.

## Failures and testing

Future-dated outcomes, late forecasts, conflicting values, stale source flags or a public
snapshot older than 48 hours stop release alerts. A monitor problem creates one separate
issue, unless an open Daily build problem already reports the outage. A healthy check
closes only the monitor's own problem issue. Existing pipeline alerts stay in place.

The planner and GitHub delivery are separately tested with fixtures and an in-memory
client. The default CLI is a dry run. Only `--apply` writes GitHub issues. To inspect local
exports without sending anything:

```powershell
.\.venv\Scripts\python.exe -m macro_event_lab.reminders --track path/to/ledger_track.json --status path/to/status.json
```

Review metadata must already be committed to main for the deployed workflow to use it.
Notification contents are factual task prompts; economic reasoning remains a separately
written review rather than an automatically generated explanation of causation.
