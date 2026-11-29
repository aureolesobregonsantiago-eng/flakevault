"""Render results: GitHub step-summary / PR-comment markdown, JSON, quarantine list, Slack payload."""
from __future__ import annotations

import json
from .detect import TestStats

MARKER = "<!-- flakevault-report -->"
# Set to the real landing page after it is published (GitHub Pages).
UPGRADE_URL = "https://aureolesobregonsantiago-eng.github.io/flakevault/#pricing"


def markdown(stats: list[TestStats], runs: int, pro: bool, limit: int = 25) -> str:
    flaky = [s for s in stats if s.status == "flaky"]
    broken = [s for s in stats if s.status == "broken"]
    lines = [MARKER, "## FlakeVault report", "",
             f"Analyzed **{runs}** CI runs, **{len(stats)}** tests: "
             f"**{len(flaky)} flaky**, **{len(broken)} consistently failing**.", ""]
    if flaky:
        lines += ["### Flaky tests", "",
                  "| Score | Test | Runs | Fails | Same-commit flips | Retry passes | Flip rate |",
                  "|---:|---|---:|---:|---:|---:|---:|"]
        for s in flaky[:limit]:
            lines.append(f"| {s.score:.2f} | `{s.test_id}` | {s.runs} | {s.fails} | "
                         f"{s.same_sha_mixed} | {s.retried_passes} | {s.flip_rate:.0%} |")
        if len(flaky) > limit:
            lines.append(f"\n_…and {len(flaky) - limit} more (see JSON report)._")
        lines.append("")
    if broken:
        lines += ["### Consistently failing (not flaky — likely real bugs)", ""]
        lines += [f"- `{s.test_id}` ({s.fails}/{s.runs} runs failed)" for s in broken[:limit]]
        lines.append("")
    if not flaky and not broken:
        lines += ["No flaky tests detected. 🎉", ""]
    if not pro:
        lines += ["---", "_Free tier: last 30 runs, step summary only. "
                  "[FlakeVault Pro/Team](" + UPGRADE_URL + ") adds unlimited history, "
                  "auto-quarantine and PR comments (Team: Slack alerts, unlimited repos)._"]
    return "\n".join(lines) + "\n"


def to_json(stats: list[TestStats], runs: int) -> str:
    return json.dumps({"runs": runs, "tests": [s.to_dict() for s in stats]}, indent=2)


def quarantine(stats: list[TestStats], min_score: float = 0.35) -> list[str]:
    return [s.test_id for s in stats if s.status == "flaky" and s.score >= min_score]


def slack_payload(stats: list[TestStats], repo: str, url: str = "") -> dict:
    flaky = [s for s in stats if s.status == "flaky"]
    top = "\n".join(f"• `{s.test_id}` (score {s.score:.2f})" for s in flaky[:10]) or "None 🎉"
    text = f"*FlakeVault* — {len(flaky)} flaky tests in *{repo}*\n{top}"
    if url:
        text += f"\n<{url}|Open CI run>"
    return {"text": text}
