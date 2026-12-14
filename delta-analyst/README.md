# Delta risk analyst — LIVE standing rule (adopted 2026-12-13)

Ani directed on Dec 13 voice call: go live. CONVERT recommendation is
part of the live decision system alongside trim/rotation. Execution
remains Ani's; Buddy never trades. At a strength trigger, choose
structure by risk vs opportunity cost **at that moment**. Sleeve sized
by Test #111 alignment score: >=0.20 -> 50%, else 30%.

## Trigger (tested #107/#109 strength state)
Held names only (holdings-driven from `current-holdings.json`;
IRE/ASTS/AVAV/QQQ excluded with reasons in the hook script):
price >= 10% above operative support zone top (fresh from
`zones_trendlines.json`, `support_zones + inside_zone` judged at
last close) AND ret5 >= +5%. Fires once per episode.

## Selector (`selector.py`)
Candidate grid, full term structure — weekly is a real candidate,
not excluded by assumption:
- Expiries: 7d, 14d, 30d, 45d, 90d, 180d, 1yr, 2yr, 3yr
- Strikes: -10%, -20%, -30%, -40% (delta is an output)
- Sleeves: 30%, 50%

Engine: Test #109 Monte Carlo conditioned on current state —
distance to support, room to resistance, vol regime (path vol =
RV60, entry IV = VRP x vol + maturity-flattened skew, so weekly
premium is genuinely rich at extreme IV), grade (drift mix),
catalyst proximity (jump risk concentrated at the event, where a
weekly pays). Structures roll/re-decide at expiry while the
trigger persists, so term structures compare as strategies.

Score per candidate vs holding all shares:
`DDimp60_pp + 0.5*DDimp_full_pp + 0.4*medianΔ + 0.2*meanΔ
 + 0.2*rallyΔ (opportunity cost) - assignment_rate`
Gamma/delta/assignment reported per candidate. Alert carries
best + runner-up in 2 lines; full ranked table logged to
`hidden_files/delta-risk-analyst-tables.jsonl`, every evaluation
to `hidden_files/delta-risk-analyst-log.jsonl`.

Premium at modeled mid, no haircut (Ani fills at mid, incl.
far-OTM; confirmed Dec 13). Schwab Tier 4 margin (Ani Dec 13):
margin not a binding constraint; audit guards informational. Modeled
because no real chain quote source exists here (Yahoo options
401, cached chains cap 65 DTE) — labeled modeled in the alert.

## Validation (`validate_selector.py`)
Selector pick vs fixed template (-20%, 365d, 50% sleeve) vs Hold
on the 59 historical #107/#109 trigger episodes, realized on
actual forward paths, 252 sessions. Results:
`validation-results.json`.

## Live wiring
Hook `delta-risk-analyst-alerts` (60s poll, Mon-Fri 04:00-20:00
ET, fetch throttles mirror risk-transfer hook). Script:
`~/hooks/scripts/delta-risk-analyst-alerts.sh`, mirrored at
`ops/hooks/scripts/` + definition `ops/hooks/`.
State published every evaluation to
`hidden_files/delta-analyst-state.json`; Stock Dashboard and
DeepMatter desk read that one file through shared compose
(`dashboard/shared/compose/delta.ts`): per held ticker analyst line
(trigger distance / alignment / structure), floating CONVERT card
when triggered. EOD + pre-market notes carry analyst state.
All evaluations + ranked tables logged for live outcome monitor.

## Audit guards (2026-12-13)
`audit-2026-12-13.md`: common money-moving gaps ranked (liquidity/
fills, margin stacking, delta drift, IV crush/term structure,
correlation, sizing vs break-even, roll/profit-take, gap
calibration). Hook fire payload carries `guards` warnings;
trigger/sizing/selector unchanged.

## Snapback re-entry + covered-call side (Tests #112-#114, 2026-12-13)
Ani asked whether strong snapback is accounted for and directed
the sell-call side to handle the same situations as sell-puts.
Tested, none passed frozen bars, nothing added live:
- #112 RECONVERT triggers (EMA9/VWAP/trend/alignment/delta/entry)
  fired median day 8-16 and undid the conversion; MC DD cost
  -5 to -10pp. FAIL.
- #114 deep-dip-armed (-10% first) capture on snapback subset
  +4.5 to +6.6pp historical, but MC DD cost -3 to -7pp and
  overall ret ~+1pp. FAIL. Restoring delta restores both ways.
- #113 covered calls: upside gate (room<=10%, rich IV; live
  would also block grade A/A+, catalyst<=10d) protected rally
  (-0.19pp give-up) but DD gain only +0.45pp; both/collar
  +0.11pp vs put; uncover +0.25pp rally; call selector would
  cap recovery (3yr/+10% best even upside-expected). FAIL.
Snapback accounting remains the selector rally opportunity-cost
term. Replay with all layers: replay-2026-12-07/ full-system.

## Test #115 convex staged snapback (2026-12-13)
Ani rejected #112/#114 as unconvincing. #115 (memo +
registration pushed before results, 8cb4fef9): deep dip +
combined reversal score >=4/6, stage 1 long 180d ATM/+30 call
spread (bounded whipsaw), stage 2 shares restored at entry
reclaim. Historical bars PASS (snap +4.64pp, DD -0.34pp,
whipsaw -0.25pp vs -7.99pp full reconvert); MC bar FAIL
(snap median wealth -0.16/-0.70pts, DD -2.97/-5.15pp).
Spread-only DD -1.4pp both sigmas: convexity bounds whipsaw,
but debit at elevated IV + late trigger (median session
26-39) eats capture, and stage-2 full restoration re-imports
drawdown in MC. Nothing integrated; next formulation needs
earlier/cheaper convexity + partial stage-2, new registration.

## Test #116 leading convex snapback (2026-12-13)
Memo + registration pushed before results (38cdf215):
thrust-weighted continuous alignment trigger (VWAP/EMA9/
slope/thrust/volume/trend-distance/level/IV, ATR-normalized),
60d ATM/entry-wing spread, partial stage two (half at entry,
rest at +10%). Leading bar PASS: median trigger session 28
hist vs 39 #115, lag from arming 9 vs 20 sessions (9 vs
18/14 MC), debit 1.75 vs 4.07 pts, whipsaw bounded better.
All other bars FAIL: 60d expiry too short for real snapbacks
(stage-2a 30% of triggers, hist snap -0.78pp; 90d sensitivity
snap +4.28pp), MC snap median wealth -0.32/-1.01pts, DD
-2.84/-4.97pp. Spread-only DD -0.6pp but capture ~+0.4pp:
stage-2 restoration remains capture and drawdown in one.
Nothing integrated; next formulation = 90d spread + stage 2
gated by alignment state at reclaim, new registration.
Last-week replay: IREN armed Dec 11, SNDK armed Dec 10,
neither fired by Dec 11; P&L = hold-to-expiry both names.

## Test #117 gated stage-two snapback (2026-12-13)
90d entry-wing spread + alignment-gated partial stage 2.
Hist bars PASS (snap +4.28pp, DD -0.31pp), MC FAIL
(snap median wealth +0.09/-0.66pts, DD -2.96/-5.10pp).
Gate never binds: identical to ungated, median delay 0 —
entry reclaim at daily close already implies alignment
confirmation. Share restoration remains the unsolved
piece; next candidates intraday thrust confirmation,
options-only delta ramp, or larger spread-only sizing.
Nothing integrated.
