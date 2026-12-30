#!/bin/bash
# Auto-commit allowlisted stock-system paths, fail-closed on secret scan.
# Usage: auto-commit.sh "data: EOD snapshot YYYY-MM-DD" [path ...]
# Invoked by nightly-improvement / EOD jobs AFTER syncing allowlisted
# paths from the goal dir into this clone. Never stages denylist files.
set -euo pipefail
cd "$(dirname "$0")/.."
MSG="${1:?commit message required}"; shift || true
PATHS=("${@:-desk tests specs dashboard ops scripts README.md AGENTS.md .gitignore}")
export GIT_SSH_COMMAND="$PWD/scripts/gh-ssh.sh"
# The live job files name accounts by their last four digits. This clone
# is the copy that gets published, so mask them here on every run.
git ls-files -z -co --exclude-standard -- desk ops specs tests '*.md' | xargs -0 -r \
  grep -lIZE '(…|\.\.\.)[0-9]{4}([^0-9]|$)' 2>/dev/null | xargs -0 -r \
  sed -i -E 's/(…|\.\.\.)[0-9]{4}([^0-9]|$)/…xxxx\2/g' || true
git add -- "${PATHS[@]}" 2>/dev/null || git add -A -- desk tests specs dashboard ops scripts README.md AGENTS.md .gitignore
# Unstage anything denylisted, belt-and-braces
git reset -q -- '*current-holdings*' '*executions-ledger*' '*.env' '*app.db' '.gh_known_hosts' 2>/dev/null || true
if git diff --cached --quiet; then echo "auto-commit: nothing staged"; exit 0; fi
bash scripts/secret-scan.sh   # fail-closed: set -e aborts before commit/push
git commit -q -m "$MSG"
git push -q origin main
echo "auto-commit: pushed $(git rev-parse --short HEAD) $MSG"
