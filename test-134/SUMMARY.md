# Test #134 summary — ATR/sigma/beta VWAP + continuation + trim-rebuy (2026-12-19)

Registration: ../test-134-registration.md (pre-registered, two addenda
before their runs). Pooled expanded universe 129 tickers loaded, 0
failures (65 board + earnings-log union + QQQ), Yahoo 5m/60d + daily 1y.
Trim benefit on 12.5% sleeve, buys net 0.10%. One regime, date-clustered.

## Plain verdict
Ani right: raw % is not comparable. But daily ATR is huge in this
universe (mean ATR14% 4-8% on trigger days), so intraday VWAP extension
is a FRACTION of daily ATR: +3% extension = only ~0.47 ATR. Thresholds
1.5/2 ATR never fired; 1 ATR fired n=5. Usable normalized trigger is
~0.5 ATR. Sigma/RV bins tell same story (most events <0.5 sigma).
Beta-adjusting outcomes shrinks trim benefit toward zero at +5
(A_raw3 beta-adj -0.01 vs raw +0.80): much of trim benefit was market/
beta fall after trigger, not stock-specific. Honest downgrade.

## Raw vs ATR (pooled, mean%/win%/n +1, +5)
- A_raw3 (>=3%): +0.06/63.6/n55, +0.80/74.5/n47. Board n16.
- A_atr0.5: +0.09/63.8/n94, +0.26/58.8/n85. More events, weaker +5.
  Raw>=3% subset inside it strongest (+0.78 +5). ATR trigger alone
  admits low-vol names where 0.5 ATR is small raw move, less revert.
- A_atr1.0: n5 only. A_atr1.5/2.0: zero events. Dead thresholds intraday.
- G bull trap pooled: +0.10/61.1/n301, +0.28/68.9/n267; beta-adj +5
  +0.05/60.7. Ext_atr mostly <0.5 (trap already back near VWAP).
- H ceiling rejection: +0.15/65.2/n46, +0.48/70.0/n40; beta-adj +0.30.
  Strongest normalized trim cell.
- O not-reclaimed: pooled -0.01/n1431, -0.28/n1285 (washout dominates);
  UP trend +0.11/64.2/n313, DOWN -0.06/48.2/n1046, -0.42 +5.
  Ext_atr -0.5..-1 bucket worst (-0.20/-0.76): flushed far below VWAP
  = bounce zone, do not trim.
- B flush+reclaim: raw2 pooled-all -1.82/n189, -4.61/n157; atr0.5
  flush -2.05/n39, -1.42/n37. Normalizing does NOT save B. Board gated
  n2. Beta-adj +5 near 0/+0.85 mean but median negative, win <50.
- C catch-up: board -2.46/n24, -7.49/n20; pooled lagger-vs-QQQ
  -1.60/n632, -3.92/n509, beta-adj -0.32. Ext_atr 0.5-1 worse (-6.96 +1).
  Do not trade, any normalization.
- F gap reclaim: raw1 -0.58/n925, +0.13/n884 (beta-adj +1.04/55.5 +5);
  gap_atr0.5 -0.56/n365, +1.11/n352 (beta-adj +1.76/58.8);
  gap_atr1.0 -1.86/n55, -0.48/n54. F* near-low raw1 +4.48/63.5/n181 +5,
  F* atr0.5 +4.68/56.8/n81. Gap in ATR units helps F vs raw; huge gaps
  (>=1 ATR) do not. Shadow F* only.

## Why downtrend trim fails (mechanism, O scenario = cleanest)
UP: prior ret20 +7.8%, price 13.6% / 2.93 ATR above 20d-low support,
hold +5 mean -0.63%, bounce rate 43.3%. Trimming strength that then
rolls over.
DOWN: prior ret20 -14.6%, ret5 -4.8%, price only 0.39% / 0.01 ATR above
support (sitting ON support), ATR% 7.0 vs 4.6, beta 1.52 vs 0.83,
hold +5 mean +3.37%, bounce rate 57.1%, max bounce +9.64% vs +4.67%.
Selling there = selling washout into support/bounce zone with high
beta; mean reversion + beta snapback overwhelm continuation. Same
pattern A/G: downtrend triggers had bigger gap_atr (chasing gap),
closer support, higher bounce5. Rule: trim only far-from-support
uptrend; never trim at support in downtrend.

## Continuation risk (what if it runs more, like IREN Dec 18)
A_raw3 n47: run +1 ATR intraday 4.3%, +2 ATR 2.1%; within 5d before
reverting to VWAP level 29.8% / 25.5%. MAE intraday mean +2.56%
(p90 +5.67), MAE 5d mean +7.72 median +3.76 p90 +19.6. Bucket 0.5-1
ATR worse: run1 45%, MAE5 +9.11. Bucket <0.5: run1 18.5%, benefit
higher. G: run1 5d 8.6%, MAE5 +4.14. H: run1 5.0%, MAE5 +4.72.
Staged trim (half now, half +0.5ATR/next close) UNDERperformed
all-at-once at +5 in every scenario (A_raw3 +0.72 vs +0.79; G +0.20
vs +0.27; H +0.37 vs +0.48) because most triggers revert; staging
only helps in downtrend A (small n). Re-entry on VWAP/pullback after
trim lost vs staying cash (A_raw3 -0.34/-0.55 sleeve pp): rebuying
reclaim re-enters falling names. Partial trim size is the protection,
not staging/re-entry. IREN Dec 18 was the ~30% continuation case:
trigger 13.66, close 14.18 (+3.8% vs trigger).

## Trim + rebuy-on-compression sequence (Dec 18 pattern)
Sleeve pp vs policies, +5: A_atr0.5 trim-cash beats hold-all +0.25;
rebuy at ext<=0.5% while holding: rebuy rate 50.6%, missed-run 25.9%,
rebuy beats hold-all +0.256, vs trim-cash +0.006 (keeps trim benefit,
restores position). Looser compression (half ext / ext_atr<=0.25)
rebuys 76-81%, gives back benefit vs cash (-0.13/-0.16), still beats
hold (+0.09/+0.12). A_raw3 strict ext<=0.5%: rebuy 29.8%, missed run
42.6%, rebuy vs hold +0.518, vs cash -0.274. UP trend best; basket
split small. Close-fallback rebuy (no compression) ~0 vs hold: chasing
close gives back everything. Verdict: strict compression rebuy is
opportunity-cost insurance, not alpha vs cash; shadow candidate:
trim 0.5ATR/raw3 uptrend, rebuy only ext<=+0.5% with price holding
>=-0.25ATR from trigger, else stay trimmed. No live change.

Files: run.py/results.json, run_continuation.py/continuation-results.json,
run_sequence.py/sequence-results.json. Adoption is Ani's.
