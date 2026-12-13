# Test #109 research memo — long-dated (LEAPS) put conversion
2026-12-13. Ani's correction: option chains go out 3+ years; the analyst kept
stopping at short expiries. His own book holds Jan-2029 sold puts, so
long-dated is his native horizon. Research first, grid from literature.

## What changes when expiry stretches from 45 days to 1-3 years
- Greeks reweight: theta tiny early (decay is not the engine), vega large
  (a LEAPS is primarily a volatility instrument), gamma small, rho finally
  matters (1pt rate move = dollars on a 2yr contract, cents on a monthly),
  delta smooth and stock-like rather than step-like.
  https://premiumtracker.com/university/leaps-for-premium-sellers
- Premium is several times a monthly's in dollars, but annualized it is
  much less per unit time and collateral is locked for the whole life.
  Selling LEAPS purely for income is poor capital efficiency; the case
  here is different: conversion wants distance + cushion, not income rate.
  Same source; also https://optionstradingiq.com/selling-long-term-puts-for-income/
  (NVDA example: Dec-2026 $145 put sold $7.70, ~249 DTE, breakeven 5.3%
  below strike, cash reserved = full strike; wider spreads on LEAPS,
  limit orders; long-dated IV often carries a premium over realized vol;
  interest on reserved cash is a real offset, ~4.5% in that example).
- At fixed delta, strike distance grows ~sqrt(T): a 16-delta put 45 DTE
  sat 18.6% below spot in #108; the same 16-delta at 2 years on a 60%-IV
  name sits roughly 40-50% below spot. #108's mechanism finding was that
  cushion = distance avoided, not premium. Long-dated is therefore the
  direct test of that mechanism: much more distance at the same delta,
  plus premium several times larger in dollars.
- Vega: short long-dated put = short vega. IV spike hurts marks even if
  price holds; but long-dated IV spikes less than front-month in a vol
  event (term structure inverts; front jumps, back moves muted).
  https://optionstradingiq.com/selling-long-term-puts-for-income/
  https://www.gammawins.com/blog/are-options-profit-calculators-accurate
- IV term structure/skew: in calm markets ATM IV usually rises with
  maturity (contango); in stress front IV exceeds back. Skew is steep
  short-dated and flattens with maturity (~1/sqrt(T) kurtosis decay), so
  the OTM-put IV premium harvested at 45 DTE is partly gone at 2 years.
  https://interactiveprimer.com/concepts/applied-mathematics/options-futures-risk/volatility-smile/the-volatility-surface-and-term-structure
  https://crossvol.com/en/blog/volatility-surface-reading/
  https://wiki.fcontext.com/options/volatility-surface/
- Early assignment (American puts): rational only when extrinsic value
  left < interest earnable on the strike cash over remaining life.
  Deep ITM + low IV + high rates is the combination; dividends delay put
  exercise (they drive call exercise, opposite sign). With years left,
  extrinsic is usually large, so early assignment is rarer than short-
  dated until the put goes deep ITM and extrinsic collapses.
  https://stratosiq.trade/learn/early-assignment-short-put/
  https://options.wiki/mechanics/
  https://www.dombey.capital/blog/early-exercise-of-options
- Delta bands practitioners use: cash-secured puts 20-30 delta; 30 is the
  CSP standard, 30-45 "want the shares", 50/ATM is the Cboe PutWrite
  benchmark (monthly ATM put + T-bills: 1986-2018 ~9.5%/yr vs S&P 9.8%
  at ~2/3 the vol, maxDD -32.7% vs -50.9%; 2007-2026 lagged badly in the
  bull, 7.1% vs 11.0%, DD still much shallower). Put-selling trades
  return for shallower drawdown; it does not beat hold in rallies.
  https://cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_PUT-Index.pdf
  https://lastvesper.com/guides/cash-secured-put-backtest
  https://theoptionsbench.com/cash-secured-puts-vs-buy-and-hold/
- Tax: LEAPS held >1yr can reach long-term treatment on the option leg
  (premiumtracker above); short-put premium is short-term when closed/
  expired regardless in most cases, assignment folds premium into basis.
  Not modeled; noted as a real-world plus for 1yr+ horizons, not a bar.
- Capital lockup: cash-secured = strike x 100 per contract reserved for
  years. In conversion the sleeve sale proceeds are that cash, so lockup
  = cannot redeploy sleeve into a rotation destination meanwhile. That
  opportunity cost is exactly the Cash-arm comparison.

## Data reality (checked 2026-12-13, before registration)
- Cached chains (test-102/cache, 9,422 files) were fetched with
  max_dte=65: at the 59 #107 event dates max expiry in cache is 35-65 DTE.
  Zero LEAPS quotes in cache. That fetch parameter, not the market, is
  why #108 stopped at 60 DTE.
- ThetaData free EOD could in principle pull full chains incl. LEAPS
  (option_history_eod, expiration="*", no max_dte cap), but auth returns
  HTTP 401 today (vault key unusable, per standing record). No key will
  be requested from Ani in this run; stated as the data that would settle
  it with real fills.
- Therefore #109 is MODELED: Black-Scholes entry/marks with IV anchored
  to the real cached short-dated chain at each event (ATM IV + measured
  25-delta skew, skew scaled down ~sqrt(45/T_days) for maturity
  flattening), term factor and spread haircut sensitivities. Terminal
  payoff at expiry is exact given strike; entry premium and interim
  marks are model estimates, labeled as such. No fake precision: bars
  must hold across sensitivity settings to count.

## Grid justified by the above
Expiry {180d, 365d, 730d} (6mo bridge / 1yr LEAPS / 2yr, Ani's horizon
class; 3yr exceeds price history for terminal checks on most events).
Delta {16, 30} (1SD standard / CSP standard; 40-50 at long expiry puts
strike near spot and forfeits the distance mechanism #108 identified).
Sleeve {15%, 30%, 50%} (15% DD bound is arithmetic; conversion at
strength is a bigger decision than a 15% trim step).
Management variant: 50% profit-take buyback + rebuy shares (literature
standard), on the 365d cells. Roll variant not modeled (needs real
chain to price the new leg honestly).
Horizon: primary 60 sessions (comparable to #107/#108, put still alive,
marked to model); secondary 252 sessions on events with data, and
expiry-terminal payoff subset where expiry falls inside price history.
