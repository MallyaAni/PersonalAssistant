# Test #138 — 21/50 EMA cross + curvature exit signal
Universe 127/129 names, Yahoo daily 10y. Pre-registered; run-up slices exploratory.

## Plain answer
The cross is a risk flag, not a sell signal by itself. Exiting to cash on it loses vs holding at every horizon in this universe, because these names drift up and crosses mostly mark dips. Curvature gives lead time to the cross but exiting on curvature loses too. Ani's IREN save was real but it was the tail case, not the median.

## Cross results (forward return after signal; exit win = price fell)
- Daily D n=2530: +1.63% mean/20d (exit win 46.2%), +6.94%/60d (39.5%), +16.49%/120d (33.6%). Median max drawdown -8.45% in 60d. Exit->re-entry cycle -5.22pp mean vs hold, win 19.3%, median 30d out, whipsaw 36.1%.
- Weekly W n=466: +2.87%/20d (43.5%), +9.25%/60d (36.0%), +20.2%/120d (34.2%). Cycle -19.05pp, win 10.9%, median 88d out. Weekly cross is far too late/slow as exit+re-entry.
- BOTH (daily+weekly within 20d) n=139: +2.54%/20d (43.4%), +8.25%/60d (33.6%), cycle -8.44pp win 11.3%. Confirmation makes it worse, not better (later).
- Slope/price confirmation: no improvement (D_slope, D_price ~identical to D).

## Curvature early warning
- CURVE21 (21 slope rolls <=0 before cross) n=3488: cross within 60d 63.9%, median lead 27d. But forward +2.08%/20d, +7.11%/60d — exiting loses.
- NARROW (spread halved) n=3715: cross within 60d 77.7%, median lead 10d. Forward +1.97%/20d.
- FLAT50 n=3302: cross within 60d 77.0%, lead 11d.
- CURVE_COMBO n=1706: cross 67.6%, lead 23d, forward still positive.
- Weekly curvature: W_CURVE21 cross within 60d only 25.0% (weekly cross is slow), lead 49d; W_NARROW 73.4%, lead 15d.
Curvature predicts the cross, not the fall. Use as tighten/no-add context.

## Exploratory run-up slice (Ani's actual setup)
- D after +50% in prior 120d n=127: median max drawdown -19.41%/60d (real danger), yet forward median +14.42%/60d, exit win only 41.8%, cycle -14.1pp. Even after run-ups, median path recovers; tail is brutal.
- D after +100% n=42: exit win 50.0% at 60d, median drawdown -22.41%. Coin flip with fat left tail = trim/hedge case, not full exit.

## Cases
- IREN: daily cross 2026-10-02 at $41.76, then -42.6% in 20d — Ani's save, exactly. Weekly cross only 2026-10-23 at $24.91, three weeks late. Earlier daily cross 2025-12-05 at $44.71 was false-ish (+2.7%/20d, -10.3%/60d, +46%/120d). IREN max close $76.41 on 2025-11-05.
- CRWV: daily crosses mixed (2025-08-06 $110.24 -> -20.6%/20d good; 2025-08-15 $99.97 -> +20.5%/20d false; 2026-06-29 $95.51 -> -29.5%/20d good). No BOTH events (weekly history short).

## Verdict
Daily 21/50 cross after a big run-up = trim/convert-to-puts/tighten signal, tail protection. Not full exit, not weekly confirmation (too late), curvature = early context only. Nothing live changed.
Caveats: survivorship (current universe drifts up), overlapping episodes, close execution, no costs/tax.
