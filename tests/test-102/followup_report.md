# Test #102 follow-up — timing/churn decomposition (Ani directed 2026-12-12 evening)

EXPLORATORY / POST-HOC. No live rule change, no adoption. Cache only, no new
ThetaData pull, no key. Same fills/costs/PIT rules as the registered run.
Reproduction check: A/C/D/B ret60 vs `full_results_raw.json` max diff = 0.0
(exact) — `followup.py`, `followup_analysis.py`, `followup_b.py`.

Ani's critique, tested: shares drop more than short puts (delta <1), so the
result depends on WHEN puts were sold relative to the drop; and D's churn may
have restored full share exposure right before drops.

## Answer in plain language

Ani is right on both mechanisms, and they split cleanly:

1. **D's extra drawdown was mostly churn, not puts.** D chose plain cash (A)
   in 89/117 events, then traded in and out 385 times. Remove the churn
   (D-no-restore) and D's drawdown penalty vs cash shrinks from −1.37pp to
   −0.22pp — but so does its edge: +1.18pp → +0.17pp (t 0.73, not
   significant). The churn *was* the return, and the churn *was* the extra
   drawdown. It is a trend-following overlay (restore above the 20-day mean,
   recut below), not an options analyst: it re-adds full share delta after
   strength, so when strength fails it eats the drop at full size. 44 of 215
   restores were followed by a >5% fall within 10 sessions.
2. **Static put conversion (C) genuinely gives back some protection — but
   only in deep/late drops.** C has no churn, yet its maxDD is 0.99pp worse
   than cash on average. Reason: a 0.30-delta put does not stay 0.30 delta.
   C starts at ~928 delta-equivalent shares (vs 850 cash, 1000 hold) and
   averages ~968 at the trough — as price falls toward the strike, delta
   grows toward 1 (short gamma), and 24/117 events ended in assignment,
   handing the shares back mid-fall. Premium collected averaged only 0.94%
   of spot. In a shallow dip that recovers, that premium is free money vs
   cash; in a deep fall it is a small cushion on a re-acquired position.

**When selling puts beat cash:** trough within ~30 sessions and drop ≤20%
(C−A +0.6 to +2.5pp, drawdown penalty ≈0 to −1.7pp), rebound ≥15%
(+0.7/+1.6pp), sold near support (0–2% above: +0.93pp, DD −0.45pp) or well
below the 20-day mean (<−5%: +2.11pp — sold into weakness, IV rich, strike
further below a already-fallen price).
**When it didn't:** trough after day 30 (−0.31pp, DD −1.71pp — put expired/
assigned, then shares rode the late leg down), drop >20% (−0.65pp,
DD −4.37pp), ended <−10% (−1.47pp, DD −3.53pp). IV percentile did NOT
separate winners (C−A +0.55…+0.86pp across all IV buckets) — rich IV alone
is not the timing signal; price location and drop depth are.

So the original FAIL was **both**: D's bar-3 failure (DD 1.37pp worse) is
~83% churn artefact (1.14 of 1.37pp), but the underlying put conversion
also genuinely trades ~1pp of drawdown for +0.73pp return when run
unconditionally. Zone-gating the put sale (only within 2% of PIT support,
30/117 traded) kept +0.26pp (t 3.13) with DD penalty cut to −0.13pp and
Calmar 0.914 > cash 0.905 — exploratory, needs its own registration before
any live use.

## Arms (n=117, mean 60-session ret / maxDD / Calmar, vs A cash)

| arm | ret | maxDD | Calmar | vs A | NW t | DD diff vs A |
|---|---|---|---|---|---|---|
| A cash | +14.12% | −15.60% | 0.905 | — | — | — |
| Hold | +16.62% | −17.96% | 0.925 | +2.50pp | 3.84 | −2.36pp |
| B covered calls | +10.83% | −14.42% | 0.751 | −3.29pp | −1.97 | +1.18pp |
| C sell+puts (static) | +14.84% | −16.59% | 0.895 | +0.73pp | 3.15 | −0.99pp |
| C zone-gated* | +14.38% | −15.73% | 0.914 | +0.26pp | 3.13 | −0.13pp |
| D analyst (orig) | +15.30% | −16.97% | 0.902 | +1.18pp | 2.24 | −1.37pp |
| D no-restore* | +14.29% | −15.83% | 0.903 | +0.17pp | 0.73 | −0.22pp |
| D restore-strong* | +15.33% | −16.79% | 0.913 | +1.21pp | 2.17 | −1.19pp |
| B-gated hold* (room≤5%) | +13.80% | −16.32% | 0.845 | −0.32pp | −0.42 | −0.72pp |
| B-gated cash* (room≤5%) | +12.49% | −14.92% | 0.837 | −1.63pp | −2.20 | +0.68pp |
| B-gated2 hold* (room≤2%) | +15.50% | −17.18% | 0.902 | +1.38pp | 1.83 | −1.58pp |

\* exploratory post-hoc. D-restore-strong = restore only on breakout
(≥ mean20+1.0 ATR and above prior-20d high; 293 switches vs 385): kept the
return, recovered only 0.18pp of DD — stricter strength timing does not fix
restore-into-drop. B-gated: calls sold only if room to PIT resistance ≤5%
(55/117; 43 events had no overhead resistance = breakout), otherwise hold
uncovered (primary) or cash (variant). B-gated2's apparent edge is mostly
Hold beta (88/117 uncovered; still −1.12pp vs Hold, Calmar below Hold).

## Decomposition

- D−A DD: worse in 107/117, median −1.12pp — broad, not a few events
  (worst-10 = 26% of total). D−D_no_restore = +1.02pp ret (t 1.76),
  −1.14pp DD. Initial-choice-only D (A89/B13/C15) ≈ cash.
- C−A DD: worse in only 37/117, median +0.02pp, worst-10 = 67% of total —
  concentrated in deep falls: WDC 2026-07-30 (−10.81pp DD, trough −39% d54),
  AMAT 2026-06-26 (−10.10pp, −40% d55), COHR 2026-06-04 (−9.80pp, −41% d36),
  KLAC 2026-08-10 (−9.01pp, −27% d52). All late, deep troughs.
- Exposure (delta-eq shares, 1000 = full): A 850 always; C 928 day0 →
  968 at trough; D 927 window-average, 873 at trough (recuts do de-risk
  into weakness, but restores re-risk after strength); Hold 1000.
- Restores: fwd10 mean +2.32%, 59% positive — trend overlay works on
  average in this bull-leaning sample, paid for with fatter left tail.
  Recuts: fwd10 +2.97% after recut (sold, then it rose) — whipsaw cost.

## Covered calls vs upside (Ani addendum)

B lost exactly where upside was real: called-away events (48/117) B−A
−10.26pp; not called +1.56pp. End >+15% (50 events): −9.29pp. End ≤0:
+0.3/+0.8pp. But point-in-time upside predictors were weak: room to
resistance ≤2% still −2.41pp (resistance broke), no-resistance/breakout
−2.58pp, >5% above mean20 (strong trend) worst at −5.36pp, downgrade to C
−5.27pp vs to B −2.00pp, IV pct ≥80 least bad (−0.43pp). Gating on room
improved B by +2.97pp (hold variant) / +1.66pp (cash variant) but neither
beat cash or hold. Conclusion: Ani's mechanism is confirmed — covering
caps the move and the cap is where the money was — but "upside capped" was
not reliably observable at sale from zone room/trend/grade; the honest
default remains don't cover names you expect to run, and B has no
demonstrated edge here even gated.

## Verdict

Original FAIL stands. It was not a pure artefact: churn explains D's
drawdown breach, but removing churn also removes D's significant edge, and
unconditional put conversion really does exchange drawdown protection for
premium in deep/late falls. The one exploratory lead worth a fresh
pre-registered test (not live adoption): zone-gated put conversion
(sell puts only near support) — +0.26pp, t 3.13, DD ≈ cash, Calmar > cash
on n=117/30 traded. Small-n, post-hoc gate, bull-leaning sample: register
before believing.
