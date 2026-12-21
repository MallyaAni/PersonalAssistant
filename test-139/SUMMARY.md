# Test #139 summary — opening-rejection trim (2026-12-21)

Registration: ../test-139-registration.md (pre-registered before run;
one disclosed data-bug amendment for 1m volume history, no threshold
change). Ani: "No, first test it." TEST ONLY — nothing live changed,
no alert/hook/grade/dashboard change, no trades.

Data: Yahoo 5m/60d + daily 1y + 1m/7d, 129/129 names loaded,
4,352 ticker-days (5m), 892 (1m). Sleeve 15%, execution next bar
open, costs 0.05%/leg base. pp vs hold-all. One recent regime,
date-clustered, current-universe survivorship, grades lookahead proxy.
Hourly history cannot resolve opening rejection; not used as 1m proof.

## Plain verdict
Primary formulation REJECTED as a live candidate: too strict to
sample and it would not have fired on the prompting IREN day.
The predeclared no-volume-gate sensitivity is a real shadow
hypothesis, not evidence for a live alert. Recommendation:
shadow-log only (that variant), if Ani approves a logger; no live
alert. Failed formulation != failed idea.

## Primary (5m, W15, all gates incl volume>=1.5x)
n=2 events, 1 day (both 2026-12-21: NVDA, SMR), 0 IREN.
Close trim-cash +0.647pp mean/100% win (n2); +1/+5 not yet mature.
Useless sample; clustering total. W5 variant n=4/3 days, close
-0.031pp mean sign-flip median -0.186, win 25% — no.
1m exact: W1 n=0, W5 n=3/2 days close +0.096pp mean, median
-0.209, win 33% — no validation at 1m granularity.

Why IREN Dec 21 did not fire: at 1m, basket was still +0.14%
(basket-down gate blocked; vol ratio 1.54, rejection 0.354 ATR,
exec would-be $14.26, close benefit +0.805pp trim-cash but strict
VWAP-reclaim rebuy at $14.39 next minutes flipped it to -0.140pp).
At 15m, basket -2.66% and rejection 0.543 ATR, but volume ratio
1.41x < 1.5 gate. Exec would-be $13.99, close +0.529pp trim-cash,
no reclaim. The gates that make it "confirmed" make it late/rare.

## Predeclared sensitivity: no volume gate (exploratory selection)
n=41 events, 12 days, 35 tickers — but 15/41 on 2026-11-13 and
8/41 on 2026-12-21 (56% two days). Trim-cash vs hold:
- close +0.111pp mean / +0.043 median / 61.0% win / p10 -0.172 (n41)
- +1 +0.235pp / 81.8% (n33); +5 +0.928pp / +0.855 median / 87.9%
  win / p10 -0.092 / worst -1.438 (n33)
- Slippage: close still +0.073pp at 0.25%/leg; +5 +0.891pp.
- Halves by event-day: first close +0.075 (n24), +5 +1.034 (n24);
  second close +0.161 (n17), +5 +0.646 (n9, Dec 21 immature).
- Fade median -1.29% in 90m; MAE median +0.97%.
- BUT trim+strict VWAP-reclaim rebuy destroys it: rebuy fires
  92.7% (opening VWAP is noisy), close +0.044pp/39% win,
  +5 +0.039pp/39%. Benefit lives in staying trimmed/rotating,
  not in fast reclaim rebuy. False-positive rate 34.1%.
- IREN slice n=1 (Dec 21 itself). Builders n=2. No per-name claim.
- +5 hold return on these days averaged -6.24%: sample is a
  selloff window; +5 number is regime-flattered, do not extrapolate.

Other sensitivities: basket-any close -0.125pp/25% (n12) — basket
gate earns its place. Trend-any +0.174pp close but worst -4.281pp
at +5 (n16/3 days). Contango-any +5 -0.566pp/0% (n5) — backwardation
counterpart consistent with #135/#136: do not trim into backwardation.
Rejection 0.15/0.35 ATR barely changes n (volume gate binds).

## Baselines (same data/costs)
- Hold = 0 by construction.
- Sell sleeve at open on no-vol-gate event days: close +0.345pp/
  87.8% (n41), +5 +1.147pp/93.9% (n33) — better than waiting for
  rejection confirmation; opening strength itself was the tell in
  this window, but that is not an executable rule without knowing
  the day qualifies (lookahead in event selection).
- Simple first-15m fade, all ticker-days close<open: close
  +0.025pp/53.4% (n2128), +5 -0.036pp (n1839) — weak/fails +5.
  Gates add value vs dumb fade at close.
- All ticker-days sell at W15: close +0.054pp (n4352) — recent
  window drift; dumb baseline is not zero here, another reason
  the +5 numbers flatter.
- Close-based proxy (close below prior-20 low, trim next open):
  +5 -0.345pp/40.1% (n579) — selling confirmed support breaks
  lost in this window (bounce regime), consistent with doctrine
  against trimming washouts; proxy is cruder than Ani's levels.
- Main-cell stretch (#135 rule, 5m): close +0.068pp/60.5% (n263),
  +5 +0.877pp/75.4% (n228) — broader, better sampled than #139.

## Decision
Ran: primary + grid + baselines above. Did not run: longer-history
1m/5m (Yahoo limits), premarket-strength variant (no archived
premarket bars), options/gamma, real spread/latency.
Live status: NOT live. Shadow logging APPROVED by Ani Dec 21, 2026
(best-return path, explicitly including minimizing losses) and
implemented in scripts/shadow_intraday_scenarios.py under the
existing 15m shadow cron: scenario
test139_opening_rejection_no_volume, prompt_origin=system, no
pings. Forward sample starts 2026-12-22; Dec 21 replay-verified
(8 events incl. IREN once, rerun adds none) but excluded from the
forward count. Primary strict match kept as a separated flag only.
Outcomes record trim-vs-hold pp close/+1/+5, opportunity cost,
MAE/fade and false positives; evaluation is risk-adjusted
(downside/worst decile/MAE/false-positive/opportunity cost weighed
with mean/win). Live alert would require forward shadow >=30
triggers or 60 trading days (later), mean >0 after costs,
win >=55%, worst decile no worse than holding, system-first
>=80%, downside no worse than holding, then Ani adoption.
A rebuy rule for this signal needs its own test — strict VWAP
reclaim failed here.
Files: run.py, results.json, ../test-139-registration.md.
