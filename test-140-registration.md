# Test #140 registration — multi-timeframe conflict gate on trim alerts (2026-12-22)

Prompt: Ani, after IREN Dec 22 ~$12.24 broke daily $12.50 support and
sat below VWAP ~$12.38 (trim alert fired) while weekly lows were
$12.03 (wk Dec 7), $11.07 (wk Dec 14), $11.34 (late Nov) — price was
inside the weekly base. Buddy revised to hold core / trim bounce.
Ani: "why just weekly? would you not compare more timeframes?" then
approved testing. TEST ONLY. No live rule/alert/grade/level/dashboard
change, no trades. Dec 22 IREN is a case study, not proof.

Question: when a daily/intraday trim trigger fires but higher
timeframes say price is at support / stretched into a base, does
deferring the trim (trim the bounce, or trim on a higher-TF break)
beat trimming immediately, after costs, including downside?

## Design (two arms, both point-in-time, completed bars only)

Universe: expanded board+earnings universe (~129 names, as #139);
current grades are a lookahead proxy, slice only. Survivorship in
current universe. No archived zone/grade/destination/catalyst history
exists, so destination eligibility and catalyst guard are logged as
features in shadow only, NOT backtested; stated plainly.

### Arm D — daily, 5y daily bars
Event (decision at close t, execute next open): close below prior-day
low AND close below daily EMA21 (daily weakness trim trigger proxy).
Features at t (prior completed bars only):
- Weekly support = min low of prior 4 completed weeks; monthly
  support = min low of prior 3 completed months. Proximity in daily
  ATR14 units: (close/support - 1)/ATRfrac.
- Weekly/monthly EMA21 vs EMA50 curve state (completed TF closes).
- Daily EMA21/50 state, distance to EMA21 in ATR, ret20, basket
  5d return, QQQ 5d, VIX/VIX3M contango (prior close), regime proxy
  from QQQ vs EMA50 + 20d drawdown (bull/recovery/correction/bear)
  and backwardation flag.
Policies (15% sleeve, cost 0.05%/leg, sensitivity 0.10/0.25):
- P0 current: trim next open, always.
- P1 gate0.5: if within 0.5 ATR above weekly OR monthly support
  (and not already >0.5 ATR below it), defer: trim on first bounce
  close >= trigger close + 0.5 ATR within 10 sessions (next open),
  or on close below that support (next open), whichever first;
  if neither in 10 sessions, hold (no trim).
- Predeclared sensitivities: gate width 0.25 / 1.0 ATR; weekly-only;
  monthly-only; defer window 5 sessions.
Baselines: hold-all (0); P0 is the dumb/current baseline the gate
must beat on the conflict subset and not lose on the full set.

### Arm I — intraday, 5m/60d
Decision bar 15:00 ET (completed bars to 15:00): price below
prior-day low AND below session VWAP (intraday trim trigger proxy,
mirrors Dec 22 closing-window alert). Features: VWAP extension in
ATR, 15m/1H/4H trend (last completed bar close vs its EMA9 / prior
bar), daily EMA21 state, weekly/monthly support proximity (as Arm D,
prior completed TF), basket return to 15:00, contango.
Policies: trim at 15:05 bar open (P0) vs gate0.5 defer to bounce
(close >= decision price + 0.5 ATR, next bar/session open) or
higher-TF break close, window 5 sessions; sensitivities as Arm D.

## Outcomes
pp vs hold-all for 15% sleeve at close (Arm I), +1, +5, +20 (Arm D)
sessions; mean/median/win/p10 worst-decile/worst; n events, distinct
days, tickers (clustering); conflict-subset vs non-conflict;
regime slices (bull/recovery/correction/bear/backwardation);
bounce-capture rate, break rate, never-trimmed rate, missed-run
(hold beat trim by >1 ATR), false-positive deferrals (deferral then
break below support = sold lower); MAE after decision; slippage
sensitivity; walk-forward halves; IREN-only slice; Dec 22 IREN case
reported separately, excluded from any fitting.
Quote bucket/condition/n first time. Profit/loss asymmetry: report
mean alongside p10/worst and missed-run cost; best return includes
minimizing losses.

## Adoption bars (unchanged, #131/#139)
Backtest alone authorizes nothing live. Silent shadow logging only if
primary gate0.5 beats P0 after costs on the conflict subset at +5
(Arm D) without worse p10, with non-trivial n, and does not lose on
the full event set. Live consideration requires forward shadow
>=30 triggers or 60 trading days (later), mean >0 after costs vs
current policy, win >=55%, worst decile no worse than current,
system prompts before Ani >=80%, downside no worse with clear
risk-adjusted benefit, then Ani's adoption. Failed formulation !=
failed idea. No bar moving; sensitivities are exploratory if primary
fails.

## Amendment v2 (2026-12-22, after v1 run + Dec 22 replay, before v2 results)
v1 floor-proximity missed the prompting case: IREN Dec 22 15:00
$12.27 was 1.04 ATR above the 4-week floor $11.07 and 0.79 ATR above
the monthly floor $11.34, so v1 said trim_now — yet price sat inside
the weekly base whose lows cluster $11.07/$11.34/$12.03. Doctrine
already treats support as a zone (lo-hi), not a floor single.
v2 (exploratory formulation, informed by the case, disclosed):
support zone per TF from prior 8 completed weeks / 6 completed
months: lo = min TF low; hi = highest TF low within 1.0 daily ATR
above lo (the clustered base lows). Conflict = price within
[-0.5, +0.5] ATR of zone hi. Deferral break = close below zone lo.
All other definitions, policies, outcomes, bars unchanged. v1
results remain reported; v2 cannot be promoted live on this sample;
shadow logging, if started, logs both v1 and v2 flags.
