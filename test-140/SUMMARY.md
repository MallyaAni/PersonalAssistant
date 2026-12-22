# Test #140 — multi-timeframe conflict gate on trim alerts (2026-12-22)

Ani approved testing after IREN Dec 22: daily support/VWAP said trim,
weekly base said hold. "Why just weekly? would you not compare more
timeframes?" TEST ONLY — no live rule/alert/grade/level changed.

## Plain verdict
- What ran: Arm D daily 5y, 12,096 trim-trigger events (close below
  prior-day low + below EMA21), 128 tickers, 1,124 days. Arm I
  intraday 5m/60d, 1,083 events at 15:00 (below prior-day low +
  below VWAP), 33 days. 15% sleeve, 0.05%/leg costs. Current policy
  P0 = trim immediately; gate = defer to bounce (+0.5 ATR close) or
  higher-TF support break, else hold.
- v1 floor-proximity formulation FAILED the prompting case: IREN
  Dec 22 15:00 $12.27 was 1.04 ATR above the weekly floor $11.07,
  so v1 said trim_now. Its backtest was near-neutral anyway
  (conflict subset n=3,261: gate-P0 +0.002pp at +5, win 48.0%).
- v2 zone formulation (amendment disclosed in registration, informed
  by the case): support zone = clustered prior TF lows, conflict =
  within 0.5 ATR of zone top. IREN zone $11.07-$12.03 → conflict,
  hold/trim bounce. Backtest supports shadow logging, NOT live use.

## Results (pp vs hold-all, 15% sleeve; gate minus current)
- Arm D zone-conflict bucket, n=2,618 / 746 days: +5 gate-P0
  +0.050pp, win 52.8%, p10 of diff -0.819pp. Policy means at +5:
  gate -0.079pp (p10 -0.991) vs current -0.129pp (p10 -1.354).
  +20: gate-P0 +0.010pp, win 52.6%. Full set n=12,085: +0.011pp
  at +5 — gate does not lose overall. Modes: bounce 1,320,
  break 1,256, never trimmed 42.
- Arm I zone-conflict bucket, n=316 / 28 days: close gate-P0
  -0.024pp (deferring loses same-day, win 40.8%), +1 -0.025pp,
  +5 +0.250pp, win 55.8%, p10 of diff -1.156pp. Policy +5: gate
  -0.153pp (p10 -1.700) vs current -0.403pp (p10 -2.643).
  Modes: bounce 127, break 174, never 15.
- Regimes (Arm D zone-conflict, gate-P0 +5): backwardation
  +0.336pp/60.3%/n=252; correction +0.036/55.4%/n=525; bull
  +0.033/52.8%/n=1,191; bear +0.009/48.8%/n=514; recovery
  -0.133/44.0%/n=134 — gate HURTS in recovery (deferring trims
  into a recovering tape sells lower / misses). Regime matters;
  no blanket live rule.
- Walk-forward (v1, full set): first half -0.002pp, second
  +0.003pp at +5 — sign flip, weak. Slippage: extra 0.10%/leg
  turns v1 full-set diff negative (-0.004pp); v2 margin is larger
  but still small daily. IREN-only daily slice n=118: gate-P0
  -0.009pp at +5 (v1) — no IREN-specific edge claimed.
- Both policies lose vs hold-all on average at +5/+20 in these
  trigger buckets (trimming weakness is generally poor); the gate
  loses less. That is the honest frame: conflict gate = damage
  reduction on a trim trigger, not alpha.

## Data limits
No archived zone/grade/destination/catalyst history: destination
eligibility and catalyst guard not backtested (logged as shadow
features only where available). Current grades = lookahead proxy,
slice only. Survivorship in current universe. Intraday arm is one
60-day regime, 33 days, clustered. Weekly/monthly curve, 4H/1H/15m
trend, basket, contango logged as features; not all sliced (sample
discipline — features for forward dataset, not hard rules).

## Shadow logging (started, silent)
Scenario `test140_mtf_conflict_gate` in
scripts/shadow_intraday_scenarios.py under existing cron
shadow-intraday-scenarios-scan (15m). Forward from 2026-12-23;
Dec 22 replay-verified (24 triggers, 6 zone-conflict incl. IREN
hold_trim_bounce), never counted forward. One per ticker/day,
prompt_origin=system, no pings, no live change. Scores
gate-vs-current pp at close/+1/+5, gate mode. Self-test PASS.

## Proposed alert wording (NOT live; Ani adoption required)
Hold — IREN $12.27 broke daily support, inside weekly/monthly base $11.07-$12.03.
Lean: trim ~15% on bounce or on close below $11.07.

## Bars / decision for Ani
Backtest authorizes nothing live. Live consideration: forward
shadow >=30 conflict triggers or 60 trading days (later), mean >0
vs current after costs, win >=55%, worst decile no worse than
current, system-first >=80%, downside weighed, then Ani adopts.
Decision now: none required — shadow runs silently. Ani may
instead adopt the conflict warning wording live (action change =
adoption decision), or kill the shadow.
