First public release of **FlakeVault**: flaky-test detection that lives in your repo.

- Detects flaky tests from JUnit XML: same-commit pass/fail, retry passes, flip rate
- Separates **flaky** from **consistently failing**
- Parsers tested on Playwright (`includeRetries`), pytest + pytest-rerunfailures, gotestsum `--rerun-fails`, Surefire
- History stored on a `flakevault-data` branch of your repo; no test data sent anywhere
- Free: last 30 runs + job summary. Pro/Team: unlimited history, quarantine, PR comment, Slack (Team)

```yaml
- uses: aureolesobregonsantiago-eng/flakevault@v0
  if: always()
  with:
    junit: "test-results/**/*.xml"
```
