# Test #120 — Debit-budget sizing + self-financing roll
# (registered 2026-12-13, before results; memo test-120-research-memo.md)
Setup/trigger/bars/metrics frozen identical to #118/#119.
Primary BUDGET5_SELFFIN: trigger buy 90d entry-wing
spread, quantity = clip(500/unit_debit, 1x, 3x sleeve
shares) (5pts per 100 start at risk), modeled mid.
One self-financing roll at first close >=110 while
spread+put alive: sell, buy 90d ATM/+25 quantity =
min(initial qty, proceeds/unit debit), net zero.
Shares never restored; put to expiry.
Sensitivities: BUDGET4, BUDGET6, BUDGET5_180 (180d
initial), SELF_FIN_2X (#119), LEAD180_ENTRY_2X,
BENCH117, SPREAD_ONLY_1X, BENCH115, DEEP_EMA9,
FIXED20_STAGED. Bars 1-5 identical, primary BUDGET5.
Pass -> wire alert-only + parity + notes, push.
Fail -> mechanism + next formulation same run.
Replay IREN/SNDK trigger unchanged.

## Outcome (2026-12-13)
Bars 1 FAIL, 2 PASS, 3 FAIL, 4 FAIL, 5 PASS.
BUDGET5 hist snap +2.12 (worse than fixed 2x +2.90
despite debit 4.78 vs 3.71pts): debit-budget sizing is
inversely correlated with episode IV, and high-IV
episodes are where snapback capture lives; constant
debit under-sizes exactly those. MC similar to #119.
Mechanism rejected. Next (#121 same run): hybrid —
self-financing spread 2x plus SMALL partial share
restoration (25% sleeve at >=110), bounding MC DD
re-import by fraction while restoring share delta
that options-only cannot deliver hist.
