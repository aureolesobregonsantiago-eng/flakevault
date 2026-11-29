# 🛡️ FlakeVault

**Flaky-test detection that lives in your repo.** A GitHub Action + tiny Python CLI that reads your
JUnit XML, keeps per-test history on a `flakevault-data` branch of *your* repository, and tells you
which tests are **flaky** (vs. **actually broken**) — then quarantines them so they stop blocking merges.

No SaaS upload. No per-test billing. Works with any runner that emits JUnit XML:
pytest, Playwright, Jest (`jest-junit`), Vitest, Maven/Gradle (Surefire), Go (`gotestsum`), etc.

## Quick start (GitHub Actions)

```yaml
permissions:
  contents: write        # store history on the flakevault-data branch
  pull-requests: write   # Pro: sticky PR comment
steps:
  - uses: actions/checkout@v4
  - run: pytest --junitxml=test-results/junit.xml      # or your runner
  - uses: aureolesobregonsantiago-eng/flakevault@v0
    if: always()
    with:
      junit: "test-results/**/*.xml"
      license-key: ${{ secrets.FLAKEVAULT_LICENSE_KEY }}   # optional, Pro
```

## How detection works

| Signal | Meaning | Strength |
|---|---|---|
| Same-commit flip | Test passed **and** failed on the same commit SHA | strong |
| Retry pass | Failed then passed within one run (`flakyFailure`, `rerunFailure`, duplicate attempts) | strong |
| Flip rate | pass↔fail transitions ÷ (executions − 1) over the window | weak |

A test that fails ≥90% of runs without flipping is reported as **broken**, not flaky.

## Quarantine before tests (Pro/Team)

```yaml
  - uses: actions/checkout@v4
  - uses: aureolesobregonsantiago-eng/flakevault/restore@v0     # fetches .flakevault/quarantine.txt
  - run: pytest -p flakevault.pytest_quarantine --junitxml=test-results/junit.xml
  - uses: aureolesobregonsantiago-eng/flakevault@v0
    if: always()
    with: { junit: "test-results/**/*.xml", license-key: "${{ secrets.FLAKEVAULT_LICENSE_KEY }}" }
```

## Supported JUnit formats (tested)
- Playwright `junit` reporter with `includeRetries: true` (`flakyFailure` / `rerunFailure`)
- pytest `--junitxml`, incl. pytest-rerunfailures 16.6.1+ empty rerun records (verified with 16.7)
- gotestsum `--rerun-fails` (failed attempts, then passing rerun)
- Maven Surefire `flakyFailure` / `rerunFailure`; jest-junit (cross-run detection)
- Several files per run (shards / OS matrix) are combined; differing legs are **not** counted as flakes.

## CLI

```bash
pip install .
flakevault ingest  --junit "test-results/**/*.xml" --sha "$(git rev-parse HEAD)" --run-id 42
flakevault analyze --md report.md --json report.json --quarantine .flakevault/quarantine.txt
pytest -p flakevault.pytest_quarantine   # quarantined tests run as non-strict xfail
```

## Free vs Pro

| | Free | Pro ($19/mo/org) | Team ($49/mo/org) |
|---|---|---|---|
| Detection + job summary | ✅ | ✅ | ✅ |
| History window | last 30 runs | unlimited | unlimited |
| Quarantine list + pytest plugin | – | ✅ | ✅ |
| Sticky PR comment | – | ✅ | ✅ |
| Repos per license | – | 10 | unlimited |
| Slack alerts | – | – | ✅ |

**How limits are enforced:** the plan comes from the Polar benefit the key belongs to. The Pro benefit has a
Polar activation limit of 10: each repo claims one activation (label `owner/repo`) the first time it runs, and the
activation id is saved in `history.json` on the data branch, so re-runs never use a second slot. The 11th repo runs
as Free with a warning; customers free slots in Polar's customer portal. Slack is Team-only.

Licensing: keys are sold through [Polar](https://polar.sh) and validated against Polar's public
`/v1/customer-portal/license-keys/validate` endpoint (24h cache, 7-day offline grace). Only the key
and org id are sent.

## Develop

```bash
python -m venv .venv && .venv/bin/pip install pytest -e .
.venv/bin/pytest -q tests
```

## Roadmap
- v0.2: Playwright/Jest quarantine helpers, HTML trend page
- v0.3: optional AI root-cause summary per flaky test using the customer's own model key (BYOK)

MIT © 2026 Santiago Aureoles Obregón
