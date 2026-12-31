# Do we need a model? Plan and first results, December 30, 2026

Written by Claude as lead, for Buddy and Ani. The gate is Ani's: an unseen backtest that beats holding after costs, then her yes or no. No waiting period.

## Short answer

- **To pick stocks from prices: no.** A proper model, taught on 561,726 examples over 16 years, worked to 2020 and not since. A plain fixed rule did as well.
- **To time a purchase during the day: not settled on her own stocks.** The only minute prices I could test cover 103 days of 2016, and hold nothing to learn. The second model
  is locked and can use her names back to 2016. It needs a free data account.
- **For risk: she already has one that works** (#63). A new one adds almost nothing.
- **What is scarce is new information and independent years,** not a cleverer method or more computing power.

## What to predict, ranked

Old years only. "Order" is the correlation between forecast and outcome, always predicting ahead. 0 is a coin flip.

| Rank | What to predict | Order, small model | Order, simple yardstick | What it is worth | Decision |
|---|---|---|---|---|---|
| 1 | Which stocks do better over 20 sessions | 0.041 (t 3.0) | 0.007, twelve-month strength | 0.4 points per 20 sessions, jumpy stocks | **First model, #158. Run. Not a pass** |
| 2 | When to buy during the day | 0.010 (t 0.9) | 0.002, VWAP alone | nothing on 103 days of 2016 | **Second model, #159. Locked. Needs data** |
| 3 | Whether a rewritten filing warns of a laggard | not measured | plain word overlap | 0 to 0.3 points per 20 sessions, as a veto | **Third. Spec below** |
| 4 | Buy at the open or at the close | 0.089 (t 22) | the gap rule | 0.016% a purchase since 2010, 0.004% on board names | No model. #156 tests the fixed rule |
| 5 | How much a stock will swing | 0.760 | 0.740, its own 60-day swing | risk display | Keep the live one |
| 6 | Market up or down | not tried again | #62 | | About 200 separate 20-session windows in the old years. Too few |

**Combinations Ani asked for.** Trend, levels and regime are inputs of the first model. VWAP, volume and the parts of the grade that can be rebuilt for the old years (value and fundamentals)
were tried and added nothing: +0.48 with the grade, +0.49 without. The second model combines VWAP, EMA, trend, levels, gap, volume and regime, and reports A and A+ names beside the rest.

## The three models side by side

| | First, #158 | Second, #159 | Third, a reader |
|---|---|---|---|
| Predicts | 20-session return per unit of swing, against other stocks | the rest of today, against other stocks | nothing. It measures how much a text changed |
| Inputs | 6, daily prices and VIX | 10, five-minute bars | 3, annual reports |
| Type | 150 trees of 8 leaves | straight lines or the same trees, chosen on old years | an open embedding model as it comes |
| Learns from | 2001 to March 2017 | 2016 to 2020 | nothing |
| Unseen | April 2017 to December 2026 | 2021 to December 2026 | filings April 2017 to September 2026 |
| Retrained | each January, five-week gap | each January, answers end the same day | never |
| Dumb rivals | the group, worthless picks, a fixed rule, QQQ | buying at 09:45, ten fixed rules, fixed times, shuffled times | word overlap, length, worthless scores |
| Bar | +0.30 per 20 sessions after costs, t 2.2 | saves 0.02 of a daily range, t 2.2 | lags by 0.75 per 60 sessions, t 2.4 |
| Kill | any miss | nothing on old years, or any miss | nothing on old years, or any miss |
| Chance I gave it | 20% jumpy, 8% whole list | 5% | 10% |
| Status | **not a pass, closed** | **locked, waiting for data** | ready to register |

Full registrations: `../test-158-registration.md`, `../test-159-registration.md`.

## First model: what happened

| Unseen years, points per 20 sessions after costs | Jumpy stocks | Whole list | Needed |
|---|---|---|---|
| Whole record, 491 weekly dates | +0.26 (t 1.1) | +0.10 (t 0.4) | +0.30, t 2.2 |
| To 2020 | +0.86 (t 1.8) | +0.55 (t 1.3) | above zero |
| From 2021 | -0.12 (t -0.5) | -0.19 (t -0.7) | above zero |
| Fixed rule: strong, near its high, calm | +0.33 (t 0.9) | -0.30 (t -1.3) | model at least as good |

Earlier models that tried to pick, size or time stocks also missed (#18, #24, #42, #43, #64, #65, #69). Most learned from about 54 board names and a few years, so this was the fair try.
The models that passed describe risk (#63), setups (#59) and exits (#66). Keep those.

## Second model: what it needs

One yes from Ani. Alpaca's free plan lists stock bars back to 2016 at 200 calls a minute, and paper accounts get it by default. She opens the account, the two keys stay in her environment, and the
bars stay on her machine because the repo is public. Read the data terms before signing up. I have not confirmed them. The steps are in `../test-159-registration.md`. The same bars also give years of
history for #156 and for the live dip-buy alert.

## Third model: a reader (replaces Spec 5 of the offense plan)

- **Question:** do companies whose yearly risk section changed most in meaning lag their own kind over the next 60 sessions?
- **Why:** it is information that is not in prices. In the published study, companies that rewrote their reports lagged for months (Cohen, Malloy and Nguyen, 2020, filings of 1995 to 2014). The effect
  may have faded since it became known.
- **Inputs:** word overlap with last year's section; similarity in meaning, paragraph by paragraph; change in length. Company names, dates and numbers are masked first.
- **Score:** average rank of overlap and meaning. **Nothing is trained on returns, so there is nothing to memorise.**
- **Data:** EDGAR-CORPUS, public, annual reports 1993 to 2020 already split into sections, and its crawler for 2021 to 2026. Prices: the files of #158.
- **Old years:** filings of 2010 to 2016, on the archive with failed companies. January to March 2017 is left out, because those 60 sessions cross the split.
- **Unseen:** filings of April 2017 to September 2020, and of October 2020 to September 2026.
- **Primary number:** points per 60 sessions, the fifth that changed most against companies of the same industry and swing, from two sessions after filing.
- **Bar, on the whole unseen record:** lags by at least 0.75, t at least 2.4. Still lags in each period and without any one industry. Meaning beats plain word overlap, or the plain count is enough.
- **Kill:** t weaker than 1.0 on old years, and the unseen years stay closed. Any missed bar on the unseen years closes it.
- **How sharp it is:** luck alone moves the result by about 0.35, so only a lag of about 0.85 or more can be seen.
- **Use if it passes:** a list of names to avoid. Not a reason to buy.

## Guards for every model

1. Old years teach, unseen years test, and the unseen years are read once.
2. Retrained each January on the past only, with a gap at least as long as the forecast reaches.
3. At most 12 inputs. Settings fixed before the first fit.
4. It must beat the dumb rivals in the table above.
5. It must find nothing in random markets and nothing when the answers are shuffled. Changing later prices must change no decision.
6. Code and data are hashed before the result is read. A second program recomputes it.
7. A miss closes it. No second setting on the same years.

## Hardware

- **Not needed for the first two.** #158 trains in seconds on two processor cores, #159 in minutes. A bigger model scored no better on old years.
- **DGX Spark:** the reader. Turning the risk sections of 2009 to 2026 into numbers is the one heavy job here.
- **Also worth doing:** save raw five-minute bars every night.

## What I would not build

- A larger network on the same daily prices. The pattern stopped paying after 2020, and a bigger model was no better even while it paid.
- A model on the 34 days of live VWAP and EMA logs. That is 34 examples of a market day. They are used to check the rebuilt bars.
- A market-direction model.
