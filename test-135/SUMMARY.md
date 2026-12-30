# Test #135 summary — daily-down / intraday-up stretched trim (2026-12-19)

Registration: ../test-135-registration.md (pre-registered + fade,
regime/VIX-structure, weekly addenda before their runs).
Universe 129 tickers loaded, 0 failures, Yahoo 5m/60d + daily 1y.
Sleeve 12.5%, costs 0.05%/leg, pp vs hold-all. One regime,
date-clustered; in-sample = shadow hypothesis. No live change.

## Plain verdict
The missing cell is real and tradeable as a partial trim, mainly
raw ext>=3% (not ATR0.5, which admits low-vol names). But rebuy-on-
compression is opportunity-cost insurance, not alpha vs trim-cash at
+5: it keeps you in the name, gives back much of trim benefit if the
name keeps falling. Intraday fade is the tradeable part.

## Main cell: daily DOWN (<21EMA) + intraday up + basket up
Intraday up = price>VWAP, >open, >intraday EMA9, VWAP slope>0/30m.
- raw3 n=266: close trim-cash +0.051pp/58.3% win, trim+rebuy
  +0.061pp/65.8%; +5 trim-cash +0.785pp/76.4% (n225), trim+rebuy
  +0.218pp/79.1%. Rebuy fired 51.5%, missed-run 25.6%,
  run +1ATR in 5d 38.7%.
- rv0.5 n=921: close +0.039/+0.019pp; +5 +0.379/+0.092pp.
  Rebuy 73.2%, missed 17.5%.
- atr0.5 n=110: close ~0; +5 +0.224/+0.187pp. Weakest variant.
Controls raw3: daily UP cell +5 trim-cash +0.771pp (n40) similar;
DOWN not-intraday-up +1.117pp (n49) — intraday-up gate does NOT
separate +5 trim benefit; it separates close/rebuy behavior.
Slices raw3 main: support>=1ATR +5 trim-cash +1.006pp/81.9% (n171)
vs <1ATR +0.084pp (n54); morning<11:30 +1.029pp (n170); catalyst
proxy +1.062pp (n150) vs no-catalyst +0.230pp; builders +0.600pp
(n52), board +0.611pp (n99). Grade B n15 +1.066pp trim-cash.

## Fade distribution (Ani: ext 3.6%->0.8% tradeable)
raw3 main: median fade -2.01% from trigger intraday (p25 -3.57,
p75 -0.84), 71.2% fade >=1%, 51.2% >=2%, median 85 min to trough,
median compression rebuy 135 min, compress <=30m 10.5%, <=60m
16.5%, <=120m 24.4%, median round-trip gain 1.68% on sleeve shares.
rv0.5: median fade -1.09%, median comp 50m, <=60m 41.6%.
Morning raw3 fade median -2.42%. Fade is real; strict ext<=0.5%
rebuy is slow (median 135m raw3) — most fade happens before
compression trigger fires.

## Regime / VIX structure (prior close; spot indices, no futures curve)
Structure separates strongly at +5, weakly at close:
- RECOVERY (QQQ ret5>0 + contango VIX<VIX3M) raw3 n56: +5 trim-cash
  +1.269pp/89.8%; STILL_FALLING n210: +0.650pp/72.7%.
- Contango raw3 +1.288pp/88.8% (n143) vs backwardation -0.093pp/
  54.9% (n82). rv0.5: +0.756 vs -0.244pp. Backwardation = do not
  trim this cell / expect bounce.
- VIX ROC5 down raw3 +1.425pp/90.6% (n85) vs up +0.396pp (n140).
- Breadth 40-60% strongest (+1.637pp raw3 n38), <40% +0.608pp,
  >60% n=2. Recovery breadth, not washed-out, not euphoric.
Caveat: regime dates cluster (few distinct weeks); n overstates.

## Weekly candle
- Double-bottom proxy raw3 n13: +5 trim-cash +1.982pp/100% (n9),
  tiny. Hammer n34: +0.929pp (n25). Friday-reversal raw3 n4, no +5
  yet; rv0.5 n20 close trim+rebuy -0.011pp, fade median only
  -0.29% — Friday reversal names do NOT fade much intraday; trimming
  them same-day is wrong, hold/rebuy fast.
- Dist from weekly low >=2% raw3 +0.893pp vs <2% +0.311pp.

## IREN / CRWV
IREN main raw3 events n=11 (Nov 3,6,9,10,25,30, Dec 1,2,3,9,18);
CRWV n=9 (Nov 9,10,11,25,30, Dec 1,14,15,16). Full list in
results.json. Typical IREN fade -3 to -11% intraday, rebuy gains
+1.6 to +2.8%; exception Nov 25 (no rebuy, +25% in 5d, missed run).
CRWV similar, exception Nov 25 +31% 5d no rebuy, Nov 9 rebuy
-2.27% (rebought higher).
Dec 18 IREN: 5m-close trigger does NOT catch 09:48 (5m ext max
2.35% morning; 1m ext hit 3.06% at 09:48 $13.66, faded to ext
0.59% by 09:55, price $13.38). First 5m raw3 trigger 15:50 $14.06.
Live alert needs 1m granularity. Regime prior close Dec 17:
RECOVERY, QQQ +2.31% vs 21EMA, -0.66% vs 50EMA, +9.69% from 60d
low 27 days ago, ret5 +5.5%; VIX 20.38, VIX9D 19.48, VIX3M 22.01,
VIX/VIX3M 0.926 contango, VIX -11.4% vs EMA9, ROC5 -22.3%,
breadth 59.7%. Weekly proxy: week low Mon Dec 14 $11.07 (not
Wed/Thu double bottom by daily lows), dist +27% at trigger,
prior week -13.87%. CRWV Dec 18: daily UP (not main cell), rv0.5
trigger 15:25 $55.57, same regime, week low $39.52 Mon.

## Live candidate (Ani adopts or not)
Partial trim 12.5-15% when: daily down or up, intraday up, basket
up, 1m ext>=3% (or rv>=0.5 with raw>=2%), support>=1ATR away,
contango + VIX ROC5 down preferred, NOT backwardation, NOT Friday
weekly-reversal. Rebuy strict compression ext<=0.5% holding, else
stay trimmed. Shadow first per #131 bars.

## Clock repair rerun (2026-12-29, ZoneInfo America/New_York)
Fixed UTC-5 dropped/mis-timed EDT sessions. Rerun window also shifted
(Yahoo 60d to Dec 29 vs Dec 18), so not a pure clock diff.
Main cell raw3: n382 (was 266), close trim-cash +0.034pp/56.5%,
trim+rebuy +0.037/62.6%; +5 trim-cash +0.710/72.9% (n373),
trim+rebuy +0.348/77.5%. Contango +5 tc +0.936/78.0% (n291);
backwardation -0.093/54.9% (n82) — gate still separates.
Live-rule exact: n184 (was 149), fade>=1% 69.7%, median -1.73%;
close trim+rebuy +0.047pp/61.4%; +5 trim+rebuy +0.487/82.6%
(n178), trim-cash +1.115/81.5%. Evidence direction unchanged.
