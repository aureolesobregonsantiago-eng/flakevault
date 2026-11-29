# Launch checklist

## Santiago (accounts — only he can do these)
- [ ] GitHub account with 2FA → `gh auth login` on the computer that runs the script
- [ ] PyPI account with 2FA → create an API token (scope: entire account for the first upload) → `export PYPI_TOKEN=...`
- [ ] Polar.sh account → organization "FlakeVault"
  - [ ] Benefit "FlakeVault Pro license": type License Keys, prefix `FV`, **Limit Activations = 10**, allow customers to deactivate
  - [ ] Benefit "FlakeVault Team license": type License Keys, prefix `FV`, **no activation limit**
  - [ ] Product "FlakeVault Pro" $19/mo (+ yearly $190) with the Pro benefit
  - [ ] Product "FlakeVault Team" $49/mo (+ yearly $490) with the Team benefit
  - [ ] Finance → payout account: Mexico, individual, MXN bank account (Revolut CLABE; other Mexican bank if Stripe rejects it)
  - [ ] Verify support email (Polar requires it for payouts)
- [ ] Fill `launch/launch.env` (copy of `launch.env.example`)

## One command
- [ ] `scripts/launch.sh`        (dry run; must end with "DRY RUN OK")
- [ ] `scripts/launch.sh --go`   (repo, Pages, release, PyPI)
- [ ] Manual: tick "Publish to Marketplace" on the v0.1.0 release (printed by the script)

## After launch (Santiago approves each before it goes out)
- [ ] Submit sitemap in Google Search Console (`https://aureolesobregonsantiago-eng.github.io/flakevault/sitemap.xml`)
- [ ] Show HN post (`launch/show-hn.md`)
- [ ] Product Hunt launch (`launch/product-hunt.md`)
- [ ] Buy a test Pro license in Polar sandbox or with a 100% discount code and run the Action on a private test repo
