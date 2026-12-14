# Test #124 — Downside VWAP stretch + reclaim alert
# (registered 2026-12-14, before results; Ani asked same day)
Live alert added Dec 14: IREN <=-4% below regular-session
VWAP fires stretch alert; cross back above VWAP fires
reclaim alert. Question: is that the right thing, for
IREN and other tickers?

Universe (builders/chips/memory + holdings + QQQ):
IREN CRWV NBIS APLD CIFR WULF CORZ HUT NVDA AMD AVGO
MRVL MU SNDK CLS SMCI ALAB CRDO ANET VRT ASTS AVAV QQQ.
Data: Yahoo 5m bars, max range available (60d cap
checked Dec 14; 1y rejected), regular session only.
VWAP point-in-time: hlc3 cumulative from 09:30 ET,
same house method as live hook. Daily bars for +1/+5
session horizons and prior-day 9EMA regime.

Episode: first 5m bar close <= threshold below VWAP,
one per ticker-day per threshold. Thresholds -3/-4/-5%.
Primary = -4% (live). Entries: (a) stretch bar close,
(b) reclaim = first later same-day bar close > VWAP,
entry at that bar close (conservative vs live 1m).
No reclaim same day = censored, counted, not entered.
Horizons: same-day close, next session close, +5
session close. Drawdown: min low entry->horizon.
Baselines: (1) dumb matched: every ticker-day entered
at same clock time as each reclaim event, same horizon;
(2) stretch entry; (3) no action = 0.
Regime split: prior close above/below daily 9EMA.
Costs: 0/5/10/20bp round-trip sensitivity.
Report pooled + per-ticker, n everywhere, mean/median/
hit rate. Small-n tickers flagged, not over-read.

Bars (primary -4% reclaim, pooled):
1. Mean AND median excess vs matched baseline to next
   close > 0.
2. Mean drawdown to same-day close >=0.5pp shallower
   than stretch entry.
3. Hit rate to same-day close > 55%, pooled n >= 30.
4. IREN mean excess to next close >= -0.5pp (not
   opposite); else restrict tickers.
5. Bar 1 survives 10bp cost.
Pass all -> keep alert, consider extending tickers
that individually pass n>=5 with positive excess.
Fail -> change threshold / restrict regime / drop,
per evidence. No bar moving after results.

## Outcome (2026-12-14)
FAIL all bars. Window Nov 2-Dec 11 2026, 28 sessions
(Yahoo 5m cap), 23 tickers, mostly downtrend regime.
-4%: 159 stretch days, 74 reclaimed same day, 85 not.
Reclaim entry: to close mean -1.16%, median -1.01%,
hit 35% (n=74); next close -1.14% vs matched baseline
-0.83% (excess -0.31pp); drawdown to close -3.18%
vs stretch entry -2.89% (deeper, bar2 fail). IREN
n=6: reclaim to close -1.26%, next -3.03%, hit 33%.
-3% and -5% same pattern, worse at -5% to close
(-1.79%, hit 23%). Regime: down-9EMA n=64 reclaim
close -1.18%; up n=10 -1.09%, next -4.36%. No regime
saves it. Costs only worsen.
Mechanism: reclaim fires after the bounce already
happened; price above VWAP late in a down day fades
into close. Buying the stretch unconditional also
loses to close (-0.42%, n=159) and next (-0.31%);
only +5 sessions positive (+3.55%) with -15.3% mean
drawdown. Conditional-on-reclaim stretch numbers
(+1.63% to close) are selection bias, not tradable.
Verdict: reclaim is NOT a buy/hold signal. Keep
stretch alert as information/warning only; relabel
reclaim lean to fade/trim-into-strength, do not
extend as buy alert to other tickers. Live alert
change is Ani's call. Full numbers test-124/summary.json.
