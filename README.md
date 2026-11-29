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
  - uses: REPLACE_GITHUB_USER/flakevault@v0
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
| Slack alerts | – | ✅* | ✅ |

\*v0.1 gates all Pro features with one license check; per-tier limits (repo count, Slack on Team only)
are on the roadmap via Polar license-key activations.

Licensing: keys are sold through [Polar](https://polar.sh) and validated against Polar's public
`/v1/customer-portal/license-keys/validate` endpoint (24h cache, 7-day offline grace). Only the key
and org id are sent.

## Develop

```bash
python -m venv .venv && .venv/bin/pip install pytest -e .
.venv/bin/pytest -q tests
```

## Roadmap
- v0.2: per-repo activations (enforce tier limits), Playwright/Jest quarantine helpers, HTML trend page
- v0.3: optional AI root-cause summary per flaky test using the customer's own model key (BYOK)

MIT © 2026 Santiago Aureoles Obregón
