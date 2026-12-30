#!/bin/bash
# Fail-closed secret/denylist scan. Exit 1 on any hit.
set -u; cd "$(git -C "$(dirname "$0")/.." rev-parse --show-toplevel 2>/dev/null || echo "$(dirname "$0")/..")"
fail=0
for pat in 'td1_prod_[A-Za-z0-9]{10,}' 'cfut_[A-Za-z0-9]{10,}' 'sk-[A-Za-z0-9]{20,}' 'ghp_[A-Za-z0-9]{20,}' 'AKIA[0-9A-Z]{16}' 'BEGIN.*PRIVATE KEY'; do
  n=$(grep -rIlE "$pat" --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=site --exclude-dir=.bun-cache --exclude=secret-scan.sh . 2>/dev/null | wc -l); [ "$n" -gt 0 ] && { echo "SECRET PATTERN HIT: $pat ($n files)"; fail=1; }
done
# An account named by its last four digits ("…1234"). Private, never published.
# Reads what git would publish; ignored working copies may still hold one.
n=$(git ls-files -z -co --exclude-standard | grep -zv '^scripts/secret-scan.sh$' | xargs -0 -r grep -lIE '(…|\.\.\.)[0-9]{4}([^0-9]|$)' 2>/dev/null | wc -l)
[ "$n" -gt 0 ] && { echo "ACCOUNT ENDING in $n file(s)"; fail=1; }
for f in current-holdings.json executions-ledger.csv .env app.db; do
  [ -n "$(find . -name "$f" -not -path './.git/*' -not -path './dashboard/node_modules/*' -not -path './site/*' -not -path './dashboard/.bun-cache/*')" ] && { echo "DENYLIST FILE: $f"; fail=1; }
done
big=$(find . -type f -size +5M -not -path './.git/*' -not -path './dashboard/node_modules/*' -not -path './site/*' -not -path './dashboard/.bun-cache/*' | wc -l); [ "$big" -gt 0 ] && { echo "LARGE FILES: $big"; fail=1; }
[ $fail -eq 0 ] && echo "secret scan: PASS"
exit $fail
