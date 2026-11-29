# GitHub Marketplace listing (FlakeVault)

The listing is generated from `action.yml` + README. When publishing the release in the browser:

- **Action name:** FlakeVault (from action.yml; was not found on Marketplace on 2026-11-28)
- **Primary category:** Testing
- **Secondary category:** Continuous integration
- **Icon/color:** shield / purple (from action.yml `branding`)

## Description (action.yml `description`, ≤125 chars)
Detect, report and quarantine flaky tests. History lives in your repo; no test data leaves your CI.

## README top (shown on the listing page) — already in README.md
**Flaky-test detection that lives in your repo.** Reads your JUnit XML, keeps per-test history on a
`flakevault-data` branch of *your* repository, and tells you which tests are flaky vs. actually broken,
then quarantines them so they stop blocking merges.

## Release title / tag
FlakeVault v0.1.0 — tag `v0.1.0` (+ floating `v0`)

## Checklist before ticking "Publish to Marketplace"
- [ ] Repo is public, `action.yml` at root (yes), only one root action (yes; `restore/` is a sub-action)
- [ ] 2FA enabled on the GitHub account
- [ ] Marketplace Developer Agreement accepted
