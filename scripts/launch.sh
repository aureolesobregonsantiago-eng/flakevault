#!/usr/bin/env bash
# FlakeVault one-step launch.
#   scripts/launch.sh          -> DRY RUN (default): checks everything, publishes NOTHING
#   scripts/launch.sh --go     -> publishes: GitHub repo, Pages, release v0.1.0 + v0 tag, PyPI
# Needs: gh (logged in with `gh auth login`), git, python3 (3.9+), launch/launch.env, PYPI_TOKEN env var.
set -euo pipefail
cd "$(dirname "$0")/.."
GO=0; [ "${1:-}" = "--go" ] && GO=1
say(){ printf '\n\033[1;35m▶ %s\033[0m\n' "$*"; }
run(){ if [ $GO = 1 ]; then echo "+ $*"; "$@"; else echo "[dry-run] $*"; fi; }

say "0. Preflight"
[ -f launch/launch.env ] || { echo "missing launch/launch.env (copy launch/launch.env.example)"; exit 1; }
set -a; . launch/launch.env; set +a
for t in git python3; do command -v $t >/dev/null || { echo "missing tool: $t"; exit 1; }; done
if [ $GO = 1 ]; then
  command -v gh >/dev/null || { echo "missing tool: gh (https://cli.github.com)"; exit 1; }
  gh auth status >/dev/null 2>&1 || { echo "run: gh auth login"; exit 1; }
  [ "$(gh api user --jq .login)" = "$GITHUB_USER" ] || { echo "gh is logged in as another user"; exit 1; }
  [ -n "${PYPI_TOKEN:-}" ] || { echo "export PYPI_TOKEN=pypi-... first"; exit 1; }
  [ -n "${GIT_EMAIL:-}" ] || { echo "GIT_EMAIL missing in launch.env"; exit 1; }
fi

say "1. Fill placeholders + validate values"
if [ $GO = 1 ]; then python3 scripts/configure.py; WORK=.
else
  WORK=$(mktemp -d); cp -r . "$WORK/app"; WORK="$WORK/app"; rm -rf "$WORK/.git"
  python3 "$WORK/scripts/configure.py"
fi

say "2. Regenerate docs, run tests, build package"
VENV="$WORK/.launch-venv"; trap 'rm -rf "$VENV"' EXIT
python3 -m venv "$VENV" >/dev/null
"$VENV/bin/pip" install -q pytest build twine
( cd "$WORK" && .launch-venv/bin/python scripts/gen_docs.py \
  && .launch-venv/bin/pip install -q -e . \
  && .launch-venv/bin/python -m pytest -q -p no:cacheprovider tests \
  && rm -rf dist && .launch-venv/bin/python -m build -q --outdir dist . >/dev/null \
  && .launch-venv/bin/twine check dist/* )
REPO="$GITHUB_USER/flakevault"

say "3. Fresh git history under your name, create public repo, push"
if [ $GO = 1 ] && ! git remote get-url origin >/dev/null 2>&1; then
  rm -rf .git && git init -q -b main
  git -c user.name="$GIT_NAME" -c user.email="$GIT_EMAIL" add -A
  git -c user.name="$GIT_NAME" -c user.email="$GIT_EMAIL" commit -qm "FlakeVault v0.1.0"
fi
run gh repo create "$REPO" --public --description "Flaky-test detection that lives in your repo. No test data leaves your CI." --source . --push
run gh repo edit "$REPO" --add-topic flaky-tests --add-topic github-actions --add-topic junit --add-topic pytest --add-topic playwright --homepage "https://$GITHUB_USER.github.io/flakevault/"

say "4. GitHub Pages (landing + docs) via the pages workflow"
run gh api -X POST "repos/$REPO/pages" -f build_type=workflow
run gh workflow run pages.yml -R "$REPO"

say "5. Release v0.1.0 and floating tag v0"
run git tag -a v0.1.0 -m "FlakeVault v0.1.0"
run git tag -f v0 v0.1.0
run git push origin v0.1.0
run git push -f origin v0
run gh release create v0.1.0 -R "$REPO" --title "FlakeVault v0.1.0" --notes-file launch/release-notes.md dist/*

say "6. PyPI"
if [ $GO = 1 ]; then TWINE_USERNAME=__token__ TWINE_PASSWORD="$PYPI_TOKEN" "$VENV/bin/twine" upload dist/*
else echo "[dry-run] twine upload dist/* (as __token__)"; fi

say "7. MANUAL (GitHub requires 2FA in the browser, no API exists)"
echo "Open https://github.com/$REPO/releases/edit/v0.1.0 → tick 'Publish this Action to the GitHub Marketplace'"
echo "→ accept the Marketplace Developer Agreement → Primary category: Testing, second: Continuous integration → Update release."
echo "Then paste launch/marketplace-listing.md details if asked."
[ $GO = 1 ] || echo -e "\nDRY RUN OK — nothing was published. Re-run with --go to launch."
