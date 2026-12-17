"""Measure change lead time from this repository's own pipeline runs.

For every pull request merged into ``main`` the script reads from the GitHub
REST API

* when the first commit of the change was written,
* when the pull request was merged,
* when the pipeline finished the dev deployment,
* when the staging job started (after the approval) and finished.

Change lead time = staging deployment finished - first commit of the change.
The time between the dev deployment and the start of the staging job is
reported separately as waiting for approval, because it is a human decision
and not pipeline work.

Usage (locally, with the GitHub CLI logged in)::

    GITHUB_TOKEN=$(gh auth token) python3 scripts/delivery_metrics.py MsainZn/coderoutine-devops

In GitHub Actions the repository and token come from the environment. The
Markdown report is printed and, in Actions, written to the job summary; a
CSV copy is written to ``tmp/delivery_metrics.csv``.
"""

import csv
import json
import os
import statistics
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import List, Optional

API = "https://api.github.com"
WORKFLOW = "pipeline.yml"


def get(path: str):
    """Return the decoded JSON of one GitHub API request."""
    request = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def stamp(text: Optional[str]) -> Optional[datetime]:
    """Parse a GitHub timestamp such as ``2026-12-17T18:42:00Z``."""
    return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None


def minutes(start: Optional[datetime], end: Optional[datetime]) -> Optional[float]:
    """Return the minutes between two timestamps, or ``None`` if one is missing."""
    return round((end - start).total_seconds() / 60, 1) if start and end else None


def result(runs: List[dict], staging: dict) -> str:
    """Describe how the pipeline run of a merged change ended."""
    if not runs:
        return "no pipeline run"
    if not staging:
        return f"{runs[-1]['conclusion']} (no deploy stage yet)"
    return f"staging {staging.get('conclusion') or staging.get('status')}"


def collect(repo: str) -> List[dict]:
    """Return one row per merged pull request, oldest first."""
    pulls = get(f"/repos/{repo}/pulls?state=closed&base=main&per_page=100")
    rows = []
    for pr in sorted((p for p in pulls if p["merged_at"]), key=lambda p: p["merged_at"]):
        commits = get(f"/repos/{repo}/pulls/{pr['number']}/commits?per_page=100")
        first_commit = min(stamp(c["commit"]["author"]["date"]) for c in commits)
        runs = get(f"/repos/{repo}/actions/workflows/{WORKFLOW}/runs"
                   f"?event=push&head_sha={pr['merge_commit_sha']}")["workflow_runs"]
        jobs = {}
        if runs:
            for job in get(f"/repos/{repo}/actions/runs/{runs[-1]['id']}/jobs")["jobs"]:
                jobs[job["name"]] = job
        dev, staging = jobs.get("deploy-dev", {}), jobs.get("deploy-staging", {})
        staging_done = stamp(staging.get("completed_at")) if staging.get("conclusion") == "success" else None
        rows.append({
            "pr": pr["number"],
            "title": pr["title"],
            "first_commit": first_commit,
            "merged": stamp(pr["merged_at"]),
            "dev_live": stamp(dev.get("completed_at")),
            "staging_live": staging_done,
            "result": result(runs, staging),
            "lead_time_min": minutes(first_commit, staging_done),
            "approval_wait_min": minutes(stamp(dev.get("completed_at")), stamp(staging.get("started_at"))),
            "merge_to_dev_min": minutes(stamp(pr["merged_at"]), stamp(dev.get("completed_at"))),
        })
    return rows


def cell(value) -> str:
    """Format one table cell: times as ``MM-DD HH:MM``, missing values as ``-``."""
    if value is None:
        return "-"
    return f"{value:%m-%d %H:%M}" if isinstance(value, datetime) else str(value)


def report(repo: str, rows: List[dict]) -> str:
    """Return the Markdown report with one line per change and the medians."""
    lines = [f"### Change lead time, {repo} ({datetime.now():%Y-%m-%d %H:%M})", "",
             "| PR | Change | First commit (UTC) | Staging live (UTC) | Merge to dev (min) "
             "| Waiting for approval (min) | Lead time (min) | Result |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        cells = [f"#{r['pr']}", r["title"], r["first_commit"], r["staging_live"],
                 r["merge_to_dev_min"], r["approval_wait_min"], r["lead_time_min"], r["result"]]
        lines.append("| " + " | ".join(map(cell, cells)) + " |")
    done = [r for r in rows if r["lead_time_min"] is not None]
    if done:
        lines += ["", f"Changes delivered to staging: {len(done)} of {len(rows)} merged pull requests.",
                  f"Median change lead time: {statistics.median(r['lead_time_min'] for r in done)} min; "
                  f"median merge to dev: {statistics.median(r['merge_to_dev_min'] for r in done)} min; "
                  f"median waiting for approval: {statistics.median(r['approval_wait_min'] for r in done)} min."]
    return "\n".join(lines)


def main() -> None:
    """Collect the data, print the report and save the CSV copy."""
    repo = sys.argv[1] if len(sys.argv) > 1 else os.environ["GITHUB_REPOSITORY"]
    rows = collect(repo)
    text = report(repo, rows)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            summary.write(text + "\n")
    out = Path("tmp") / "delivery_metrics.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else ["pr"])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
