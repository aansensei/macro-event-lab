"""Create idempotent GitHub review tasks after first-published outcomes are observed."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

SITE = "https://aansensei.dev/macro-event-lab/"
TARGETS = {"cpi": ("CPI", "percent m/m"), "gdp": ("GDP", "annualized percent q/q"),
           "payrolls": ("Payrolls", "thousand jobs")}
PROBLEM = "<!-- mel:reminder-monitor -->"


def timestamp(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("A timezone-aware timestamp is required.")
    return result.astimezone(UTC)


def number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Forecasts and first estimates must be finite numbers.")
    return float(value)


def key(row: dict[str, Any]) -> str:
    target = row["target"]
    if target not in TARGETS:
        raise ValueError("Unsupported release target.")
    period = date.fromisoformat(row["reference_period"])
    released = date.fromisoformat(row["release_date"])
    if period.day != 1 or released <= period:
        raise ValueError("Invalid reference period or release date.")
    if target == "gdp" and period.month not in (1, 4, 7, 10):
        raise ValueError("GDP reference periods must be quarters.")
    return f"{target}:{period}:{released}"


def marker(release_key: str) -> str:
    return f"<!-- mel:release-review:{release_key} -->"


def review_records(document: dict[str, Any], root: Path, now: datetime) -> dict[str, str]:
    if document.get("schema_version") != 1 or not isinstance(document.get("reviews"), list):
        raise ValueError("Invalid review registry.")
    out = {}
    for row in document["reviews"]:
        identity = key(row)
        number(row["first_print"])
        path = row["note_path"]
        if not isinstance(path, str) or not re.fullmatch(r"notes/[a-z0-9_-]+\.md", path):
            raise ValueError("Reviews must link to a Markdown note inside notes/.")
        note = (root / path).resolve()
        if not note.is_relative_to((root / "notes").resolve()):
            raise ValueError("Review note resolves outside notes/.")
        digest = hashlib.sha256(note.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if digest != row["note_sha256"]:
            raise ValueError("Review text does not match its recorded hash.")
        reviewed = timestamp(row["reviewed_at_utc"])
        if reviewed > now or reviewed.date() < date.fromisoformat(row["release_date"]):
            raise ValueError("A review must follow the release and cannot be future dated.")
        if identity in out:
            raise ValueError("Duplicate review acknowledgement.")
        out[identity] = path
    return out


def plan(
    track: dict[str, Any], status: dict[str, Any], reviews: dict[str, Any],
    *, root: Path, owner: str, now: datetime,
) -> list[dict[str, Any]]:
    """Validate every input before returning any notification or closure action."""
    if now.tzinfo is None or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", owner):
        raise ValueError("Use a timezone-aware clock and a valid GitHub owner.")
    now = now.astimezone(UTC)
    generated = timestamp(status["generated_at"])
    if generated > now or now - generated > timedelta(hours=48):
        raise ValueError("Published data is unavailable, future dated or older than 48 hours.")
    sources = status.get("sources")
    if not isinstance(sources, list) or not sources or any(
        not isinstance(source, dict) or source.get("is_fresh") is not True for source in sources
    ):
        raise ValueError("Published sources have not all passed freshness checks.")
    if track.get("schema_version") != 1 or not isinstance(track.get("scored"), list):
        raise ValueError("Invalid scored forecast export.")
    completed = review_records(reviews, root, now)
    acknowledgements = {key(row): row for row in reviews["reviews"]}
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in track["scored"]:
        identity = key(row)
        released = date.fromisoformat(row["release_date"])
        if released > now.date() or timestamp(row["recorded_at_utc"]).date() >= released:
            raise ValueError("A scored outcome is future dated or its forecast was recorded late.")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,50}", row["model_id"]):
            raise ValueError("Invalid model identifier.")
        number(row["forecast"])
        actual = number(row["actual"])
        previous = groups.setdefault(identity, [])
        if any(r["actual"] != actual or r["model_id"] == row["model_id"] for r in previous):
            raise ValueError("Conflicting first estimates or duplicate scored models.")
        previous.append(row)
    actions = []
    for identity, rows in sorted(groups.items()):
        first = rows[0]
        title, unit = TARGETS[first["target"]]
        if identity in completed:
            if number(acknowledgements[identity]["first_print"]) != number(first["actual"]):
                raise ValueError("The review refers to a different first estimate.")
            path = completed[identity]
            link = f"https://github.com/aansensei/macro-event-lab/blob/main/{path}"
            actions.append({"key": identity, "kind": "reviewed", "review_url": link})
            continue
        lines = [marker(identity), f"@{owner} A first estimate is available for review.", "",
                 f"Reference period: **{first['reference_period']}**.",
                 f"First release: **{first['release_date']}**.",
                 f"First published value: **{first['actual']} {unit}**.", "",
                 "| Recorded forecaster | Point | Absolute error |",
                 "| --- | --- | --- |"]
        for row in sorted(rows, key=lambda r: (r["model_id"] != "author", r["model_id"])):
            error = abs(number(row["forecast"]) - number(row["actual"]))
            lines.append(f"| {row['model_id']} | {row['forecast']} | {error:.4f} |")
        lines += ["", "- [ ] Check the official release and the first estimate used for scoring.",
                  "- [ ] Explain what held, what missed and what cannot be inferred.",
                  "- [ ] Publish a separately dated review without changing the original forecast.",
                  "- [ ] Add its outcome and note hash to notes/reviews.json to close this task.",
                  "", f"[Scored records]({SITE}data/ledger_track.json) | "
                  f"[Economics notes]({SITE}?page=notes)", "",
                  "One task covers this release across forecasters. Repeated checks do not create "
                  "another task. Closing this issue manually dismisses further reminders for it."]
        actions.append({"key": identity, "kind": "review_needed",
                        "title": f"Review ready: {title}, {first['reference_period']}",
                        "body": "\n".join(lines)})
    return actions


class GitHub:
    """Use the runner's existing GH_TOKEN; never send it to the public data host."""

    def __init__(self, repo: str):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise ValueError("Invalid GitHub repository.")
        self.prefix = f"repos/{repo}/"

    def call(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        command = ["gh", "api", self.prefix + path, "--method", method,
                   "-H", "X-GitHub-Api-Version: 2026-03-10"]
        data = None
        if payload is not None:
            command += ["--input", "-"]
            data = json.dumps(payload)
        result = subprocess.run(command, input=data, text=True, capture_output=True, timeout=60)
        if result.returncode:
            raise RuntimeError("GitHub issue request failed; check workflow token permissions.")
        return json.loads(result.stdout) if result.stdout.strip() else None

    def issues(self) -> list[dict[str, Any]]:
        rows = []
        for page in range(1, 101):
            batch = self.call("GET", f"issues?state=all&per_page=100&page={page}")
            rows.extend(row for row in batch if "pull_request" not in row)
            if len(batch) < 100:
                return rows
        raise RuntimeError("Issue pagination was incomplete; no task can be safely created.")


def trusted(issue: dict[str, Any], owner: str) -> bool:
    return issue.get("user", {}).get("login") in {"github-actions[bot]", owner}


def synchronize(api: GitHub, actions: list[dict[str, Any]], owner: str = "aansensei") -> list[str]:
    existing = [issue for issue in api.issues() if trusted(issue, owner)]
    results = []
    for action in actions:
        tag = marker(action["key"])
        matches = [issue for issue in existing if tag in (issue.get("body") or "")]
        if len(matches) > 1:
            raise ValueError("Multiple issues share a reminder identity; resolve them manually.")
        issue = matches[0] if matches else None
        if action["kind"] == "reviewed":
            if issue and issue["state"] == "open":
                body = (issue.get("body") or "") + f"\n\nReview published: {action['review_url']}"
                api.call("PATCH", f"issues/{issue['number']}", {"state": "closed", "body": body})
                results.append(f"Closed review task #{issue['number']}")
        elif issue is None:
            created = api.call("POST", "issues", {"title": action["title"], "body": action["body"]})
            existing.append(created)
            results.append(f"Created review task #{created['number']}")
        # Existing task bodies may contain checked boxes or the owner's notes. Keep them.
    # Resolve only this monitor's own outage, never another workflow's build issue.
    for issue in existing:
        if issue["state"] == "open" and PROBLEM in (issue.get("body") or ""):
            api.call("PATCH", f"issues/{issue['number']}", {"state": "closed"})
            results.append(f"Resolved reminder monitor #{issue['number']}")
    return results


def report_problem(api: GitHub, owner: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", owner):
        raise ValueError("Invalid notification owner.")
    existing = [issue for issue in api.issues() if trusted(issue, owner)]
    if any(issue["state"] == "open" and (PROBLEM in (issue.get("body") or "")
           or issue.get("title") == "Daily build problem") for issue in existing):
        return
    api.call("POST", "issues", {"title": "Release reminder monitor problem",
             "body": f"{PROBLEM}\n@{owner} The release monitor could not check fresh results. "
             "No release or review completion is inferred from this failure. "
             "Inspect the Release reminders Actions run. This issue closes after a healthy check."})


def public_json(name: str) -> dict[str, Any]:
    request = Request(f"{SITE}data/{name}", headers={"User-Agent": "Macro-Event-Lab-reminders"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--repo", default=os.getenv(
        "GITHUB_REPOSITORY", "aansensei/macro-event-lab"))
    parser.add_argument("--owner", default=os.getenv("REVIEW_OWNER", "aansensei"))
    parser.add_argument("--track", type=Path)
    parser.add_argument("--status", type=Path)
    parser.add_argument("--apply", action="store_true", help="Create/update GitHub issues.")
    args = parser.parse_args()
    api = GitHub(args.repo)
    try:
        if os.getenv("PARENT_CONCLUSION") in {"failure", "timed_out", "action_required"}:
            raise ValueError("The public build failed; no new result is assumed.")
        if bool(args.track) != bool(args.status):
            raise ValueError("Supply both local exports or neither.")
        track = (json.loads(args.track.read_text(encoding="utf-8")) if args.track else
                 public_json("ledger_track.json"))
        status = json.loads(args.status.read_text()) if args.status else public_json("status.json")
        reviews = json.loads((args.root / "notes/reviews.json").read_text(encoding="utf-8"))
        actions = plan(track, status, reviews, root=args.root,
                       owner=args.owner, now=datetime.now(UTC))
        results = synchronize(api, actions, args.owner) if args.apply else actions
        print(json.dumps({"apply": args.apply, "results": results}, indent=2))
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError):
        if args.apply:
            report_problem(api, args.owner)
        raise SystemExit("Reminder check failed. No unverified release alert was issued.") from None


if __name__ == "__main__":
    main()
