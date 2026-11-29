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
from .license import is_pro

FREE_MAX_RUNS = 30


def _license_cache(hist_path: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(hist_path)), ".license-cache.json")


def cmd_ingest(a) -> int:
    results = junit.parse_glob(a.junit)
    data = history.load(a.history)
    pro = is_pro(_license_cache(a.history))
    history.add_run(data, results, a.sha, a.run_id, a.branch, None if pro else FREE_MAX_RUNS)
    history.save(a.history, data)
    print(f"flakevault: ingested {len(results)} test results (run {a.run_id}); "
          f"history now {len(data['runs'])} runs [{'pro' if pro else 'free'}]")
    return 0


def cmd_analyze(a) -> int:
    data = history.load(a.history)
    pro = is_pro(_license_cache(a.history))
    if not pro:
        data = {**data, "runs": data["runs"][-FREE_MAX_RUNS:]}
    stats = detect.analyze(data, min_runs=a.min_runs, flip_threshold=a.flip_threshold)
    runs = len(data["runs"])
    md = report.markdown(stats, runs, pro)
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
        if pro:
            with open(a.quarantine, "w", encoding="utf-8") as f:
                f.write("\n".join(report.quarantine(stats)) + "\n")
        else:
            print("flakevault: --quarantine is a Pro feature; skipped", file=sys.stderr)
    if a.slack_webhook:
        if pro:
            payload = report.slack_payload(stats, os.environ.get("GITHUB_REPOSITORY", "repo"),
                                           a.run_url or "")
            req = urllib.request.Request(a.slack_webhook, data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10)
        else:
            print("flakevault: Slack alerts are a Pro feature; skipped", file=sys.stderr)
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

    a = p.parse_args(argv)
    try:
        return a.func(a)
    except (FileNotFoundError, ValueError) as e:
        print(f"flakevault: error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
