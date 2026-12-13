# Risk analyst — conversion-timing research addendum (2026-12-13, before Test #107)
Ani: "why did you stop? proactively work on it." #105/#106 numbers are taken
(VWAP fade / desk logger), so this is #107. Builds on test-104-research-memo.md;
this addendum is only what #104 left unresolved. No live rule changes.

## Plain-language problem
Converting shares to a sold put is buying insurance and paying with upside.
The premium is not free money: the market prices the chance price falls to
the strike. The trade only wins if (a) you sell that insurance when it is
rich (IV/skew high after a spike), (b) the cushion (distance to support +
premium) is large, and (c) you get back into shares at the right time —
assignment at support, or rebuying after expiry/profit-take. #104 tested
(a)+(b) and botched (c): it exited at 21 DTE at model prices and then sat
in cash, so "Analyst" was part conversion, part cash. Timing mastery is
mostly (c) plus knowing when NOT to convert (near support, bounce delta is
the asset; into expected upside, never cover calls).

## What #104 actually showed, restated
Conversion traded return for drawdown truncation exactly as geometry
predicts: converted subset +9.27% vs Hold +10.82% vs Cash +9.19%; overall
Analyst beat Cash (+1.96pp) and Hold on DD/Calmar, P(break-even) = Hold.
The only failed bar was a placebo that converted 60 sessions BEFORE the
strength trigger, so its 60-session window contained the run-up itself —
it was long the momentum the analyst was insuring against. That placebo
cannot distinguish "timing doesn't matter" from "placebo window was rigged
in placebo's favour." A fair placebo converts at random non-strength dates
for the same name, same gates otherwise, same horizon, many draws.

## Fixes registered in #107
1. Placebo like-for-like: 20 random dates per event, same symbol, chain
   cached, NOT a strength state (dist<10% or ret5<5%), same IV/earnings/VIX/
   liquidity gates, same exit/re-entry rules, same 60-session horizon.
   Plus a Delayed control: same event, convert 10 sessions later (tests
   whether acting at the spike beats acting after it cools).
2. Hold to expiry: no 21-DTE exit. Assignment at expiry = planned re-entry
   at support, shares held to horizon. Expiry OTM = rebuy sleeve shares at
   expiry close (delta restored, cost explicit). Profit-take only at
   ask ≤10% of premium, with immediate share rebuy. Gamma guard removed
   (it was another early-exit leak); assignment risk is the design, sized
   by the 15% sleeve.
3. Marks/fills: entry at real cached bid; terminal payoff exact intrinsic;
   profit-take only on a real cached quote ≤7d old (no BS exit fills).
   Daily DD marks still mix chain quotes and BS at entry IV — share of
   each reported; DD bar must also hold on intrinsic-only marks sensitivity.
4. Re-entry is now inside the trade, so ret60 includes the cost of getting
   delta back — the number Ani actually lives with.

## Falsification, stated before running
If Analyst ≤ matched placebo on utility, strength timing adds nothing and
the honest product is "convert when IV is rich, whenever" or nothing.
If Analyst ≤ Cash on return/utility, conversion is dominated and cash/
hold rules stand. If DD advantage vs Hold vanishes with hold-to-expiry,
#104's DD edge was an artefact of early exit. Any fail = no adoption.
