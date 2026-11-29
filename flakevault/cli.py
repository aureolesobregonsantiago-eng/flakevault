"""flakevault CLI.

  flakevault ingest  --junit 'reports/**/*.xml' --sha $GITHUB_SHA --run-id $GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT
  flakevault analyze --md report.md --json report.json --quarantine quarantine.txt
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request

from . import __version__, detect, history, junit, report
from .license import resolve_plan

FREE_STORE_RUNS = 200      # free tier keeps more than it analyzes, so upgrading shows history
PAID_STORE_RUNS = 5000


def _license_cache(hist_path: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(hist_path)), ".license-cache.json")


def _plan(a, data):
    repo = os.environ.get("GITHUB_REPOSITORY", "local")
    plan = resolve_plan(data, repo, _license_cache(a.history))
    if plan.reason not in ("no license key", "cached", "validated"):
        print(f"::warning::FlakeVault: running as {plan.name}: {plan.reason}", file=sys.stderr)
    return plan


def cmd_plan(a) -> int:
    data = history.load(a.history)
    plan = _plan(a, data)
    history.save(a.history, data)
    print(plan.name)
    return 0


def cmd_ingest(a) -> int:
    results = junit.parse_glob(a.junit)
    data = history.load(a.history)
    plan = _plan(a, data)
    history.add_run(data, results, a.sha, a.run_id, a.branch,
                    FREE_STORE_RUNS if plan.name == "free" else PAID_STORE_RUNS)
    history.save(a.history, data)   # also persists the repo's license activation id
    print(f"flakevault: ingested {len(results)} test results (run {a.run_id}); "
          f"history now {len(data['runs'])} runs [plan: {plan.name}]")
    return 0


def cmd_analyze(a) -> int:
    data = history.load(a.history)
    plan = _plan(a, data)
    pro = plan.name != "free"
    if plan.window:
        data = {**data, "runs": data["runs"][-plan.window:]}
    stats = detect.analyze(data, min_runs=a.min_runs, flip_threshold=a.flip_threshold)
    runs = len(data["runs"])
    md = report.markdown(stats, runs, pro)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"plan={plan.name}\nflaky-count={sum(s.status == 'flaky' for s in stats)}\n")
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            f.write(report.to_json(stats, runs))
    if a.quarantine:
        if plan.allows("quarantine"):
            with open(a.quarantine, "w", encoding="utf-8") as f:
                f.write("\n".join(report.quarantine(stats)) + "\n")
        else:
            print("flakevault: --quarantine is a Pro feature; skipped", file=sys.stderr)
    if a.slack_webhook:
        if plan.allows("slack"):
            payload = report.slack_payload(stats, os.environ.get("GITHUB_REPOSITORY", "repo"),
                                           a.run_url or "")
            req = urllib.request.Request(a.slack_webhook, data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=10)
                print("flakevault: Slack alert sent", file=sys.stderr)
            except OSError as e:   # never fail the build because Slack is down
                print(f"::warning::FlakeVault: Slack alert failed: {e}", file=sys.stderr)
        else:
            print("flakevault: Slack alerts are a Team feature; skipped", file=sys.stderr)
    if not a.md:
        print(md)
    flaky = sum(s.status == "flaky" for s in stats)
    if a.fail_on_new_flaky and flaky:
        return 2
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="flakevault", description="Flaky-test intelligence that lives in your repo.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--history", default=".flakevault/history.json")
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("ingest", help="add one CI run's JUnit XML to history")
    i.add_argument("--junit", required=True, help="glob, e.g. 'test-results/**/*.xml'")
    i.add_argument("--sha", default=os.environ.get("GITHUB_SHA", "local"))
    i.add_argument("--run-id", default=f"{os.environ.get('GITHUB_RUN_ID', 'local')}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}")
    i.add_argument("--branch", default=os.environ.get("GITHUB_REF_NAME", ""))
    i.set_defaults(func=cmd_ingest)

    z = sub.add_parser("analyze", help="detect flaky tests and write reports")
    z.add_argument("--md"); z.add_argument("--json")
    z.add_argument("--quarantine", help="[Pro] write test ids to quarantine")
    z.add_argument("--slack-webhook", default=os.environ.get("FLAKEVAULT_SLACK_WEBHOOK"))
    z.add_argument("--run-url", default="")
    z.add_argument("--min-runs", type=int, default=3)
    z.add_argument("--flip-threshold", type=float, default=0.2)
    z.add_argument("--fail-on-new-flaky", action="store_true")
    z.set_defaults(func=cmd_analyze)

    pl = sub.add_parser("plan", help="print the active plan (free|pro|team)")
    pl.set_defaults(func=cmd_plan)

    a = p.parse_args(argv)
    try:
        return a.func(a)
    except (FileNotFoundError, ValueError) as e:
        print(f"flakevault: error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
