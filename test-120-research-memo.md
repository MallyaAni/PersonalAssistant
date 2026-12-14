# Test #120 memo — debit-budget sizing + self-financing roll
# (2026-12-13, before results; continues #119 same run)

#119: self-financing roll works (MC DD inside bar, hist
snap +2.90 vs +3 bar). Fixed 2x under-captures, 3x
over-risks MC DD. Unit debit varies by IV regime
(hist 3.71pts at 2x, MC sigma1 4.51pts): fixed share
multiple spends more risk exactly when convexity is
expensive. Principled fix: constant debit budget.
Quantity = budget_pts*100 / unit_debit, capped [1x,3x]
sleeve shares. Budget 5pts primary (~2.7x hist, ~2.2x
MC sigma1, ~2.3x sigma0.6 by arithmetic from #119
debits, not fitted to outcomes). Self-financing roll
at >=110 as #119. Sensitivities budget 4/6pts, 180d
initial spread at budget 5. Bars identical.
