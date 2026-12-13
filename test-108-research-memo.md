# Test #108 research memo — delta optimization (2026-12-13, before registration/run)
Ani: research options properly before calling anything a failure. A failed
test = this formulation failed, not the idea.

## 1. Delta selection for cash-secured put share replacement
- Practitioner bands: 16-delta = one standard deviation, tastytrade default
  for premium selling; 16-30 delta is the standard OTM premium-selling zone;
  cash-secured puts for income 30-45 delta; conservative CSP 10-20 delta
  (traderc.com strike framework).
- Tastytrade SPY studies: 30-delta puts expired OTM ~70% theoretical, but
  actual ITM rate ~11% (volatility risk premium: delta overstates downside
  probability); 16-delta actual ITM ~5% vs 16% implied (thetaloop.app
  delta guide, citing Tastytrade/Spintwig/ProjectFinance backtests).
- 30-50 delta zone: premium rich but capture rate falls; math works mainly
  if assignment is acceptable/desired, i.e. you want the shares at strike
  minus premium (thetaloop). That is exactly Ani's conversion: assignment
  at/near support is the intended re-entry, not a failure.
- Academic benchmark: Cboe PutWrite Index sells monthly ATM (~50-delta)
  cash-secured puts; 1986-2018 +9.54%/yr vs S&P +9.80%, vol 9.95% vs
  14.93%, maxDD -32.7% vs -50.9% (Bondarenko 2019, Cboe). ATM put-writing
  captured ~63% of up moves, ~40% of down moves. So the highest-delta
  formulation is the one with the strongest long-run evidence for
  drawdown cushioning, at the cost of capped upside.
- Implication: #107's support strike (>=10% OTM at strength trigger) was
  likely well below the 16-delta band on many names, i.e. outside every
  practitioner band. Grid must span 16 / 30 / 40 / 50 delta.

## 2. Theta curve and DTE
- Theta decay accelerates into expiry: roughly 50% of extrinsic value
  erodes in final 30 days; 60-30 DTE moderate, 90-60 slow (thetascanner).
- Consensus entry: 30-45 DTE, specifically enter ~45 DTE (theta slope
  steepens, gamma still manageable, vega meaningful for IV mean reversion),
  manage at 21 DTE or 50% of max profit (tastylive studies; strykedesk;
  wheelstrategyguide 30-45 DTE cycle, close 50% or roll before 21 DTE).
- Gamma explodes inside ~21 DTE, worst ATM in final week: delta changes
  fastest exactly where cushion decisions matter.
- 60 DTE: more premium (ATM premium ~ sqrt(T), Bondarenko), slower daily
  theta, more vega exposure, longer assignment window. For a cushion
  objective (not income recycling), longer tenor covers more of the
  post-spike fall window; that is Ani's expiry hypothesis, worth one arm.
- Implication: expiry arms 45 DTE (literature optimum) vs 60 DTE (longer
  cushion window). 30 DTE is inside #107's 21-45 band already.

## 3. IV rank / skew timing
- IV percentile 50-80 is the practitioner sweet spot; >80 premium rich but
  assignment/gap risk doubles (werich.net backtest summary).
- Honest counter-evidence: 20-year SPY test, selling only at high IV rank
  made each trade richer and drawdown shallower (-20.6% vs -28.7%) but
  traded rarely (14% of months) so total return fell: IV rank is a risk
  dial, not a return booster (theoptionsbench). Another dataset found
  richest-IV trades had lowest win rate.
- #107 gate (IVpct>=50 or skew>=+3, VIX calm) already sits in the sweet
  spot; keep it fixed to isolate delta. Skew: OTM puts carry the richest
  VRP (downside insurance overpriced), which favors lower-delta strikes on
  a per-unit-risk basis, partly offsetting thinner premium.

## 4. Assignment management
- Standard: close at 50% max profit, or close/roll at 21 DTE; roll
  down-and-out for credit while still OTM; once 2-4% ITM net-credit rolls
  get hard; >5% ITM traps capital (thetaloop rolling guide).
- Assignment is not failure when strike was chosen as a buy price; wheel
  treats it as transition. For Ani's conversion, assignment = re-entry at
  support, the designed outcome.
- Counter-evidence: managed exits (50%/21DTE) did not beat hold-to-expiry
  by a statistically distinguishable margin in one real-chain SPY test,
  except tail-capping for undefined-risk trades (theoptionsbench).
- Implication: management is a real formulation dimension, but changing it
  now would confound the delta question. Hold #107 mechanics fixed;
  if grid fails, management (50%/21DTE roll) is the next formulation axis,
  not proof the idea fails.

## 5. Dynamic delta: when the cushion actually kicks in
- Short put position delta starts at +|delta| per share (0.16 = behaves
  like 16 shares per 100). As price falls toward strike, gamma pushes
  delta toward +1.0: the position becomes share-like exactly in the fall.
  Cushion vs holding shares = (spot - strike) distance avoided + premium,
  minus upside given up above spot. It is NOT downside insurance below
  strike: below strike you lose dollar-for-dollar like shares, offset
  only by premium + entry distance.
- Therefore DD improvement is mechanically bounded by sleeve size (15%)
  x (distance + premium). Low delta: large distance, thin premium,
  cushion mostly from not owning during first leg down, but rebuy at
  expiry can hand it back if price recovered (re-entry cost, #107).
  High delta/ATM: small distance, fat premium, cushion = premium, and
  assignment/rebuy friction smaller because strike near spot.
- Gamma peaks ATM and near expiry: high-delta + short-DTE cells will show
  the fastest delta ramp and worst mark-to-market DD path even if terminal
  payoff is fine. Judge cells on terminal + DD together.

## Grid justified from literature
Delta targets {0.16, 0.30, 0.40, 0.50}: 1SD standard / CSP standard /
want-shares band / ATM PutWrite benchmark.
Expiry targets {45, 60} DTE: literature optimum / longer cushion window.
8 cells, all reported, neighbor-consistency required for adoption.

Sources: traderc.com/how-to-choose-options-strike-price;
thetaloop.app/learn/delta-guide; thetaloop.app/learn/rolling;
thetascanner.com/blog/best-dte-options-selling;
strykedesk.com/learn/expiration-timing/45-dte-strategy;
wheelstrategyguide.com/guides/cash-secured-puts;
theoptionsbench.com/selling-options-when-iv-is-high;
theoptionsbench.com/managing-options-trades-backtest;
cboe.com Bondarenko PutWrite white paper summary (2019).
