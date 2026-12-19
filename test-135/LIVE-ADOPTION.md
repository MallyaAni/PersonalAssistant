# Main-cell trim alert — LIVE adoption (Ani, Dec 19, 2026)

Adopted: "main-cell partial trim alert, 1-minute, contango only,
rebuy trigger stated." Implemented `scripts/main_cell_trim_alerts.py`
+ hook `main-cell-trim-alerts` (60s poll, market hours, holiday gate).

Gates (exact): held names only (material shares; IRE leveraged
exit-only and 1-share residuals excluded); prior close < daily
21 EMA; intraday up (price > session VWAP, > open, > 1m EMA9, VWAP
slope > 0 prior 30m); basket peers mean day return > 0 (QQQ proxy);
1m extension >= +3% above regular-session VWAP; VIX contango prior
close (VIX < VIX3M), unknown/backwardation = silent; support
distance >= 1 ATR in Test #135 units ((price/prior-20 close low -1)
/ ATR14%). Partial trim 10-15%; rebuy trigger stated (extension
<= +0.5% while price >= trigger - 0.25 ATR). Max 2 pings/name/day,
re-arm only after compression <= +0.5%. Plain 2 lines. Every fire
logs who_prompted=system + feature block to
~/hooks/state/main-cell-trim-alerts.jsonl. Alerts only, no trades.
Not displayed on dashboard/desk, so no parity surface changed.

Verification: --self-test PASS (contango/basket/daily-down blocks).
Replay IREN 2026-12-18 fires 09:48 $13.66 +3.1% (the actual alert)
and 15:17 $13.97; CRWV 2026-12-18 no fire (daily uptrend). Dry-run
Saturday: [] and no state consumed.

Overlap note: existing IREN VWAP-extension hook (09:30-11:30,
ext>=3%, no gates) can also ping a Monday-morning IREN stretch;
main-cell adds gates + rebuy trigger and covers all held names /
all session. Dedupe between hooks is not wired.

## Exact live-rule backtest, all 129 names (live-rule-backtest.py)
Historical bars 5m (Yahoo 1m only ~7d; live is 1m), 12.5% sleeve,
first trigger per ticker-day cell. n=149 events, 50 tickers.
- Fade >=1%: 72.0% (n143); >=2%: 52.4%; median fade -2.02%.
- Rebuy fired 53.7%; round-trip win 92.5% of rebuys (n80),
  median gain +1.79% on sleeve shares.
- Close: trim+rebuy win 65.8%, mean +0.070pp vs hold (n149).
- +5: trim+rebuy win 88.3%, mean +0.392pp; trim-cash win 89.2%,
  mean +1.328pp (n120). Rebuy = stay-in insurance, gives back
  trim benefit vs cash.
- False positives (fade <1% and close above trigger): 21.7%.
  Missed run 26.2%; run +1 ATR in 5d 24.2%.
- IREN n=7: fade>=1% 83.3%, round-trip win 80.0% (n5), close
  trim+rebuy win 57.1%, +5 win 83.3% (n6).
- CRWV n=5: fade>=1% 80.0%, round-trip win 100% (n3), close
  trim+rebuy win 60.0%, +5 win 100% (n4), missed run 40%.
Small per-name n, one regime, date-clustered: in-sample rates,
not a promise. Forward log scores prompt origin + outcomes.

## Dedupe vs legacy IREN VWAP hook (Ani Dec 19, 2026)
One ping per ticker/day/stretch episode across main-cell-trim-alerts
and iren-vwap-fade-alerts upside extension. Shared flock-guarded
registry ~/hooks/state/vwap-stretch-dedupe.json
(scripts/vwap_stretch_dedupe.py); episode = ext >=+3% run separated
by compression to <=+1% (re-arm). Main-cell takes precedence: legacy
hook checks main-cell eligibility before waking and defers; otherwise
it claims the episode and main-cell stays silent for it. Downside
stretch/reclaim untouched. Replay Dec 18: legacy 09:48 fire
suppressed_main_cell_precedence, single main-cell ping 09:48
$13.66 +3.1%; afternoon main-cell episode 1 (15:17) still allowed.
