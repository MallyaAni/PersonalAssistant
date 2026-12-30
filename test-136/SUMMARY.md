# Test #136 summary — main-cell across past regimes (2026-12-19)
Registration: ../test-136-registration.md (before running).
Data: Yahoo 60m/730d 2024-01-24..2026-12-18, 721 sessions, 125/129
tickers loaded (4 HTTP422 failures, unnamed by Yahoo), daily 5y.
5m/15m/30m stop at 60d, old chunks 422; Stooq JS-walled; no
Alpaca/Tiingo keys. Hourly VWAP proxy UNDERCOUNTS vs live 1m:
last-60d hourly live n=70 vs test-135 5m live n=149; hourly rebuy
rate only 10.4% (35/337) vs 53.7% on 5m, so trim+rebuy here is
mostly trim-cash and round-trip win 100% is n=35 selected, not
comparable. Fade/close/+5 direction is the usable read.

## Plain verdict
Yes, regimes can be pulled, ~3 years hourly. The strategy is
REGIME-DEPENDENT, not uniformly successful. Recent 60d was the
best window in 3 years. Contango gate is validated strongly.
Recovery/correction = trade; bull = fade yes, +5 trim loses;
backwardation/high-VIX = do not trim; bear = unreliable tiny.

## Live cell all regimes (contango gated)
n=337 events, 152 days. Fade>=1% 64.7%, median fade -1.44%,
close trim+rebuy +0.011pp/44.8% win, +5 +0.015pp/60.8% (n316),
trim-cash +5 +0.065pp/58.5%. FP 24.0%, missed run 40.1%.
Ungated n=511: close -0.096pp/38.9%. Backwardation alone n=174:
close -0.302pp/27.6% win, FP 49.4%, missed 66.7% — gate earns it.

## Per regime (live cell; regime days in span)
- RECOVERY (44d): n31/10d fade77.3% med-1.99 close+0.089/51.6
  +5 +0.702pp/80.6% FP9.7 miss19.4 — BEST, still clustered.
- CORRECTION (53d): n66/17d fade64.2 close+0.019/43.9
  +5 +0.190/62.1 — MODERATE.
- SIDEWAYS (83d): n53/22d fade50.0 close-0.024/49.1 +5+0.396/66.0
  — MODERATE/BEST by grade rule, fade weak.
- BULL (490d): n165/98d fade72.3 med-1.67 close+0.010/43.0
  +5 -0.277pp/55.2 — WEAK: intraday fade real, holding trimmed
  sleeve 5d loses (continuation regime). Rebuy fast or don't trim
  for +5; partial only.
- BEAR (11d): n22/5d, mostly Dec 2026, +5 matured n=1 — UNRELIABLE.
- HIGHVIX_BACKWARDATION (40d): live n=0 by gate; ungated n155/15d
  close -0.345/24.5 FP54.2 — DO NOT TRADE, gate correct.

## Walk-forward / stability (fixed rule, +5 trim+rebuy)
2024 n118 -0.211pp/58.5% | 2025 n82 +0.073/63.4 | 2026 n116
+0.204/61.2. Halves sign-flip: 24H1 -0.566, 24H2 +0.132,
25H1 +0.644, 25H2 -0.311, 26H1 -0.343, 26H2 +0.810 (80% win).
Median +5 positive most halves; mean dragged by moonshot
continuations (worst IREN 2024-02-07 -12.69pp sleeve, stock ~+101%
in 5d post-trim; worst decile ~-2.3 to -2.9pp/yr). Not stable
alpha; episodic, recovery-window driven.

## Sensitivity / haircuts
Ext 2.5%: n511 fade60.7 +5 -0.033/60.8. Ext 3.0%: n337 fade64.7
+5 +0.015/60.8. Ext 3.5%: n200 fade68.7 +5 +0.163/60.6.
Higher threshold = fewer, better. 3% is not a cliff; 3.5% cleaner.
Slippage haircut +5 mean: base +0.015pp; +0.10%/leg +0.001;
+0.25%/leg -0.020; +0.50%/leg -0.054. Edge at +5 does NOT survive
realistic slippage pooled; recovery/correction cells have margin,
bull/pooled do not. Intraday fade (median -1.44%) is where margin
lives, if rebuy executes intraday (1m live, not hourly proxy).

## IREN / CRWV (hourly live)
IREN n22 fade66.7 close-0.052/27.3 +5-0.598/61.9 miss50.0.
CRWV n10 (listed 2025-03) fade44.4 close-0.112/20.0 +5+0.202/44.4
FP50 miss70. Per-name hourly unreliable; do not size up on these.

## Reliability grades + guardrails (recommendation, Ani decides)
- RECOVERY/CORRECTION contango: trade partial as live. Grade B.
- SIDEWAYS: partial, smaller. Grade B-.
- BULL: fade-only mindset, rebuy same day or skip; never hold
  trimmed sleeve expecting +5. Grade C.
- BEAR: no evidence; treat as shadow/smaller. Grade D.
- BACKWARDATION/HIGHVIX: keep gate, no trim. Grade F ungated.
- Consider ext>=3.5% for full partial, 3.0-3.5% half partial
  (sensitivity supports; needs Ani adoption, not changed here).
- Forward live log remains the deciding sample; hourly history
  cannot validate 1m rebuy execution.
Files: run.py, results.json, results-ext25/35.json, reliability.py/json.

## Clock repair rerun (2026-12-29, ZoneInfo America/New_York) — WEAKER
Fixed UTC-5 mis-timed every EDT hourly bar Mar-Nov 2024-2026.
Rerun: 126/129 loaded, 720 sessions 2024-02-01..2026-12-29.
Live cell (contango): n543/228d (was 337/152d), fade>=1% 62.6%,
median -1.35%; close trim+rebuy -0.008pp/43.5% (was +0.011/44.8%);
+5 trim+rebuy -0.159pp/52.5% (was +0.015/60.8%, n537),
trim-cash -0.142/50.8%. Pooled +5 edge is GONE/negative.
Regimes +5 trim+rebuy: RECOVERY +0.325/67.2% (n64),
CORRECTION -0.011/55.7% (n106), SIDEWAYS +0.197/55.9% (n93),
BULL -0.458/47.2% (n250), BEAR -0.374 (n24).
Backwardation ungated close -0.259/28.3% (n219): contango gate
still separates at close. Intraday fade remains; holding the
trimmed sleeve 5d pooled does not pay. Live alert NOT switched
off by this rerun — reported for Ani/lead decision.
