# Test #119 memo — self-financing roll / longer life
# (2026-12-13, before results; continues #118 same run)

#118 verdict: rolls = debit stacking. Bounded loss per
structure, not per episode. No-roll 2x entry-wing 90d:
best MC profile (DD -1.45/-1.52, snapMed +0.50/+1.73)
but hist snap -0.05pp, wing cap + 90d expiry before hist
recoveries complete. Share restoration (#117) hist snap
+4.28 but MC DD -2.96/-5.10.

Design reasoning, not fitted:
1. Self-financing roll: roll only once, at >=110 (skip
   100, where spread is near wing cap and new debit is
   largest relative to remaining upside), quantity set so
   new debit = sale proceeds (net zero cash), cap 2x.
   Episode max loss stays initial debit by construction.
   Delta still ramps: proceeds at 110 are near width
   value, buying ATM/+25 convexity further out.
2. Longer life without rolls: 180d entry-wing 2x and
   180d ATM/+30 1.5x sensitivities test whether hist
   capture failure was expiry/wing, at debit cost.
3. Primary = SELF_FIN_2X. Bars identical #117/#118.
   Intraday still not honestly testable (episode dates).
