# Test #139 registration — opening-rejection trim (2026-12-21)

Prompt: Ani, after IREN Dec 21 opened $14.65, first 1m high $14.77 /
low $14.18 / close $14.26, then ground to ~$13.50 close: "No, first
test it." TEST ONLY. No live rule/grade/alert/hook/dashboard change,
no trades. Dec 21 is one case, not proof; thresholds below are a small
predeclared grid, not fitted to that day.

Question: does an opening strength-then-rejection signal, executable
only after the signal window, earn a partial trim (15% sleeve) vs
holding, after costs, without selling washouts at support?

Data: Yahoo 5m/60d + daily 1y, expanded universe (grades+earnings,
~129 names, QQQ context only); Yahoo 1m/7d exact-window check (tiny
sample, cannot validate alone). Hourly history cannot resolve an
opening rejection and is not claimed as 1m validation. Current grades
are a lookahead proxy, slice only. Survivorship in current universe.

Primary formulation (5m, W=15m = first 3 bars; all point-in-time,
prior-close daily EMA21/ATR14/prior-20 close high-low):
- Strength: gap >= +0.20 ATR OR window high >= prior EMA21 - 0.10 ATR
  OR window high >= prior-20 ceiling - 0.10 ATR.
- Rejection: (window high - window close)/prior close >= 0.25 ATR.
- Acceptance lost: window close < open AND < window VWAP.
- Volume: window volume >= 1.5x median same-window volume of prior
  sessions in sample (min 10 prior sessions).
- Basket: peer-basket mean return prior close -> window end <= 0
  (QQQ proxy where no basket).
- Trend/support/regime: prior close < daily EMA21; signal close
  >= 0.5 ATR above prior-20 low (not a washout); prior-close VIX <
  VIX3M (contango).
Execution: next 5m bar open after window. Sleeve 15%. Costs 0.05%/leg
base; sensitivity 0.10 and 0.25%/leg.

Predeclared sensitivity (one change at a time): W=5m; rejection
0.15/0.35 ATR; volume none/2.5x; basket any; trend any; contango any;
support gate none. 1m check: W=1m and W=5m, same gates adapted.

Baselines: hold (0); sell sleeve at day open (same event days);
simple first-15m fade (all ticker-days, window close < open, sell next
bar); close-based proxy (trim only on close below prior-20 low, next
open); main-cell stretch (daily down, intraday up, basket up, ext>=3%,
first trigger, sell next bar) as in #135/#136.

Rebuy: strict VWAP reclaim — first later bar closing above VWAP after
signal, execute next bar open; no reclaim by close = trim-cash.
Compare trim-cash vs trim+rebuy.

Outcomes (pp vs hold-all, 15% sleeve): same-day close, +1, +5
sessions; mean/median/win/worst-decile (p10)/worst; n and distinct
days (clustering); fade trough magnitude/time; continuation max
adverse excursion; false positives (reclaim and close above exec);
IREN-only slice; contango vs backwardation; walk-forward halves.
Quote bucket/condition/n every time.

Adoption bars (unchanged, #131): backtest alone authorizes nothing
live. Shadow logging only if primary formulation beats hold after
costs at close and does not lose badly at +5, with non-trivial n.
Live consideration requires forward shadow >=30 triggers or 60 trading
days (later), mean >0 after costs, win >=55%, worst decile no worse
than holding, system prompts before Ani >=80%, and Ani's adoption.
Failed formulation != failed idea.

Amendment after first run (data bug, no threshold change): Yahoo 1m/7d
cannot supply 10 prior same-window sessions, so 1m volume ratio uses
5m same-clock-window volume history (first-1m vs median first-5m/5).
Also store/slice the predeclared vol_none variant for clustering and
walk-forward inspection; selecting it post hoc is exploratory and
cannot be promoted to primary on this sample.

## Shadow-logging amendment (2026-12-21, Ani approved shadow-only)

Ani was offered shadow-log vs drop and chose the best-return path,
clarifying best return includes minimizing losses. Approved:
silent shadow logging of the broader no-volume-gate variant only
(scenario `test139_opening_rejection_no_volume`, prompt_origin=
system, no pings, no live alert/rule/grade/dashboard change, no
trades). Primary strict variant is recorded only as a separated
`primary_strict_match` flag on the same record, never double-counted.

Forward sample starts 2026-12-22. Dec 21, 2026 is the prompting/
backtest day: replay-verified (8 events incl. IREN, dedupe verified)
but never counted forward. Logger: scripts/shadow_intraday_scenarios.py
(existing 15m cron shadow-intraday-scenarios-scan; first scan at/after
09:45 ET computes from completed 09:30-09:45 bars, point-in-time,
holiday/early-close gated, one event per ticker/day, state-capped
retries). Outcomes scored after close: trim-cash pp vs hold at
close/+1/+5 (15% sleeve, 0.05%/leg), hold return, opportunity cost,
MAE/fade, false-positive (VWAP reclaim + close above exec).

Risk-adjusted objective (Ani, Dec 21): evaluation weighs downside,
worst decile, drawdown/MAE, false-positive cost and opportunity cost
alongside mean/win. Bars unchanged and not weakened: forward shadow
>=30 triggers or 60 trading days (later), mean >0 after costs,
win >=55%, worst decile no worse than holding, system-first >=80%,
downside no worse than holding with clear overall risk-adjusted
benefit, then Ani's adoption decision. No live recommendation on
mean return alone.
