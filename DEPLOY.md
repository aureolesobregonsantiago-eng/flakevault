# Deploy (all free tiers) — NOT done yet, needs Santiago's accounts

1. **GitHub repo** (free): create public repo `flakevault` under Santiago's account, push this `app/` folder
   as the repo root. Tag a release `v0.1.0` and move tag `v0` to it.
2. **GitHub Marketplace listing** (free): on the repo, *Draft a release* → check
   "Publish this Action to the GitHub Marketplace". `action.yml` already has name/description/branding.
   (Requires accepting the Marketplace Developer Agreement and 2FA on the account.)
3. **Landing page** (free): GitHub Pages → Settings → Pages → deploy from branch, folder `/landing`
   (or copy `landing/` to a `gh-pages` branch). Alternative: Cloudflare Pages free tier.
4. **Polar** (free Starter plan, 5% + 50¢ per transaction, +1.5% non-US cards):
   - Create organization → products "FlakeVault Pro" ($19/mo, $190/yr) and "FlakeVault Team" ($49/mo, $490/yr).
   - Add a **License Keys** benefit (prefix `FV`) to both products.
   - Finance → Account → create payout account, country **Mexico**, individual; connect the MXN bank account
     (Revolut México CLABE; if Stripe rejects it, use another Mexican bank account).
   - Copy the organization UUID → put it in `flakevault/license.py` (`POLAR_ORG_ID`) and cut a new release.
   - Copy the two checkout links → replace `REPLACE_POLAR_CHECKOUT_PRO/TEAM` in `landing/index.html`.
5. Replace remaining placeholders: `grep -rn REPLACE_ .`
6. Optional: publish to PyPI (`flakevault` name was free on GitHub search at time of writing; check PyPI).
