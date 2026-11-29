# Deploy (all free tiers)

Everything is scripted. See **launch/CHECKLIST.md** for the accounts to create, then:

```bash
cp launch/launch.env.example launch/launch.env   # fill in (git-ignored)
scripts/launch.sh          # dry run: validates values, runs tests, builds package, publishes nothing
export PYPI_TOKEN=pypi-...
scripts/launch.sh --go     # GitHub repo + Pages + release v0.1.0/v0 + PyPI
```

What runs where (cost $0):
- **Action**: runs on the customer's GitHub runners.
- **Landing + docs**: GitHub Pages, deployed by `.github/workflows/pages.yml` from `landing/`.
- **Billing + license keys**: Polar (merchant of record), Starter plan: 5% + 50¢ per transaction (+1.5% non-US cards).
- **Payouts**: Polar → Stripe Connect Express → Mexican bank account in MXN.

The only manual web step: tick "Publish this Action to the GitHub Marketplace" on the release
(GitHub requires browser 2FA for it; there is no API).
