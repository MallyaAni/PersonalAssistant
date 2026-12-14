# Test #121 — Hybrid quarter share restoration
# (registered 2026-12-13, before results; memo test-121-research-memo.md)
Setup/trigger/bars/metrics frozen identical to #118-#120.
Primary HYBRID_QTR: trigger 90d entry-wing spread 2x;
first close >=110 spread+put alive: self-financing roll
(as #119) AND restore 25% of sleeve shares (buy back
25% of put qty at mid, rebuy shares). No further action.
Sensitivities HYBRID_HALF (50%), HYBRID_QTR_100 (at
>=100), HYBRID_QTR_NOROLL, SELF_FIN_2X, BENCH117,
SPREAD_ONLY_1X, BENCH115, DEEP_EMA9, FIXED20_STAGED.
Bars 1-5 identical, primary HYBRID_QTR. Pass -> wire
alert-only + parity + notes, push via gh-ssh.sh.
Fail -> mechanism + next. Replay trigger unchanged.

## Outcome (2026-12-13)
Bars 1 PASS, 2 PASS, 3 FAIL, 4 FAIL, 5 PASS.
HYBRID_QTR hist snap +3.96 ret +0.84 DD -0.57; robust
snap +4.77. MC primary DD -2.25/-2.72 (bar -2),
snapMed -0.07/+0.37 (bar +2), logW -0.018/+0.067.
Quarter restoration adds hist capture efficiently
(+1.06pp snap over options-only) but MC DD cost is
superlinear vs fraction in rollover paths, and median
MC snapback wealth remains the binding bar across
#115-#121: median simulated snapback is modest, debit
and restoration costs eat it, mean capture is tail-driven.
Formulation vs idea: trigger, entry-wing convexity,
self-financing roll, small restoration are validated
components; no formulation yet passes frozen MC bars.
Next mechanism: intraday thrust confirmation (needs
intraday episode data, currently unavailable) or
state-conditional restoration fraction (restore only
when alignment/vol regime separates, tested as new
registration, not fitted here). Nothing integrated
live; put conversion remains live system. Replay:
neither fired by Dec 11, P&L put-only IREN -11.7%
vs hold -17.7%, SNDK -7.0% vs -10.7%.
