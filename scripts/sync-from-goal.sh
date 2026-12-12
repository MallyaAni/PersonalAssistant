#!/bin/bash
# Sync allowlisted stock-system code/specs/tests from goal dir into this repo.
# Denylist: holdings, executions, keys, caches, live data — never synced.
set -euo pipefail
GOAL="$HOME/workspace/goals/daily-end-of-day-stock-analysis/files"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
EX=(--exclude 'cache/' --exclude '__pycache__/' --exclude '*.pyc' --exclude '*.log'
    --exclude 'current-holdings*' --exclude 'executions-ledger*' --exclude '*.env'
    --exclude 'app.db*' --exclude 'data/' --exclude 'charts/' --exclude '*.db')
# Test #102 (code+registration+results; cache excluded)
mkdir -p "$REPO/tests/test-102"
rsync -a "${EX[@]}" "$GOAL/test-102/" "$REPO/tests/test-102/"
cp -f "$GOAL/test-102-delta-risk-analyst-registration.md" "$REPO/tests/test-102/registration.md" 2>/dev/null || true
# Specs / registers / risk-transfer (top-level md+py only, no data dirs)
for f in experiment-register.md risk-transfer-spec.md risk_transfer.py github-migration-plan-2026-12-12.md; do
  [ -f "$GOAL/$f" ] && cp -f "$GOAL/$f" "$REPO/specs/$f" || true
done
(cd "$REPO" && bash scripts/secret-scan.sh)
echo "sync-from-goal: done $(date -Is)"
