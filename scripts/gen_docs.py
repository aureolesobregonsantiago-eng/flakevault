"""Generate the static SEO docs pages into landing/docs/ (+ sitemap.xml, robots.txt).
Run: python scripts/gen_docs.py   (BASE_URL is replaced at launch by scripts/launch.sh)"""
import html
import os

BASE_URL = "https://aureolesobregonsantiago-eng.github.io/flakevault"
GH = "aureolesobregonsantiago-eng/flakevault"
CHECKED = "November 28, 2026"
OUT = os.path.join(os.path.dirname(__file__), "..", "landing", "docs")

CSS = """:root{--bg:#0b0b12;--card:#14141f;--line:#26263a;--txt:#e9e9f2;--mut:#a3a3bb;--acc:#8b5cf6}
*{box-sizing:border-box}body{margin:0;font:17px/1.7 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--txt)}
a{color:var(--acc)}.wrap{max-width:820px;margin:0 auto;padding:0 20px}nav{display:flex;justify-content:space-between;padding:20px 0;border-bottom:1px solid var(--line)}
nav a{text-decoration:none}h1{font-size:clamp(28px,4vw,40px);line-height:1.2;margin:36px 0 10px}h2{margin-top:40px}.lead{color:var(--mut);font-size:19px}
pre{background:#07070c;border:1px solid var(--line);border-radius:10px;padding:16px;overflow:auto;font-size:14px;line-height:1.5}code{font-size:.92em}
table{width:100%;border-collapse:collapse;margin:16px 0;font-size:15px}td,th{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}th{background:var(--card)}
.cta{background:var(--card);border:1px solid var(--acc);border-radius:12px;padding:20px;margin:40px 0}.note{color:var(--mut);font-size:14px}
footer{color:var(--mut);font-size:14px;padding:40px 0;border-top:1px solid var(--line);margin-top:50px}ul.docs li{margin:6px 0}"""

USES = f"""- uses: {GH}@v0
  if: always()
  with:
    junit: "test-results/**/*.xml\""""

CTA = f"""<div class="cta"><b>Skip the scripting.</b> FlakeVault is a free, open-source GitHub Action that
does all of this from your JUnit XML: same-commit flip detection, retry-pass detection, flaky vs. broken,
and a job-summary report. History stays on a branch of your repo.
<pre>{html.escape(USES)}</pre><a href="../index.html">See FlakeVault</a> · <a href="../index.html#pricing">Pricing</a></div>"""

PAGES = []


def page(slug, title, desc, body):
    PAGES.append((slug, title, desc, body))


# ---------------------------------------------------------------- pytest
page("detect-flaky-tests-pytest", "How to detect flaky tests in pytest (GitHub Actions)",
     "Find flaky pytest tests with pytest-rerunfailures and JUnit XML, tell them apart from broken tests, and track them across CI runs.",
f"""
<p class="lead">A flaky test passes and fails on the same code. In pytest, you can catch flakes two ways:
inside one CI run (reruns) and across runs (same commit, different result).</p>
<h2>1. Emit JUnit XML</h2>
<p>pytest writes JUnit XML natively:</p>
<pre>pytest --junitxml=test-results/junit.xml</pre>
<h2>2. Rerun failures to surface flakes inside one run</h2>
<p><a href="https://github.com/pytest-dev/pytest-rerunfailures">pytest-rerunfailures</a> re-runs failed tests.
A test that fails and then passes on rerun is the strongest flaky signal you can get from a single run.</p>
<pre>pip install pytest-rerunfailures
pytest --reruns 2 --junitxml=test-results/junit.xml</pre>
<p><b>Watch out:</b> the JUnit format of reruns has changed between plugin versions. Recent versions write an extra,
empty <code>&lt;testcase&gt;</code> record for each failed attempt, followed by the final record
(<a href="https://github.com/facebookresearch/ProgramBench/issues/64">this issue</a> documents the 16.6.1 change;
we observed the same pattern with <code>time="0.000"</code> in 16.7). A naive parser counts those empty records as passes.
Treat repeated records of the same test in one file as <em>attempts</em>, and use the last one as the outcome.</p>
<h2>3. Compare across CI runs</h2>
<p>Reruns hide flakes that only show up once per run. Keep a history of results per commit:
if <code>tests/test_checkout.py::test_pay</code> passed on commit <code>abc123</code> in one run and failed on
<code>abc123</code> in another (for example after "Re-run failed jobs"), the code didn't change: it's flaky.</p>
<h2>4. Flaky is not the same as broken</h2>
<p>A test that fails on every run is a real bug, not a flake. Don't quarantine it; fix it. A useful rule:
flag as <b>flaky</b> if it ever flipped on the same commit or passed on a retry; flag as <b>broken</b> if it fails in ≥90% of runs and never flips.</p>
<h2>5. Quarantine, don't delete</h2>
<p>Quarantined tests should keep running so you know when they're fixed, but stop blocking merges.
In pytest, mark them as non-strict <code>xfail</code> at collection time. FlakeVault ships a plugin that does this from a quarantine file:</p>
<pre>pytest -p flakevault.pytest_quarantine --junitxml=test-results/junit.xml</pre>
{CTA}""")

# ---------------------------------------------------------------- jest
page("detect-flaky-tests-jest", "How to detect flaky tests in Jest (GitHub Actions)",
     "Detect flaky Jest tests in CI using jest-junit and cross-run history, and why jest.retryTimes alone hides the problem.",
f"""
<p class="lead">Jest can retry failing tests, but retries make CI green without telling you <em>which</em> tests are flaky.
Here is how to get that list.</p>
<h2>1. Emit JUnit XML with jest-junit</h2>
<pre>npm i -D jest-junit
JEST_JUNIT_OUTPUT_DIR=test-results npx jest --ci --reporters=default --reporters=jest-junit</pre>
<p><a href="https://github.com/jest-community/jest-junit">jest-junit</a> lets you shape the IDs with
<code>JEST_JUNIT_CLASSNAME</code> / <code>JEST_JUNIT_TITLE</code> (defaults: <code>"{{classname}} {{title}}"</code>).
Keep them <b>stable</b>: if a test's name changes between runs, its history resets.</p>
<h2>2. Retries: useful, but they hide the evidence</h2>
<pre>// jest.setup.js  (jest-circus runner, the default since Jest 27)
jest.retryTimes(2, {{ logErrorsBeforeRetry: true }});</pre>
<p>jest-junit reports the final result of a retried test, so the XML from one run usually can't tell you it was retried.
That makes cross-run history the main signal for Jest.</p>
<h2>3. Detect flakes across runs</h2>
<p>Store each CI run's results keyed by commit SHA. A test that both passed and failed on the <b>same SHA</b> is flaky.
On busy repos, "Re-run failed jobs" in GitHub Actions produces exactly this evidence for free.
Also track the <b>flip rate</b> (pass→fail→pass transitions divided by executions) to spot tests that flip across commits.</p>
<h2>4. Separate flaky from broken</h2>
<p>A test failing on every run after a commit is a regression, not a flake. Report the two lists separately so the team fixes regressions immediately and schedules flakes.</p>
<h2>5. Quarantine in Jest</h2>
<p>Jest has no built-in quarantine. Common approaches: a separate, non-blocking CI job that runs quarantined tests, or
<code>test.skip</code> with a tracking issue. Keep quarantined tests visible so they get fixed.</p>
{CTA}""")

# ---------------------------------------------------------------- playwright
page("detect-flaky-tests-playwright", "How to detect flaky tests in Playwright (GitHub Actions)",
     "Make Playwright's JUnit reporter include retries, detect flaky tests in CI, and quarantine them without hiding them.",
f"""
<p class="lead">Playwright already knows when a test is flaky: it passed on a retry. The trick is getting that information
out of the run and tracking it over time.</p>
<h2>1. Enable retries in CI</h2>
<pre>// playwright.config.ts
export default defineConfig({{
  retries: process.env.CI ? 2 : 0,
  reporter: [
    ['list'],
    ['junit', {{ outputFile: 'test-results/junit.xml', includeRetries: true }}],
  ],
}});</pre>
<h2>2. Turn on <code>includeRetries</code></h2>
<p>Playwright's JUnit reporter only writes retry details when <code>includeRetries</code> is on (or
<code>PLAYWRIGHT_JUNIT_INCLUDE_RETRIES=1</code>). With it, a test that passed on retry is written as a passing
<code>&lt;testcase&gt;</code> with one <code>&lt;flakyFailure&gt;</code> per failed attempt, and a test that failed every
attempt gets <code>&lt;failure&gt;</code> plus <code>&lt;rerunFailure&gt;</code> entries
(<a href="https://github.com/microsoft/playwright/blob/main/packages/playwright/src/reporters/junit.ts">reporter source</a>).
Without it, a flaky test looks like a plain pass.</p>
<h2>3. Track flakes across runs</h2>
<p>One run tells you a test was flaky <em>today</em>. History tells you which tests are flaky <em>often</em>, and which
just broke. Store per-commit results and flag tests that flipped on the same commit or keep passing only on retry.</p>
<h2>4. Healing vs. detection</h2>
<p>Playwright's Test Agents include a "healer" that can repair failing tests (<a href="https://playwright.dev/docs/test-agents">docs</a>).
That fixes a test you already know is failing; detection tells you which tests to look at, and whether a failure is a flake or a real bug.</p>
<h2>5. Quarantine</h2>
<p>Run quarantined tests in a separate, non-blocking job, or tag them (<code>@quarantine</code>) and use
<code>--grep-invert @quarantine</code> in the blocking job and <code>--grep @quarantine</code> in the non-blocking one.</p>
{CTA}""")

# ---------------------------------------------------------------- go
page("detect-flaky-tests-go", "How to detect flaky tests in Go (gotestsum + GitHub Actions)",
     "Find flaky Go tests with go test -count, gotestsum --rerun-fails and JUnit XML, and track them across CI runs.",
f"""
<p class="lead">Go tests get flaky from timing, goroutine races and shared state. Here is a CI setup that surfaces them.</p>
<h2>1. JUnit XML with gotestsum</h2>
<pre>go install gotest.tools/gotestsum@latest
gotestsum --junitfile test-results/junit.xml -- -race ./...</pre>
<h2>2. Rerun failures</h2>
<pre>gotestsum --junitfile test-results/junit.xml --rerun-fails=2 --packages=./... -- -race</pre>
<p>With <code>--rerun-fails</code>, gotestsum keeps every attempt in the JUnit file: a test that failed and then passed appears
twice, failure first. That's by design: the maintainer explains the failures are kept "because they indicate a flaky test"
(<a href="https://github.com/gotestyourself/gotestsum/issues/281">gotestsum #281</a>). A parser should read those repeated records as
attempts: fail then pass = flaky.</p>
<h2>3. Stress a suspect locally</h2>
<pre>go test -run 'TestPay$' -count=200 -race ./shop/</pre>
<p><code>-count=N</code> runs the test N times (and disables test caching). Mixed results on the same code confirm a flake.</p>
<h2>4. Track across CI runs</h2>
<p>Keep a per-commit history: tests that flip on the same commit, or only pass on rerun, go on the flaky list.
Tests that fail every time after a commit are regressions.</p>
<h2>5. Common root causes</h2>
<ul><li>Missing synchronization (run with <code>-race</code> in CI).</li><li><code>time.Sleep</code> instead of waiting on a channel or condition.</li>
<li>Map iteration order assumptions.</li><li>Tests sharing ports, temp dirs or global state under <code>t.Parallel()</code>.</li></ul>
{CTA}""")

# ---------------------------------------------------------------- quarantine
page("quarantine-flaky-tests-github-actions", "How to quarantine flaky tests in GitHub Actions",
     "A practical quarantine workflow for GitHub Actions: detect flaky tests, stop them blocking merges, keep running them, and un-quarantine when fixed.",
f"""
<p class="lead">Quarantine means: the test keeps running, but its result can't block a merge. Done right, it removes CI noise
without losing coverage.</p>
<h2>The workflow</h2>
<ol><li><b>Detect</b> flaky tests from history (same-commit flips, retry passes), not from gut feeling.</li>
<li><b>Quarantine</b> them automatically into a list committed or stored next to your history.</li>
<li><b>Keep running</b> them, either as non-strict xfail or in a non-blocking job.</li>
<li><b>Un-quarantine</b> once a test has been stable for a while.</li></ol>
<h2>Example: GitHub Actions + FlakeVault</h2>
<pre>permissions:
  contents: write        # history is stored on the flakevault-data branch
  pull-requests: write   # Pro: sticky PR comment
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pytest -p flakevault.pytest_quarantine --junitxml=test-results/junit.xml
      - uses: {GH}@v0
        if: always()
        with:
          junit: "test-results/**/*.xml"
          license-key: ${{{{ secrets.FLAKEVAULT_LICENSE_KEY }}}}</pre>
<p>Note <code>if: always()</code>: the step must run when tests fail, which is exactly when you need it.</p>
<h2>Non-blocking job pattern (any runner)</h2>
<pre>  quarantined:
    runs-on: ubuntu-latest
    continue-on-error: true      # never blocks the PR
    steps:
      - uses: actions/checkout@v4
      - run: npx playwright test --grep @quarantine</pre>
<h2>Rules that keep quarantine honest</h2>
<ul><li>Never quarantine a test that fails every time; that's a bug.</li>
<li>Every quarantined test gets an owner or an issue.</li>
<li>Report the quarantine size on every PR, so it can't silently grow.</li></ul>
{CTA}""")

# ---------------------------------------------------------------- buildpulse
page("buildpulse-alternative", "BuildPulse alternative: self-hosted flaky test detection",
     "An honest comparison of BuildPulse and FlakeVault for flaky test detection: pricing, data location, and when each makes sense.",
f"""
<p class="lead">BuildPulse is an established flaky-test and CI analytics product. FlakeVault is a much smaller,
open-source GitHub Action. Here is when each one fits.</p>
<p class="note">BuildPulse details are from <a href="https://buildpulse.io/pricing">buildpulse.io/pricing</a>, checked {CHECKED}. Prices change; check the source.</p>
<table><tr><th></th><th>BuildPulse</th><th>FlakeVault</th></tr>
<tr><td>Entry price</td><td>Startup $99/month (3M tests/month, 5 seats), 14-day trial</td><td>Free tier; Pro $19/month per GitHub org</td></tr>
<tr><td>Higher tiers</td><td>Team $249/month, Growth $499/month, Enterprise</td><td>Team $49/month (unlimited repos, Slack)</td></tr>
<tr><td>Where results are stored</td><td>BuildPulse's service</td><td>A branch in your own repo</td></tr>
<tr><td>CI support</td><td>Any CI, plus their own CI runners</td><td>GitHub Actions (CLI works anywhere)</td></tr>
<tr><td>Beyond flakes</td><td>Code coverage, per-repo CI metrics, Jira/Slack integrations, REST API, MCP server</td><td>Flaky detection, quarantine, PR comment, Slack (Team)</td></tr>
<tr><td>Compliance</td><td>SOC 2 Type I in progress (per pricing page)</td><td>No vendor storage; only a license check is sent</td></tr></table>
<h2>Choose BuildPulse if</h2><ul><li>You want coverage and CI metrics in the same tool, or run CI outside GitHub Actions.</li><li>You want a vendor-hosted dashboard and support.</li></ul>
<h2>Choose FlakeVault if</h2><ul><li>Your test results can't leave your GitHub org, or you'd rather not add a vendor to your security review.</li>
<li>You only need flaky detection and quarantine, at a flat price.</li><li>You want something open source you can read in an afternoon.</li></ul>
{CTA}""")

# ---------------------------------------------------------------- currents
page("currents-alternative", "Currents.dev alternative for flaky test detection",
     "An honest comparison of Currents and FlakeVault: Playwright dashboards vs. in-repo flaky test detection, pricing and data location.",
f"""
<p class="lead">Currents is a Playwright-first CI dashboard with orchestration, analytics and AI-assisted fixes.
FlakeVault does one thing: flaky test detection and quarantine, with the data kept in your repo.</p>
<p class="note">Currents details are from <a href="https://currents.dev/pricing">currents.dev/pricing</a> and
<a href="https://currents.dev/">currents.dev</a>, checked {CHECKED}. Prices change; check the source.</p>
<table><tr><th></th><th>Currents</th><th>FlakeVault</th></tr>
<tr><td>Entry price</td><td>Scale $49/month for 10K test results, then $4.90 per 1K; 14-day trial</td><td>Free tier; Pro $19/month per GitHub org, not metered</td></tr>
<tr><td>Higher tiers</td><td>Business $99/month (SSO, SCIM); Enterprise</td><td>Team $49/month</td></tr>
<tr><td>Frameworks</td><td>Playwright-first; homepage also lists Cypress, Jest, Vitest</td><td>Any runner with JUnit XML (pytest, Playwright, Jest, Go, Surefire…)</td></tr>
<tr><td>Self-hosting / data location</td><td>Self-host and bring-your-own-storage on Enterprise</td><td>Always in your repo, every plan</td></tr>
<tr><td>Beyond flakes</td><td>Test orchestration, AI fixes, analytics, SOC 2 Type 2</td><td>Flaky detection, quarantine, PR comment, Slack (Team)</td></tr></table>
<h2>Choose Currents if</h2><ul><li>You run large Playwright suites and want orchestration/sharding, rich dashboards and debugging artifacts.</li><li>You need SOC 2 Type 2 from a vendor.</li></ul>
<h2>Choose FlakeVault if</h2><ul><li>You need flaky detection for pytest, Go, Java or mixed stacks, not only E2E.</li>
<li>Per-result billing worries you as your suite grows.</li><li>Your results must stay in your GitHub org.</li></ul>
{CTA}""")

TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title} | FlakeVault</title>
<meta name="description" content="{desc}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:type" content="article">
<style>{css}</style></head><body><div class="wrap">
<nav><a href="../index.html"><b>🛡️ FlakeVault</b></a><span><a href="index.html">Guides</a> · <a href="../index.html#pricing">Pricing</a></span></nav>
<article><h1>{title}</h1>{body}</article>
<footer>Updated {checked}. © 2026 FlakeVault · <a href="https://github.com/{gh}">GitHub</a></footer></div></body></html>
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    for slug, title, desc, body in PAGES:
        with open(os.path.join(OUT, f"{slug}.html"), "w", encoding="utf-8") as f:
            f.write(TEMPLATE.format(title=html.escape(title), desc=html.escape(desc), url=f"{BASE_URL}/docs/{slug}.html",
                                    css=CSS, body=body, checked=CHECKED, gh=GH))
    items = "\n".join(f'<li><a href="{s}.html">{html.escape(t)}</a> — {html.escape(d)}</li>' for s, t, d, _ in PAGES)
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(TEMPLATE.format(title="Flaky test guides", desc="Guides to detecting and quarantining flaky tests in CI.",
                                url=f"{BASE_URL}/docs/", css=CSS, body=f'<ul class="docs">{items}</ul>', checked=CHECKED, gh=GH))
    root = os.path.join(OUT, "..")
    urls = [f"{BASE_URL}/", f"{BASE_URL}/docs/"] + [f"{BASE_URL}/docs/{s}.html" for s, *_ in PAGES]
    with open(os.path.join(root, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    with open(os.path.join(root, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")
    print(f"wrote {len(PAGES)} guides + index, sitemap.xml, robots.txt")


if __name__ == "__main__":
    main()
