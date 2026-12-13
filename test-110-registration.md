# Test #110 — EMA-extension timing for delta risk analyst (registered 2026-12-13, before results)

Ani (voice, Dec 13): "Are you not seeing the distance to the EMAs?"
Current trigger (dist-to-support >=10% + ret5 >=5%, 60s poll) cannot
tell spike top from fade. Question: does EMA extension time the
conversion better, and does it differentiate structure choice?

## Data
59 strength episodes from #107/#109 (test-107/results_raw.json).
Daily OHLC from Yahoo chart API (10y), EMA9/EMA21 on closes,
ATR14 (Wilder). Extension at trigger: ext9 = close/EMA9-1,
ext21 = close/EMA21-1, ext9_atr = (close-EMA9)/ATR14.
VWAP stretch: intraday data does not exist for these historical
episodes (5m max 60d, #105); VWAP is live-only state, noted, not
tested here. No hindsight in EMA/ATR (PIT closes only).

## Timing arms (convert a 50% sleeve; structures: weekly 14d/-10%
and long 365d/-20%, modeled mid premium from event ATM IV,
selector.simulate mechanics, roll while trigger persists)
Horizon 252 sessions from trigger date t0; shares held until the
arm's conversion session. Episodes need >=200 forward sessions.
- T0: convert at t0 (current trigger).
- MAXEXT5: convert at max ext9 session in [t0, t0+5].
  LOOKAHEAD — diagnostic upper bound only, never adoptable.
- EXTTHR: first session in [t0, t0+5] with ext9 >= 8%; if none,
  convert at t0+5. (Causal; threshold frozen here, not tuned.)
- CONFIRM: convert at t0+1 only if close(t0+1) > close(t0)
  (strength confirmed); else convert at t0+5.
- DELAY5: convert at t0+5 (control; #107 Delayed+10 was much worse).
- Hold: never convert.

## Structure differentiation
Bucket episodes by ext9 at t0 (terciles, cut points reported).
Per bucket: forward hold ret/DD, and conversion benefit
(DD improvement vs Hold, ret delta vs Hold) for weekly vs long.
Claim requires monotone-ish pattern + bucket n>=10.

## Simulation check
selector.select on IREN-like state (110% vol) at ext9 levels
0/4/8/12/16% mapped to room-to-resistance/drift state ONLY if
historical buckets support a mapping; else report selector is
extension-blind and what state input would be needed. (Selector
has no EMA input today — this test decides whether to add one.)

## Bars (frozen)
1. A causal timing arm (EXTTHR or CONFIRM) beats T0 on mean DD
   (paired bootstrap 95% CI excl 0) without mean ret worse by
   >2pp, in at least one structure, and not worse on DD in the
   other structure. -> integrate that timing into alert.
2. MAXEXT5 vs T0 gap reported as timing headroom; if headroom
   <1pp DD, timing is not the binding problem, say so.
3. Differentiation: weekly benefit minus long benefit differs
   across ext9 terciles by >=2pp DD with sign consistent with
   "weekly at extreme, long at moderate" -> add ext9 to selector
   state; else no selector change.
Alert-only either way. No live rule change beyond alert trigger
refinement if bar 1 passes. Premium modeled mid (Ani fills mid).

## Outcome (2026-12-13)
n=39 episodes with >=200 forward sessions, 17 names. ext9 at
trigger mean +6.9%, median +5.4%, terciles +4.1/+6.5%.
- Bar 1 FAIL: no causal timing arm beats T0. EXTTHR weekly DD
  +1.01pp CI[-0.96,+3.17] (incl 0), long -0.24pp; CONFIRM worse.
- Bar 2: MAXEXT5 lookahead headroom ~0pp DD both structures
  (weekly -0.03, long -0.20) and ret much worse. Session-level
  timing within 5 sessions is NOT the binding problem; firing at
  first trigger is as good as it gets at daily granularity.
  Intraday spike-vs-fade timing remains untested (no intraday
  history for episodes; VWAP/EMA intraday is live-log only).
- Bar 3 FAIL: long DD benefit beats weekly in every ext9 bucket
  (+10.5/+12.0/+11.7pp vs +4.4/-0.2/+3.5pp); differentiation
  -2.1pp, wrong sign. EMA extension does not justify weekly.
- But ext9 predicts risk: high-ext bucket hold DD -44.8% vs
  low -32.6%. Extension = urgency/context, not timing gate.
Integration: ext9/ext21 added to hook eval log, selector state
payload, and alert line (visibility). Trigger unchanged.
Detail: test-110/summary.json, test-110/run.py.
