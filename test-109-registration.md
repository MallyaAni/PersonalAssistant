# Test #109 — pre-registration FROZEN 2026-12-13, before results
Long-dated (LEAPS) strength-conversion risk analyst. Ani: chains go 3+
years, stop stopping at short expiries; research first
(files/test-109-research-memo.md). No live adoption without Ani.
Formulation failure != idea failure.

## One question
On the exact #107 strength events, does converting a sleeve (15/30/50%)
to a sold long-dated put (180/365/730d, 16 or 30 delta) improve drawdown
vs Hold by >=1pp over 60 sessions while beating the same-sleeve Cash arm,
neighbor-consistently and robustly to IV/spread modeling assumptions?

## Events / gates (identical to #107/#108 where applicable)
Same 59 events / 22 names, 1,000-share norm. Gates: VIX<30 not spiking
>=20%/5s, IVpct>=50 or skew>=+3 (from real cached chain). Earnings gate
dropped: at 6mo-2yr expiry earnings are always in life; keeping it would
block every conversion by construction. Gate fail = hold sleeve.

## Pricing model (MODELED, labeled; no LEAPS quotes exist in cache,
ThetaData auth 401 on 2026-12-13)
- Entry IV = ATM IV from real cached chain x term_factor (base 1.00;
  sensitivity 0.85 / 1.15) + skew_pts/100 x sqrt(45/T_days) x
  (delta/0.25) maturity-flattened skew add.
- Strike solved for target |delta| under entry IV (BS, r=4%, q=0).
- Entry fill = BS mid x (1 - haircut), haircut base 7% (LEAPS spreads
  wide), sensitivity 0% / 14%. $0.65/contract, stock 7.5bps as #107.
- Daily marks: BS at remaining T, IV_t = entry IV x (VIX_t/VIX_0)^0.25
  (long-dated IV moves muted vs front; exponent sensitivity 0 / 0.5).
  Mark = mid (no haircut on marks; conservative direction stated).
- Early assignment: if spot < strike and extrinsic (BS - intrinsic) <
  strike x (1 - exp(-r x tau)) -> assigned that day at strike.
- Expiry inside horizon: ITM assignment, OTM rebuy sleeve at expiry
  close (as #107). Put alive at horizon: marked, no forced rebuy.
- Cash arm: same sleeve sold to cash at entry, held (no interest;
  interest would help Cash and conversion equally on reserved cash,
  noted). Hold arm: all shares.
- Management variant (365d cells only): buy back at modeled ask
  (BS x 1.07) when ask <= 50% of entry premium, rebuy sleeve shares.

## Grid
Expiry {180,365,730} x delta {16,30} x sleeve {15,30,50} = 18 cells,
+ 6 management cells (365d), + Hold, + Cash15/30/50.
Primary horizon 60 sessions all 59 events. Secondary: 252 sessions on
events with forward data (subset size reported); expiry-terminal subset
for 180/365d where expiry <= last price date.

## Metrics per cell
Mean ret60, mean maxDD, Calmar, P(break-even) (R as #107), utility,
convert count, premium % of sleeve, mean strike distance, early-assigned
count, paired vs same-sleeve Cash (return, bootstrap CI), DD improvement
vs Hold (pp). Sensitivity table for term_factor/haircut/VIX-exponent on
every cell's DD improvement + vs-Cash sign.

## Adoption bars (all must hold for a cell; else FAIL, no live change)
1. Mean ret60 > same-sleeve Cash, paired bootstrap 95% CI excludes 0.
2. Mean maxDD >=1.0pp shallower than Hold.
3. Neighbor consistency: >=half of neighbors (adjacent expiry, adjacent
   delta, adjacent sleeve) beat Cash on mean return AND improve DD >0.
4. Robustness: bars 1-2 signs hold under term_factor 0.85 and 1.15,
   haircut 14%, VIX exponent 0 and 0.5 (each one-at-a-time).
5. Convert rate >=40% of gated events.
Placebo-excess (conversion excess over Hold, strength vs 5 random
non-strength dates/event, modeled identically) reported for all cells;
timing claim requires strength excess > placebo excess, reported not
barred (modeled placebo inherits model assumptions).
All cells reported regardless. No post-hoc grid changes.

## Known limits stated in advance
Modeled entry/marks (IV anchored to real short-dated chain); 59 events
bull-heavy; q=0 (dividends ignored, hurts put seller marks slightly);
American premium ignored except early-assignment rule; 60s horizon marks
a live LEAPS, so DD includes vega marks a holder-to-expiry would not
realize. Real LEAPS chain history (ThetaData with working key, full
expiry pull) is the data that would settle fills/spreads.

## Outcome (2026-12-13, modeled pricing, cache-anchored IV)
VERDICT: PASS all 18 cells on frozen bars (60-session horizon).
59 events/22 names, gated 38/59 convert. Hold +18.12% DD -21.91%;
Cash15 +15.39%/-19.14%, Cash30 +12.66%/-16.24%, Cash50 +9.02%/-12.14%.
DD improvement vs Hold scales with sleeve: 15% cells +1.29..+1.69pp,
30% +2.65..+3.45pp, 50% +4.56..+5.96pp. Best DD: 180d/16d/s50
+5.96pp, ret +13.82%, vs Cash50 +4.80pp CI[+1.91,+7.98], premium
4.5% of sleeve, strike -26.6%. 365d/16d/s30: ret +15.47%, DDimp
+3.36pp, vsCash +2.81pp, premium 7.3%, strike -30.4%. 730d/30d cells
strike averaged +7.2% ITM at these IVs (premium 32.2% of sleeve) —
delta-targeting at 2yr on 60-100% IV names is not OTM income, it is
near-stock replacement. Early assignment rare (0-3 events/cell).
50% profit-take mgmt raised 60s return (+0.8..+1.8pp) but cut DD
improvement. Placebo excess more negative than strength excess in
every cell (timing direction favorable). 252s subset n=33 (bull):
DDimp +0.4..+5.2pp, all beat Cash hugely, all trail Hold return.
CAVEAT: entry/marks modeled, put alive at 60s horizon; DD edge is
mostly sleeve-in-cash + distance, premium secondary. MC addendum
(test-109-mc-registration.md) is the terminal-horizon check.
No live adoption without Ani.
