# Show HN draft — DO NOT POST without Santiago's OK

**Title (≤80 chars):**
Show HN: FlakeVault – flaky test detection that keeps your data in your repo

**URL:** https://github.com/aureolesobregonsantiago-eng/flakevault

**Text:**
Hi HN, I'm Santiago, a 19-year-old developer from Mexico City.

Flaky tests are a classic CI pain: re-run, it passes, and nobody knows if it was a flake or a real bug.
The tools that track this well are hosted services, which means uploading your test results to someone else's cloud,
and most bill by volume.

FlakeVault is a GitHub Action + small Python CLI. It reads the JUnit XML your runner already produces and keeps per-test
history as a JSON file on a `flakevault-data` branch of your own repo. From that it flags:

- tests that passed and failed on the *same commit* (e.g. after "Re-run failed jobs"),
- tests that passed only on retry (Playwright `includeRetries`, pytest-rerunfailures, gotestsum `--rerun-fails`, Surefire),
- tests with a high pass/fail flip rate,

and separates them from tests that are simply broken. A pytest plugin can quarantine flaky tests as non-strict xfail,
so they keep running but stop blocking merges.

Things I learned writing the parsers: pytest-rerunfailures recently started writing an empty `<testcase>` per failed
attempt (a naive parser counts them as passes), Playwright only writes `flakyFailure` if you enable `includeRetries`,
and gotestsum deliberately keeps failed attempts in the XML.

The core is MIT and free (last 30 runs). There's a paid tier (unlimited history, auto-quarantine, PR comments) that
validates a license key; nothing else leaves your CI. I'd love feedback on the detection heuristics,
and on other JUnit quirks I'm missing.
