# Test #119 — Self-financing roll, longer-dated spread
# (registered 2026-12-13, before results; memo test-119-research-memo.md)

Setup/trigger/bars/metrics frozen identical to #118.
Primary SELF_FIN_2X: trigger buy 90d entry-wing spread
2x sleeve. One roll at first close >=110 while spread
alive and put alive: sell spread, buy 90d ATM/+25 spread
quantity = min(2x sleeve, proceeds / unit debit), net
cash zero before fees. No other rolls. Shares never
restored; put to expiry.
Sensitivities: SELF_FIN_3X (initial 3x), SELF_FIN_2X_100
(roll at >=100), LEAD180_ENTRY_2X (180d entry-wing 2x
no roll), LEAD180_WIDE_15X (180d ATM/+30 1.5x no roll),
NOROLL_2X (#118), BENCH117, SPREAD_ONLY_1X, BENCH115,
DEEP_EMA9, FIXED20_STAGED.
Bars 1-5 identical to #117/#118, primary SELF_FIN_2X.
Pass -> wire alert-only + dashboard/desk parity + notes,
commit/push scripts/gh-ssh.sh. Fail -> mechanism + next.
Replay IREN/SNDK as #118 (trigger unchanged).

## Outcome (2026-12-13)
Bars 1 FAIL (snap +2.90 vs +3), 2 PASS, 3 FAIL, 4 FAIL,
5 PASS. SELF_FIN_2X: hist ret +0.59 DD -0.57; MC DD
-1.77/-1.71 (pass), ret -0.58/-0.50 (pass), snapMed
-0.11/+0.85 (bar +2), logW -0.018/+0.034. Self-financing
fixed roll debit stacking (#118 MC DD -3.23/-3.40 ->
-1.77/-1.71) and hist capture nearly bar. 3x hist snap
+4.36 but MC DD -2.74/-2.65 fails. Binding constraint is
now initial debit vs capture tradeoff across IV regimes:
fixed share multiple over-sizes high-IV, under-sizes
low-IV. Next (#120 same run): debit-budget sizing
(constant pts at risk, quantity from unit debit) +
self-financing roll. Replay unchanged, neither fired.
