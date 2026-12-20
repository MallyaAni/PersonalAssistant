#!/usr/bin/env bash
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"
# DRAM level-cross alerts: held shares only (guard in the Python core),
# regular session only, levels derived at poll time from
# zones_trendlines.json via zone-levels.py. No hardcoded levels, no trades.
source "$HOME/hooks/scripts/market-calendar.sh"
market_calendar_gate
if [[ "$MC_STATUS" = "holiday" ]]; then
  silent "market holiday" "{\"date\":\"$MC_DATE\"}"
fi
ET_DOW_HM="$(TZ=America/New_York date +%u-%H%M)"
DOW="${ET_DOW_HM%%-*}"
HM="${ET_DOW_HM##*-}"
NOW_MIN=$((10#${HM:0:2} * 60 + 10#${HM:2:2}))
if [[ "$DOW" -gt 5 ]] || [[ $NOW_MIN -lt 570 ]] || [[ $NOW_MIN -ge $MC_CLOSE_MIN ]]; then
  silent "outside regular session" "{\"dow\":$DOW,\"time\":\"$HM\"}"
fi
DRY=""
if [[ "${HATCH_HOOK_DRY_RUN:-0}" = "1" ]]; then DRY="--dry-run"; fi
OUT="$(python3 /home/hatch/workspace/stock-system/scripts/dram_level_alerts.py --state "$HATCH_HOOK_STATE_DIR/dram-level-alerts.json" $DRY 2>/dev/null || echo '{"alerts":[]}')"
COUNT="$(echo "$OUT" | jq '.alerts | length')"
if [[ "$COUNT" = "0" ]]; then
  silent "no DRAM level crossed" "$OUT"
fi
log "dram level cross" "$OUT"
wake "DRAM level cross — decision point" "$OUT"
