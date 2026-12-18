# Test #131 summary — intraday reversal/rotation A-R (2026-12-18)

Registration: ../test-131-registration.md (written before running; E-R
appended before running, bars unchanged).
Data: Yahoo 5m, 60d range = 33 complete sessions per ticker, 65
daily_grades tickers, no fetch failures; daily 1y for context/forward.
Current grades applied historically = lookahead proxy. Ceiling =
prior-20 high proxy. One regime window; overlapping events.
Outcomes: +1/+5 session close. Trim scenarios report benefit on a
12.5% sleeve (-12.5% x hold return); buys net 0.10% cost.
Controls in results.json: same-clock-time all ticker-days, QQQ matched.

## Results (mean % / win % / n, +1 then +5)
- A extended trim: +0.50/68.8/n16, +1.31/91.7/n12 — promising, small n.
- B flush+reclaim (A/A+, basket-confirmed): -4.93/50/n2, +5.19/50/n2 —
  inconclusive, n=2. Formulation too strict to sample in 33 sessions.
- C catch-up breakout (B): -2.46/50/n24, -7.49/15/n20 — FAILS in this
  window. Buying B-grade lagger breakouts lost badly vs QQQ (-0.58 +1).
  Dec 18 IREN was the exception, not the rule in this sample.
- D rotation A->B/C: +0.22/75/n8, +0.15/57/n7 — promising, tiny n.
- E gap-up fade proxy (trim): -0.02/47.9/n242, +0.19/56.1/n214 — weak.
- F gap-down reclaim (buy): -0.88/42.4/n436, -0.42/43.5/n414 — fails.
- G bull trap (trim): +0.13/62.1/n153, +0.27/63/n135 — passes screen.
- H ceiling rejection x2 (trim): +0.27/72.7/n22, +0.48/68.8/n16 — promising.
- I divergence strength (hold): -0.62/42.3/n397, -1.21/44.1/n363 — fails;
  strength vs basket mean-reverts. Weakness trim: -0.08/47/n385 — no edge.
- J leader-to-lagger: n=1, negative — inconclusive.
- N climax low reclaim (buy): -0.45/35.7/n42, -3.15/23.7/n38 — fails.
  N climax high fade (trim): +0.11/57.1/n28, +0.16/57.7/n26 — mild.
- O support loss reclaimed (hold): -0.11/46.8/n387, -1.79/37.9/n348 —
  reclaim alone is not safety. Not reclaimed (trim): +0.01/54.8/n739,
  -0.21/49.2/n655 — no edge at +5.
- R quiet drift (buy): -0.29/43.5/n393, -1.67/39.8/n329 — fails in window.

Shadow-only (cannot backtest honestly): K news (no timestamped feed),
L index/forced flow/MOC (no flow data), M macro spike (timestamps/
surprises not archived, tiny sample), P short squeeze (short interest
not point-in-time), Q extended+earnings (dates not point-in-time).

## Verdict
No live rule/alert change. Backtest screens formulations only; go-live
bars unchanged: forward shadow >=30 triggers/scenario or 60 trading
days, mean >0 after costs, win >=55%, worst decile no worse than
holding, system prompts before Ani >=80%.
Trim-side scenarios (A/G/H) screen best; buy-side reclaim/catch-up
formulations (B/C/F/N-low/R) fail or are unsampled in this window —
consistent with Test #124. Shadow logger:
scripts/shadow_intraday_scenarios.py (append-only JSONL, no pings;
--scan intraday, --manual K/L/M/P/Q, --score fills +1/+5 vs QQQ).
Remaining before live: run shadow scan on a schedule (parent/Ani to
approve hook), accumulate sample, score prompt origin honestly.
