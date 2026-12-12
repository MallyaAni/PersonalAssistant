# NN Approach Evaluation — One vs Multiple Models, Pre-Trained Survey, Features

**Date:** 2026-11-08 · **Research only. No model was trained, built, or implemented.**
Scope: Ani directed this evaluation before any neural network is built from scratch —
and reordered it: the FIRST step is the pre-trained model survey (§1) — check whether
pre-trained models already available can achieve the goals before anything else. Only
after that survey do §2 (one model vs multiple) and §3 (features) follow, and the
go/no-go for building from scratch (§4) depends on the survey's answer. The survey is
deliberately wide: it includes off-the-shelf models NOT built for stocks (general
time-series foundation models), assesses transfer from the tasks they were actually
used for, and states the evidence bar a transfer claim would have to clear.

## 0. The system this is about, and what already failed

- **H3 grade system (paper-trading from Nov 9, 2026, evaluated May 2027):** 80% SPY /
  20% sleeve, single top-conviction A name, resets every 20 sessions, entry only at
  A/A+, exit anything below A, park SPY when flat. 56-name universe (54 tradeable),
  window 2022-10-03–2026-11-06, $10k, 7.5 bps/side. Gate: beat SPY and QQQ total
  return overall and in ≥2 of 3 sub-periods, maxDD no worse than SPY by >5pp,
  Sharpe ≥ SPY. H3 passes (+185.9%, Sharpe 1.57, maxDD −21.1%) but is single-trade
  dependent (MU +269.3% open; without it H3 falls to +114.6% and fails).
- **What the grades do:** A names earn +3.60% mean 20-session excess vs SPY
  (H2), vs B +1.23% and C +2.79%; A wins 58% of resets; on the test period alone
  A +6.75% vs B +2.28%, C +2.83%. Grades rank returns across grades — that is
  validated, on our universe, by our own tests.
- **What already failed (all our own tests, same gate):**
  - Sizing rules (vol-scaled +100.7%, ATR +148.2%, conviction-scaled +183.3% but
    fails single-trade sensitivity, half-Kelly +131.7%) — none beats flat H3.
  - ML sizing (logistic regression, 9 PIT features): **AUC 0.63 in-sample, 0.37
    out-of-sample** — worse than chance; sized MU at the 0.25 floor (p=0.456);
    +114.1% vs flat +185.9%. Conviction coefficient ≈ 0.
  - Multi-name sleeves (3/5 names equal or conviction-weighted): +122.7% to
    +142.4% — all fail total return vs QQQ +145.6%.
  - Conviction-within-A diagnostic: rank 2 beats rank 1 on mean/median/win in
    both windows (overall +5.93% vs +5.50%; test +12.72% vs +9.24%). No reliable
    within-A ranking. The top pick is not demonstrably better than the second A name.
  - Guard-augmented H3: passes the gate (+161.5%) but is NOT an improvement over
    flat H3 (+185.9%), same maxDD −21.1%.
  - 9/21 reclaim family: every variant failed; the sweep verdict was to stop
    tweaking it.
- **Sample sizes that constrain everything below:** ~51 resets; 2,637 total
  name-sessions (A 247, B 638, C 1,752); tune A n=145, test A n=98; **sleeve
  entries: 7 total (6 closed + 1 open)**. Any model whose training set is the
  sleeve entries has n=7. Any model trained on all name-sessions at resets has
  n≈2,637 (correlated within resets — effective n smaller).

---

## 1. Pre-trained model survey — FIRST, before anything else (per Ani's reorder)

### 1.1 What "pre-trained" can and cannot mean here

A pre-trained model is only useful if (i) its pretraining data covers our domain,
(ii) its output matches our decision (a cross-sectional rank at a 20-session
reset, not a univariate price path), and (iii) its evidence is walk-forward with
costs, not in-sample or synthetic. Most candidates fail at least one of these.
The single most important distinction in this section: **a model that forecasts
one series well is not a model that ranks stocks.** Every general time-series
foundation model below is a univariate forecaster; using one for our task means
forecasting each of the 56 names separately and then ranking the forecasts —
which discards all cross-sectional information (fundamentals, grades, relative
value) and all of the grade system's validated signal.

**Transfer framework — what "off-the-shelf, not built for stocks" actually means.**
Ani widened the survey: a model does not need to be a stock model to be a
candidate — but the evidence bar for transfer is higher. This framework is
applied to every transfer claim in §1, so each is judged the same way.

**What these models were actually used for.** The generic TSFMs were built and
benchmarked on a small set of canonical tasks, and their pretraining corpora
are dominated by those same domains: **energy** (electricity load, ETT, ERCOT,
solar, Turkey power), **transport/traffic** (highway flows, Istanbul traffic,
Mexico City bikes), **retail demand** (M5 Walmart — 42,840 product-store-day
series, Corporación Favorita, car parts, Dominick's), **weather/climate**,
**web and cloud operations** (Wikipedia pageviews, Google Trends, Datadog
server telemetry), **healthcare** (Covid deaths, hospital admissions), and
**economics** (FRED-MD, exchange rates, NN5). The finance share of the big
open corpora is tiny: Moirai's LOTSA is 0.10% economic/financial; Time-MoE's
corpus is ~0.0001% finance. The one partial exception is TimeGPT, whose
pretraining mixture explicitly includes finance and economics alongside
retail, healthcare, weather, energy, sensors, web and transport.

**What transfers, in principle.** These models learn generic time-series
structure: seasonality, level shifts, autocorrelation decay, volatility
clustering, and (in the newest ones) cross-series co-movement and known
future events. A retail-demand forecaster that reads a SKU's history
in-context and projects it forward is doing the same mechanical operation a
stock forecaster would do on a price series. The strongest transfer evidence
in the survey is in **traffic flow**: a 2026 Scientific Reports study applied
Chronos and Lag-Llama zero-shot to traffic prediction and found the
foundation models beat deep-learning models under both normal conditions and
disruptive events — traffic has regime shifts and disruptive events, which is
closer to equities than retail demand is. Chronos-2's group attention (it
attends across series in a batch, enabling zero-shot multivariate in-context
forecasts) and TimesFM-3's native multivariate forecasting with past/future
covariates are the first architectural steps toward the cross-series reasoning
our ranking task needs — but "in-context across a batch" is not a learned
cross-sectional model, and neither model has seen earnings, filings, or
relative value.

**Where transfer breaks — five specific breaks, not a general warning:**
1. **Univariate forecasting vs cross-sectional ranking.** Every generic TSFM
   forecasts one series at a time. Our decision is a rank over 56 names at a
   reset. Ranking separately-produced univariate forecasts discards the
   cross-sectional information that carries our validated signal (fundamentals,
   grades, relative value). A model can be good at each series and still rank
   them badly.
2. **Different noise regimes.** Retail demand, energy load and traffic are
   bounded, strongly seasonal, and mean-reverting; their signal-to-noise ratio
   is orders of magnitude higher than daily equity returns, where the
   unpredictable component dominates (Gu–Kelly–Xiu's best model explains
   0.40% of monthly return variance out of sample). A model tuned on
   predictable series systematically overstates its confidence on returns.
3. **No fundamentals, no events.** Nothing in a TSFM's pretraining teaches it
   that an earnings report, a filing, or a Fed decision changes a price. Our
   system's edge lives exactly there (grades from filings, catalyst guard).
   The TSFM sees the price move after the event and nothing before it.
4. **Horizon mismatch.** TSFM benchmarks use horizons of 1–30 steps on
   hourly/daily data; our decision horizon is 20 sessions. Iterating a
   1-step forecast 20 times compounds error; direct 20-step forecasting is a
   different, harder task with almost no published equity evidence.
5. **Evaluation-metric mismatch.** TSFM papers report RMSFE/CRPS against
   ARIMA on level forecasts. Our gate is total return vs SPY/QQQ with
   drawdown and Sharpe, net of 7.5 bps/side. A lower RMSFE on price levels
   does not imply a better rank, and a better rank does not imply a passing
   gate. The June 2026 equity benchmark is the only study in this survey that
   reports the right shape of result (20-day horizon, DM test) — and its
   gains over a random walk are small.

**The evidence bar for transfer.** Because the models were not built for
stocks, a benchmark win on retail/energy/traffic does not justify testing
them here. What would justify a test, per candidate class:
- **Generic TSFM for selection:** a zero-shot 20-session RankIC on our 56
  names, walk-forward, > 0 with Diebold–Mariano significance vs chance, AND
  beating a naive cross-sectional momentum rank on the same resets. A win on
  M5 or ETT does not count.
- **Generic TSFM for risk/volatility:** a published walk-forward vol-forecast
  win vs Log-HAR on equities (TTM already clears this bar at 1.3–1.8% —
  small, but real; see §1.2).
- **Multivariate TSFM (TimesFM-3, Chronos-2) for ranking:** a zero-shot
  joint forecast of our 56 names (with SPY, VIX and rates as covariates)
  whose implied 20-session rank beats the univariate-forecast rank on the
  same walk-forward — i.e. proof the cross-series attention adds ranking
  value, not just level accuracy.
- **Any TSFM as the core model:** none of the above bars is met today, and
  fine-tuning a generic TSFM on 56 names would be training a 200M-parameter
  model on ~2,637 name-sessions — the overfitting risk (§5) dominates any
  plausible transfer gain.

### 1.2 Time-series foundation models (generic)

| Model | Trained on | Predicts | Evidence on equities | Fit to our tasks |
|---|---|---|---|---|
| **TimesFM** (Google, 200M params; v2.5) | Google Trends, Wikipedia pageviews, synthetic; mostly non-financial | Univariate next-h forecast (patched decoder) | BoE/SNB real-time evaluation (daily macro/financial series since Jun 2025): median relRMSFE 1.108 vs ARIMA=1.000 — worse than benchmark. Fine-tuning beats zero-shot only ~27% of head-to-heads. June 2026 equity benchmark (5 liquid US names, 20-day horizon): TimesFM-2.5 led AAPL and JPM tasks, but gains over random walk small. Retail use: M5 Walmart / Corporación Favorita demand forecasting; secondary summaries claim 15–25% MAE reduction vs ARIMA on retail sets (car parts, restaurant visitors). | Poor. Univariate; no finance in pretraining; no cross-sectional ranking; no fundamentals. |
| **TimesFM-3** (Google, Aug 31, 2026, 330M params) | >1 trillion real + synthetic time points | **Multivariate**: several related series in one pass + past/future covariates (promotion calendars, weather) | Top average rank across GIFT-Eval, fev-bench, TIME (Google's own benchmarks). Retail example: a promotion schedule fed in as a covariate anticipates ~20% sales bump on promo days, invisible to a univariate model. No independent equity evaluation. **Licence: pretrained weights are non-commercial only** (timesfm-non-commercial-license-v1.0) — research/testing allowed, production/commercial use is not; commercial route is BigQuery's managed AI.FORECAST. | First generic TSFM that natively reasons across series — the closest architectural match to cross-sectional ranking. But: no equity evidence, no fundamentals, and the licence blocks deploying it in a live decision system. Research-only candidate. |
| **Chronos / Chronos-2** (Amazon, 20M–710M) | Public forecasting datasets + synthetic GP series; frequency metadata ignored | Univariate forecast via quantised tokens (T5) | BoE/SNB: median relRMSFE 1.109–1.147 — worse than ARIMA. June 2026 equities: Chronos won one AMZN task; DM test significant only for Chronos on AMZN. Benchmarked on 42 datasets (energy, transport, healthcare, retail, web, weather, finance; 27 out-of-corpus, zero-shot). Zero-shot traffic-flow study (Sci Rep 2026): foundation models beat DL models under normal and disruptive conditions. Chronos-2 adds group attention across series in a batch — zero-shot multivariate in-context forecasts. | Poor for Chronos (univariate; quantisation may erase small returns on high-priced names). Chronos-2's cross-series attention is the most interesting transfer feature in this family, but unproven on equities. |
| **Moirai** (Salesforce, LOTSA 27.6B timesteps) | LOTSA corpus — **only 0.10% economic/financial** | Univariate forecast (patched encoder) | BoE/SNB: median relRMSFE 1.158 — worst of the families. June 2026 equities: Moirai-2.0 led GOOG tasks; DM significant only for Moirai on GOOG. LOTSA's nine domains: energy, transport, climate, cloud operations, web, sales, healthcare, economics/finance, nature (sub-dataset contributions capped at 0.001 for balance). Six unseen evaluation sets: Electricity, Solar, Walmart, Weather, Istanbul Traffic, Turkey Power — best/second-best CRPS/MSIS on most. | Poor. Least finance in pretraining of the majors. Sales (Walmart) is its closest domain; it has seen retail demand, not earnings, filings or cross-sectional ranks. |
| **Lag-Llama** (Rasul et al.) | FX, weather, energy, sensors, web, transport | Univariate probabilistic forecast | BoE/SNB: median relRMSFE 1.864 — far worse than benchmarks. Pretraining corpus is the smallest in the survey (27 datasets, 7,965 series, ~352M tokens). Traffic study: Lag-Llama had higher MAE/RMSE than DL models on the full dataset — mixed evidence even in a home domain. | Poor. No equities focus at all. Weakest transfer candidate; the traffic study's positive headline is carried by Chronos, not Lag-Llama. |
| **TimeGPT** (Nixtla, API-only, undisclosed architecture) | Large mixture incl. finance, economics | Univariate forecast | BoE/SNB: **only family consistently close to benchmarks** (median relRMSFE 1.047); fine-tuning beats zero-shot 58% of head-to-heads (the only family above 50%). TradeSmith case study: replaced XGBoost for 22,000+ daily series forecasts (vendor case study, no independent walk-forward P&L). | Mediocre. Closest to usable, but API-only (not open weights), univariate, and "close to ARIMA" is not an edge. |
| **Tiny Time Mixers / TTM** (IBM, <1M params) | Mixed public series | Univariate forecast | VOLARE realised-volatility study (50 assets, 3 horizons): **the only TSFM to beat Log-HAR at every horizon**, by only 1.3–1.8%. | Narrow. Only as a volatility feature candidate (see §1.5), not for selection. |

**Transfer notes, model by model — what each one actually did outside stocks,
and what that implies for our problem:**
- **TimesFM (2.5):** the retail-demand workhorse — M5 Walmart and Corporación
  Favorita demand forecasting, car parts, restaurant visitors; secondary
  summaries claim 15–25% MAE reduction vs ARIMA on retail sets. Retail demand
  is the closest analogue in one respect (thousands of series, sparse history,
  promotion shocks) and the furthest in another (demand is bounded, seasonal,
  mean-reverting). What transfers: reading a series' statistical signature
  in-context. What doesn't: ranking, fundamentals, news-driven breaks.
- **TimesFM-3:** first natively multivariate TSFM (Aug 31, 2026) — forecasts
  several related series together and accepts known future covariates. The
  retail promotion example (a ~20% sales bump on promo days, invisible to a
  univariate model) is the clearest demonstration in the survey of why
  cross-series + covariates matter. For us the analogous "known future event"
  would be an earnings date or a catalyst — but TimesFM-3 has never seen one,
  and its weights are non-commercial, so it can be tested as research, not
  deployed.
- **Chronos / Chronos-2:** benchmarked on 42 datasets across energy,
  transport, healthcare, retail, web, weather and finance (Benchmark II: 27
  out-of-corpus datasets, zero-shot). The zero-shot traffic-flow result
  (Sci Rep 2026) is the strongest transfer evidence in this survey — traffic
  has regime shifts and disruptive events, and the foundation models still
  beat dataset-specific deep learning. Chronos-2's group attention is the
  first generic-TSFM mechanism that looks across series. Caveat: traffic is
  bounded and strongly periodic; equity returns are neither.
- **Moirai:** LOTSA's nine domains are energy, transport, climate, cloud
  operations, web, sales, healthcare, economics/finance and nature — with
  economics/finance at 0.10% and sub-dataset contributions capped at 0.001
  for balance. Its six unseen evaluation sets (Electricity, Solar, Walmart,
  Weather, Istanbul Traffic, Turkey Power) are energy/transport/climate/sales.
  Sales (Walmart) is the closest domain to our problem; the model has seen
  retail demand but not earnings, filings or cross-sectional ranks.
- **Lag-Llama:** the smallest pretraining corpus in the survey (27 datasets,
  ~352M tokens) and the worst financial-series performance (median relRMSFE
  1.864; fine-tuning wins 1.8% of head-to-heads). Even in traffic — a home
  domain — it had higher MAE/RMSE than deep-learning models on the full
  dataset. Weakest transfer candidate; the traffic study's positive headline
  is carried by Chronos, not Lag-Llama.
- **TimeGPT:** the only family whose pretraining mixture explicitly includes
  finance and economics (plus retail, healthcare, weather, energy, sensors,
  web, transport), and the only one consistently close to ARIMA on financial
  series (median relRMSFE 1.047). Its production use case is TradeSmith
  (22,000+ daily series, vendor case study, no independent walk-forward P&L).
  Closest to usable — but API-only, univariate, and "close to ARIMA" is not
  an edge.
- **TTM:** Bitcoin, demographics, weather, energy, web, traffic/transport in
  pretraining; the only TSFM to beat Log-HAR on realised volatility
  (1.3–1.8%). Volatility is the one place transfer has a published win — and
  it is a vol feature, not a return rank.
- **Others (MOMENT, Toto, Time-MoE):** MOMENT is fine-tuning-only (no
  zero-shot route) with finance/economics in pretraining; Toto is Datadog's
  103M-parameter model trained on ~1T points of cloud-infrastructure
  telemetry; Time-MoE's 300B-point corpus is ~0.0001% finance. None adds a
  capability the models above lack.

**Verdict on generic TSFMs:** do not fine-tune any of them as the core model.
Zero-shot they mostly fail against ARIMA on financial series; fine-tuning usually
makes them worse (27% win rate); and even the June 2026 equity benchmark that
looks most favourable (TSFMs took 8 of 10 task wins) shows gains over a random
walk so small that only 2 of 10 survive a Diebold–Mariano test. They also solve
the wrong problem (one series at a time). The one defensible use is a cheap
zero-shot volatility feature (TTM), and even that buys ~1.5% over Log-HAR.
TimesFM-3 is the one new candidate worth a research-only zero-shot test if the
Kronos test is ever run — as a joint 56-name forecast, not as a core model —
and its non-commercial licence blocks production use.

### 1.3 Finance-native foundation models — the only pre-trained candidates whose training data matches the domain

**Kronos (Tsinghua University, AAAI 2026, arXiv:2508.02739, MIT licence,
open weights on GitHub/HuggingFace, 4.1M–499M params).**
- Trained on: **>12 billion K-line (OHLCV) records from 45 exchanges**,
  stocks/futures/crypto/FX, minute to monthly bars. A specialised tokenizer
  (binary spherical quantisation) turns each OHLCV bar into hierarchical
  discrete tokens; a decoder-only transformer predicts the next candle.
- Predicts: next K-line(s) — a generative forecast (each run samples a path,
  not a fixed prediction). Its headline metric is **RankIC** (rank correlation
  between predicted and actual return rankings across assets) — the only
  candidate in this survey whose evaluation metric is a cross-sectional rank,
  which is our selection task's shape.
- Evidence: paper reports **zero-shot RankIC 0.048 (base, 102M)** and **+93%
  RankIC over the leading general TSFM, +87% over the best non-pretrained
  baseline**; 9% lower MAE on volatility forecasting; +22% generative fidelity.
  Critical reading: 0.048 absolute RankIC is small (a RankIC of 0.05 is a weak
  signal in money terms, however large the relative gain); the training data is
  not published; independent community testing reports direction accuracy near
  a coin flip, a mean-reversion bias, and **an acknowledged data-leakage bug in
  the fine-tuning pipeline**. No published result is a live trading record with
  costs. RankIC is a ranking metric, not a P&L.
- Fit: **the best pre-trained candidate for our selection task, and the only
  one worth a direct test** — because (a) its pretraining is financial, (b) its
  metric is cross-sectional ranking, (c) weights are open (MIT) and small enough
  to run locally, and (d) it can be tested zero-shot with no training: compute
  its 20-session RankIC on our 56 names, walk-forward, and check whether it
  beats chance and whether it adds anything to the grade calibration. But it
  knows nothing about earnings dates, filings, or the grade system; it sees
  OHLCV only; and its horizon is next-bar(s), not 20 sessions — the 20-session
  use would need iterated or direct multi-step forecasting, which compounds
  error. Treat as a candidate 6th analyst signal, not a replacement system.

**FinCast (CIKM 2025, ~1B params, ~20B financial time points).**
- Finance-native like Kronos, similar claims (dramatically outperforms generic
  TSFMs on financial tasks). Less independently verified detail available at
  research time than Kronos; same univariate-forecast caveats (OHLCV only, no
  fundamentals, no cross-sectional features). Watch, do not test first —
  Kronos is open-weight, MIT-licenced, and better documented.

### 1.4 Financial NLP models — for the missing sentiment analyst, not for returns

**FinBERT (ProsusAI/finbert; Araci 2019; Yang et al. 2020).**
BERT-base further pre-trained on financial text (Reuters TRC2) and fine-tuned
on Financial PhraseBank for sentiment classification. Strong at the language
task; weak at the money task. The sharpest evidence is a 2025 study on ~1.86M
news headlines (J. Risk Financial Manag. 2025): **FinBERT news sentiment lacks
robust predictive power for stock returns; classification accuracy stays close
to the random baseline**, while forward-looking implied sentiment (VIX) captures
~45–50% of return variation. Other FinBERT+technical hybrids report improved
AUC/trading profit, but on small samples without the walk-forward discipline
this system requires. Fit: **as a feature, not a model** — it is the natural
replacement for the missing sentiment analyst in the grade system (the repo's
DeepSeek earnings-release tone layer is unsourceable point-in-time). A daily
per-name FinBERT sentiment score from earnings releases/news, built with strict
publication timestamps, is a legitimate new feature to test. It is not a return
predictor on its own.

**FinGPT (AI4Finance Foundation, open-source, LoRA fine-tunes of open LLMs).**
Sentiment F1 up to **87.62%** (comparable to GPT-4), headline classification
95.50% — but **stock-movement prediction 45–53%**, i.e. a coin flip. Same
conclusion as FinBERT: excellent reader, not a price model. **BloombergGPT**
(50B params, ~$3M training, proprietary, internal-only) is not available to us
at all. **Lopez-Lira & Tang (2023)** show ChatGPT headline sentiment predicts
**next-day** returns and subsumes a commercial sentiment score — but the
horizon is one day, the effect decays, and our decision horizon is 20 sessions
at resets. Fit: same as FinBERT — a sentiment-feature source, not a model.

### 1.5 Cross-sectional NNs and the honest benchmark — design references, not downloadable weights

**Gu, Kelly & Xiu (2020, Rev. Financ. Stud., "Empirical Asset Pricing via
Machine Learning").** The landmark: ~30,000 US stocks, 94 characteristics,
monthly out-of-sample R² **0.40% for a 3-layer neural net** (vs 0.34% gradient
boosted trees, 0.19% GLM, 0.11% elastic net; some secondary summaries cite
0.70% for the net — the absolute level is below 1% either way). Long-short
decile spread Sharpe **2.45 equal-weighted / 1.35 value-weighted**. Dominant
predictors: **price trend (momentum, industry momentum, short-term reversal),
then liquidity (size, dollar volume, spread), then volatility/beta.** Two
caveats that matter for us: the edge concentrates in **microcaps/illiquid
names the authors call unscalable**, and it **dies to transaction costs**.
Our universe is 56 liquid names, not 30,000 — the GKX result does not transfer
directly, and our own logistic test (AUC 0.37 OOS) is the local evidence that
matters more. GKX is a design reference (shallow net, ~56 neurons, cross-
sectional characteristics, expanding-window CV, OOS IC as the metric), not a
model to download.

**Chen, Pelger & Zhu (2024, Manag. Sci.)** — no-arbitrage deep learning
outperforms benchmarks out-of-sample on Sharpe, R² and pricing errors.
**Kelly, Kuznetsov, Malamud & Xu (2025)** — transformer architectures embedded
directly in stochastic-discount-factor construction. Both are from-scratch
architectures with economic structure, not pre-trained weights. They support
the same design lesson as GKX: if a NN is built, give it economic structure
(a ranking/loss that respects no-arbitrage, or a cross-sectional objective),
not a generic sequence model.

**Volatility / risk.** The risk task has the clearest benchmark, and it is not
a NN: **Corsi's HAR (2009)** — daily/weekly/monthly realised-vol components —
remains hard to beat. Audrino et al. (2024, 1,455 stocks): **HAR beats ML
models with proper fitting**; Kilic (2026, Fed FEDS paper): ML does not
systematically outperform the econometric set (HAR, ARFIMA, Markov-switching
HAR). An Oct 2026 horse race (25 instruments, 2013–2026) finds ridge on an
extended predictor set the best single forecaster (QLIKE ratio 0.70 vs HAR),
with ML gains concentrated in turbulent periods and longer horizons. And the
TSFM vol study (§1.2) finds only TTM beats Log-HAR, by 1.3–1.8%. Conclusion:
the risk model should be **Log-HAR or ridge**, not a NN, and its job is a
volatility forecast, not a sizing decision.

**Reinforcement learning / portfolio (FinRL, multi-agent DRL, LiMT).**
LiMT (2026 preprint) jointly predicts return, volume shock and volatility with
a mixture-of-experts + cross-task gating, and reports a CSI300 backtest Sharpe
1.22 → 1.86 — but on Chinese A-shares, as a preprint, without US walk-forward
evidence with costs. Multi-agent DRL papers decompose risk/return/transaction
into agents, but are backtest-only with idealised execution. RL is not viable
here in any case: a policy needs thousands of episodes; our sleeve makes 7
entries in 4 years. No pre-trained RL policy exists for our system. Not a
candidate.

### 1.6 Shortlist — what, if anything, is worth testing vs building from scratch

| Candidate | Route | Test | Success bar (pre-registered) | Why it earns the test |
|---|---|---|---|---|
| **Kronos (base, 102M)** | Pre-trained, zero-shot | 20-session RankIC on our 56 names, walk-forward; then: does adding its rank as a 6th analyst improve grade calibration (A mean excess, win rate) on test alone? | Walk-forward RankIC > 0 with Diebold–Mariano significance vs chance, AND grade-calibration improvement on test alone | Only candidate whose training data is financial AND whose metric is cross-sectional ranking; open weights; no training needed; cheapest falsifiable test of the pre-trained route |
| **TimesFM-3 (330M)** | Pre-trained, zero-shot, research-only | Joint zero-shot forecast of our 56 names (SPY, VIX, rates as covariates); implied 20-session rank vs the univariate-forecast rank on the same walk-forward | Implied rank beats the univariate rank walk-forward with DM significance, AND improves grade calibration on test alone | First generic TSFM that natively reasons across series — the only non-stock candidate whose architecture matches ranking. Non-commercial licence blocks production use, so it can only ever be a research signal, never the live model |
| **FinBERT (or FinGPT) sentiment score** | Pre-trained, as a feature | Daily per-name sentiment from earnings releases/news (strict publication timestamps); test as an additional feature in the grade calibration / a 6th analyst | Improves A-vs-B/C separation on test alone, or fills the missing sentiment analyst with a measurable calibration gain | Directly replaces the one missing analyst in the grade system; language task it is actually good at |
| Generic TSFMs (TimesFM 2.5, Chronos, Moirai, Lag-Llama, TimeGPT) | — | Do not test as the core model | — | Univariate, ~no finance in pretraining, zero-shot mostly fails vs ARIMA, fine-tuning usually hurts; wrong problem shape. Their best transfer evidence is retail demand / energy / traffic — bounded, seasonal, mean-reverting series, not equity returns (see transfer framework in §1.1) |
| FinCast | — | Watch, do not test first | — | Less verified than Kronos; same univariate caveats |
| GKX / Chen-Pelger-Zhu / Kelly et al. | Design reference | — | — | No downloadable weights; use their design (shallow net, cross-sectional characteristics, expanding-window CV, OOS IC) if building from scratch |
| RL / multi-agent DRL | — | Do not test | — | No sample (7 entries); no pre-trained policy; backtest-only evidence |

**If Kronos zero-shot fails** (RankIC ≈ 0 walk-forward, no calibration gain),
the pre-trained route is closed, and the from-scratch route faces the same
no-signal evidence as the logistic test — in that case the correct conclusion
is NO-GO on a NN until new features (sentiment, earnings surprise, analyst
revisions — §3) are added, because the bottleneck is features/signal, not
model capacity. The same applies to TimesFM-3: if its joint forecast's implied
rank does not beat the univariate rank walk-forward, the multivariate-transfer
claim is closed too, and no generic TSFM remains as a candidate.

---

## 2. One model or multiple? — Recommendation: NEITHER one big model NOR a model per task. A hybrid: keep the validated rule-based selection; separate small models only where a task has data and signal; no model at all for sizing; risk as a separate econometric model; timing as a rule.

### 2.1 The four tasks, and what data each one actually has

| Task | What it predicts | Decision it feeds | Training samples available | Label noise |
|---|---|---|---|---|
| (a) Selection — which name to hold (grade + conviction) | 20-session forward excess return vs SPY, per name, at each reset | Buy/hold/sell at resets | 2,637 name-sessions (all grades); 247 A name-sessions | High (single-name 20-day returns are fat-tailed; one MU is +269%) |
| (b) Sizing — what fraction of the sleeve to invest | Whether / how much to size up the selected name | Sleeve fraction f at entry | **7 sleeve entries** (6 closed + 1 open) | Extreme (f is decided 7 times in 4 years) |
| (c) Risk — expected drawdown / volatility of a position | Forward realised volatility / drawdown of the held name | Position risk, guard, dashboard risk display | Daily data: ~1,000 days × 54 names ≈ 54,000 name-days; vol is persistent, so effective sample is large | Low-moderate (volatility clusters; HAR-type structure is stable) |
| (d) Timing — when to enter/exit at resets | Whether this reset is a good time to enter (vs wait) | Enter now vs stay parked | 51 resets (one timing decision per reset) | High (regime is the label; regimes are few) |

The sample-size column is the whole argument. Selection and risk have thousands of
observations; sizing has seven; timing has fifty-one. **A single multi-task model
trained jointly would be dominated by the abundant tasks (risk/volatility, daily)
and starved on the scarce ones (sizing, timing).** The scarce tasks would ride on
representations learned for the abundant tasks — which is exactly how negative
transfer happens (see §2.3).

### 2.2 Dependency analysis, pair by pair

**Sizing depends on risk — but only if risk is predictable independently of return.
In our data it is not.** The sizing-rules test showed why: with a single-position
sleeve, the drawdown and the upside are the same single-name event. Vol scaling
cut the sleeve's drawdown by 1.2pp and its return by 85pp (S2 +100.7% vs flat
+185.9%). The regime test's vol scaling worked because that sleeve held many
names and the Jun–Aug 2026 crash was market-wide; here the name that draws down
is the name that runs. A risk model that says "MU is volatile, size down" is
correct about volatility and wrong about money — it sizes down the +269% trade.
So sizing-from-risk is not a dependency to exploit; it is a coupling to avoid.
This is also why the ML sizing model failed in the specific way it did: it sized
MU at the floor.

**Selection depends on sizing — no, and the direction matters.** Selection (which
name) is decided first; sizing (how much) is conditional on the selected name.
But the reverse coupling is real and damaging: if selection is judged by the
sleeve's realised return, and the sleeve's return is the selected name's return
times f, then a bad sizing rule makes good selection look bad and vice versa.
Our tests kept selection fixed and varied sizing precisely to break this coupling.
A single model that jointly learns "which name" and "how much" entangles the two
errors: a sizing error on MU would read as a selection error on MU. Separate
stages, each validated alone, are what let us conclude "selection ranks returns;
sizing adds nothing" instead of "the system doesn't work."

**Selection depends on risk — weakly, and only as a veto.** A name can grade A and
still be unholdable (e.g. an earnings cliff tomorrow, or a vol spike that breaks
the dashboard's risk budget). That is a gate, not a ranking input: risk vetoes,
it does not order. The catalyst guard already plays this role as a rule. A risk
model feeding selection should be a binary gate (holdable / not), not a continuous
input to the ranking — otherwise the ranking inherits the risk model's errors.

**Timing depends on selection and on regime — and timing is the weakest task.**
Timing here means "enter at this reset vs wait." There are 51 resets in four
years, i.e. 51 timing labels, of which the system was invested ~99.9% of the
time. There is almost nothing to learn: the base rate of "enter" is ~100%.
The guard-augmented test showed the guard costs return (−24pp) without improving
drawdown — timing-by-catalyst-avoidance does not pay on our data. A timing model
would be fitting 51 labels with a regime feature that has maybe 3–4 distinct
regimes in the window. No model earns its keep here; the reset grid + guard rule
is the timing system, and it should stay a rule.

**Risk depends on selection — no.** Forward volatility of a name is largely a
property of the name and the market (its own realised-vol history, market vol),
not of whether it grades A. The risk model can be trained on all names, all days,
independently of the grade system. That independence is a feature: it means the
risk model can be validated on 54,000 name-days without touching the selection
logic.

### 2.3 Would a single multi-task model help or hurt?

The multi-task learning literature gives a precise answer, and it is conditional.
Hard parameter sharing (Caruana 1997) helps when tasks share structure, data is
scarce, and noise is high — and hurts (negative transfer) when task gradients
conflict, when one task dominates the loss, or when tasks need genuinely different
representations. Standley et al. (2020) measured joint training directly and found
that **which tasks train well together is not predicted by which tasks transfer
well, and the best partition of tasks into groups often beats both one big
multi-task network and fully separate networks.** The practical diagnostic is to
train separate models first, then train the joint model, and check whether any
task got worse — if it did, that is negative transfer.

Applied to our four tasks, the conflicts are concrete, not theoretical:

1. **Loss-scale conflict.** Return prediction (selection) is a noisy classification
   / ranking loss on 2,637 samples; volatility prediction (risk) is a smooth
   regression loss on ~54,000 samples. A summed loss hands optimisation to the
   risk task. The sizing task (7 samples) would contribute nothing measurable to
   any joint loss — it would be a passenger, not a task.
2. **Gradient conflict.** The return head wants features that push toward
   high-momentum names (momentum is the dominant predictor in Gu-Kelly-Xiu; our
   technical analyst already uses it). The risk head wants features that push
   away from those same names, because high-momentum names in our universe are
   high-volatility names (MU realised vol ≫ 15% target; the vol scaler sat at
   its floor). The two heads pull the shared representation in opposite
   directions on exactly the names that matter. That is the textbook setup for
   negative transfer.
3. **Error compounding.** If the deployed action is "select, then size by the risk
   model's output, then gate by the timing model's output," the probability of a
   correct action is the product of stage accuracies. At ~55–60% per stage (the
   honest level for 20-session return prediction — see §1.5), three stages give
   ~20% joint accuracy on the action, worse than any single stage. Our current
   architecture avoids this: grade selects (validated), flat sizes (no model),
   guard gates (rule). Each stage is auditable alone — which is exactly how we
   caught the logistic model's failure (AUC 0.37) instead of shipping it.
4. **Interpretability.** Ani must be able to judge the dashboard's actions
   (ACTION + SIZE, grade as the reason). A single multi-task net is a black box
   whose sizing output cannot be explained in the dashboard's terms. Separate
   small models with named outputs (a rank score, a vol forecast, a gate flag)
   preserve the audit trail the system is built on.

There is one genuine case for sharing: **selection and risk both benefit from a
shared cross-sectional encoder** (the same per-name feature vector, the same
cross-sectional ranks). But that is feature sharing, not model sharing — one
feature pipeline feeding two separate, separately-validated heads. That is the
hybrid recommended below.

### 2.4 Recommendation (hybrid)

| Task | Model? | What it predicts | Why |
|---|---|---|---|
| (a) Selection | **Keep the rule-based grade system.** Do NOT replace it with a NN yet. Test a NN only as a 6th analyst signal (see §1.6), judged by whether grade calibration improves. | Grade A/B/C + conviction (existing) | Only component with validated signal on our universe (A +3.60% vs B +1.23%); interpretable; dashboard-ready. |
| (b) Sizing | **No model.** Keep flat 20%. | — | 7 training entries; three independent failures (rules, logistic ML, conviction diagnostic); sizing-from-risk cuts the carrying trade. |
| (c) Risk | **Separate small econometric model, not a NN.** Log-HAR or ridge on HAR components + cross-sectional vol features. | 20-session forward realised vol / drawdown of the held name | Data is abundant and the structure is stable; HAR is the benchmark NNs fail to beat (see §1.5); output is a named number the dashboard can show and Ani can judge. |
| (d) Timing | **Rule, not a model.** Reset grid + catalyst guard. | Enter / wait at each reset | 51 labels; guard-augmented test showed timing-by-avoidance costs return without improving drawdown. |

If a NN is ever built, it is **one narrow model for selection ranking only**
(§3.4), with the risk model kept separate and the sizing left flat. The
multi-task single model is a NO — on sample-size, gradient-conflict, error-
compounding, and interpretability grounds, all four of which are evidenced by
our own failed tests, not just by the literature.

---

## 3. Features — as important as the model

### 3.1 What the literature says predicts cross-sectional returns

The factor literature's honest summary (Harvey, Liu & Zhu 2016, RFS: 316
published factors, new factor needs |t| ≈ 3.0 not 2.0; Hou, Xue & Zhang 2020:
452 anomalies re-tested, **65% fail |t| > 1.96** with NYSE breakpoints and
value-weighting; McLean & Pontiff 2016: 97 predictors, returns **26% lower
out-of-sample and 58% lower post-publication**): most published predictors are
weak, and the ones that survive decay once known. The survivors, with the
strongest and most replicated evidence, are:

| Family | Evidence | Our experience |
|---|---|---|
| **Momentum / price trend** (Jegadeesh & Titman 1993, ~1%/mo; Moskowitz et al. 2012 time-series momentum; GKX: dominant predictor family) | Strongest replicated cross-sectional predictor; 12-1 momentum, industry momentum, residual momentum | Already in the technical analyst (residual momentum 120 skip 21, weekly/daily trend). The 9/21 reclaim *entry rule* failed, but momentum as a *ranking feature* is a different thing and is validated inside the grade calibration. |
| **Value** (Fama & French; price/sales, price/book vs peers) | Replicated but weakens in recent decades; works best vs peers, not absolute | Value analyst exists (price/sales vs side peers). **Value-at-3 did NOT reproduce** on our universe (H2 equal > H1 value-3 on return, Sharpe, drawdown); value score finite only 45.8% of panel. Keep at weight 1, do not re-weight up. |
| **Profitability / quality** (Novy-Marx; Asness-Frazzini-Pedersen quality; Hou-Xue-Zhang q-factor: profitability + investment) | Among the most robust post-2007 (profitability is the only long-short factor whose Sharpe held up after 2007 in one replication survey) | Fundamental analyst uses revenue growth/acceleration + gross margin. Gross margin is a quality proxy. Keep; add investment (asset growth / capex) only if PIT-safe from EDGAR. |
| **Low volatility / low beta** (Frazzini & Pedersen 2014 BAB; Ang et al. 2006 idiosyncratic vol puzzle: high IVOL → low returns) | Replicated; BAB Sharpe ~0.78 in the original | Realised vol / ATR already features in the ML test (vol +0.158 in-sample, reversed OOS). IVOL (residual vol vs SPY) is NOT currently a feature — candidate addition. |
| **Size / liquidity** (market cap, dollar volume, spread) | GKX: liquidity is the second-most important predictor family | Market cap is implicit in the value analyst (size-neutral cheapness). Dollar volume is used in the rotation participation gate. Keep as explicit rank features. |
| **Earnings momentum / PEAD** (Bernard & Thomas; Chordia & Shivakumar; analyst revisions, Jegadeesh et al.) | Post-earnings-announcement drift is one of the most replicated anomalies; analyst revisions predict returns | **NOT in our system at all.** No earnings-surprise or revision feature. Highest-value missing family. Needs earnings dates + surprise vs consensus (consensus is a data-availability question; earnings date alone gives a drift-window feature). |
| **Sentiment / text** (Tetlock 2007 pessimism; Lopez-Lira & Tang 2023 ChatGPT headlines predict next-day returns; FinBERT §1.4) | Real at short horizons (1 day), decays fast; FinBERT sentiment alone has no robust return power (JRFM 2025) | **Missing** — the sentiment analyst is absent (DeepSeek layer unsourceable). Candidate as a feature (§1.4), not a model. |
| **Macro / regime** (SPY/QQQ vs 200-day, VIX, rates, KOSPI) | Regime conditions momentum payoffs (Cooper et al. 2004: momentum after UP markets); vol regime changes sizing, not ranking | Already in (regime dummies in ML test; rotation analyst). Regime did NOT fix drawdown (R4's worst drawdown was entirely in UP regime). Keep as context/gate, not as a ranking feature. |
| **Volatility / risk features** (HAR daily/weekly/monthly RV, ATR, distance to 200-day, realised vol) | Volatility is highly persistent and forecastable (HAR); the *level* of vol predicts drawdown, not return direction | dist_200d was the strongest in-sample coefficient in the ML test (−0.314) and **reversed out of sample** — a warning that in-sample vol/price-distance features do not travel. HAR components are the right risk features; they are not return features. |

### 3.2 Recommended feature set for a from-scratch model (if built)

Design principles: every feature cross-sectionally ranked (percentile within the
56-name universe at the reset — ranks are PIT-safe if computed from data
available at the reset); no feature that uses the label window; scalers fitted
on train only; missing → neutral 0.5 only where the grade system already does
so, otherwise leave missing as its own indicator (the ML test's NaN→0.5 for
value score hides missingness — better to add a missing indicator).

| # | Feature | Family | PIT-safe? | Notes |
|---|---|---|---|---|
| 1 | Residual momentum 120d skip 21 (vs SPY, beta-clipped) | Momentum | Yes (prices to reset close) | Already in technical analyst; GKX's top family |
| 2 | 12–1 momentum (total return, skip most recent month) | Momentum | Yes | Classic Jegadeesh-Titman; distinct from #1 (no beta adjustment) |
| 3 | Short-term reversal (prior 20-session return, signed negative) | Momentum | Yes | GKX lists short-term reversal among top predictors |
| 4 | Distance to 200-day SMA, cross-sectional rank | Price/trend | Yes | Was strongest in-sample in ML test and reversed OOS — include, but watch it; it is a mean-reversion bet |
| 5 | Weekly trend (close vs rising weekly 21 EMA) + daily trend (21 vs 50 EMA) | Trend | Yes | Already in technical analyst |
| 6 | Log revenue YoY / QoQ / acceleration; quarterly gross margin (percentile ranks) | Fundamental/quality | Yes **only by EDGAR filed date** | Already in fundamental analyst; our PIT discipline (earliest-filed filing wins) must be kept |
| 7 | Price/sales vs side peers (size-neutral cheapness) | Value | Yes (EDGAR TTM revenue + shares, PIT) | Already in value analyst; finite only 45.8% — add missing indicator |
| 8 | Asset growth / investment (q-factor leg) | Quality/investment | Yes (EDGAR, filed date) | New; Hou-Xue-Zhang's second leg; cheap to add from the same EDGAR facts |
| 9 | Idiosyncratic volatility (residual vol vs SPY, 60d) | Low-vol | Yes | New; Ang et al. puzzle — high IVOL predicts low returns |
| 10 | 20-day realised vol (annualised) + ATR14/close | Risk | Yes | Already in ML test; use as a *risk* input, not a return feature |
| 11 | HAR components: RV daily / weekly / monthly (log) | Risk | Yes (intraday or daily closes) | The risk model's features; HAR is the benchmark (§1.5) |
| 12 | Market cap rank + dollar-volume rank | Size/liquidity | Yes | GKX second family; partly implicit today — make explicit |
| 13 | **Earnings surprise / PEAD window** (most recent earnings surprise vs consensus; days since earnings) | Earnings momentum | Yes **only by announcement date** | Highest-value missing family; consensus data availability must be verified before inclusion — if no consensus source, use earnings-date recency + announcement return as a proxy |
| 14 | **FinBERT sentiment score** (earnings releases + news, trailing 20 sessions, publication-timestamped) | Sentiment/text | Yes **only by publication timestamp** | Fills the missing analyst (§1.4); needs a news feed with timestamps; test as a feature, not a model |
| 15 | **Analyst revision momentum** (net upgrades/downgrades, trailing 60d) | Earnings momentum | Yes (revision date) | Data-availability dependent; include only if a timestamped source exists |
| 16 | Grade + conviction (H2, no-sentiment) and per-analyst stances | Grade system | Yes | The validated signal; the NN's job is to *add* to this, not replace it — test NN-with-grades vs grades-alone |
| 17 | Regime: SPY/QQQ vs 200-day; VIX level | Macro/regime | Yes | Context/gate features; do not expect them to rank returns |

**Features to EXCLUDE:** conviction as a *sizing* input (three independent
failures: conviction-scaled sizing ≈ flat; ML coefficient ≈ 0; no within-A
ranking); 9/21 reclaim signals as features (the whole family failed; a
reclaim flag is an entry trigger, not a ranking feature); any feature using
analyst price targets or consensus price targets (Ani's standing rule — targets
are a wide, usually wrong range); any feature normalised on the full window
(look-ahead); any feature using the label window (forward returns, post-reset
filings).

### 3.3 Point-in-time discipline (the non-negotiable part)

- EDGAR facts: use **filed date**, never period-end date (the grade system
  already does this; keep it).
- Earnings: use **announcement date**; surprise needs a consensus snapshot
  from *before* the announcement, not a revised consensus.
- News/sentiment: use **publication timestamp**; a story published after the
  reset close cannot be a reset feature.
- Prices: Adj Close total return; corporate actions handled by the adjusted
  series; scalers/ranks fitted on the training window only, never the full
  window (the ML test did this correctly).
- Universe: the 56 names are the *current* watchlist. Names that delisted or
  died before 2022 are absent — state this survivorship note in any report;
  it flatters the backtest and cannot be fixed retrospectively without a
  historical constituent list.
- Walk-forward: tune 2022–2024 / test 2025–2026 (same as all prior tests);
  no hyperparameter tuning on the test period; one model, one verdict.

### 3.4 If a from-scratch model is built — the single most defensible first model

**A shallow MLP (2 hidden layers, ~32 units, dropout + weight decay, early
stopping on the tune window) predicting 20-session forward excess return vs
SPY as a cross-sectional rank, trained on ALL name-sessions at resets
(n≈2,637), with a gradient-boosted-trees model trained on the identical
features as the control that must be beaten for the NN to be adopted.**
Why this shape: it is the GKX design (shallow net, cross-sectional
characteristics, expanding-window CV, OOS IC) — the only NN design with
peer-reviewed out-of-sample evidence in this exact task — scaled down to our
data; the GBDT control is there because GKX's own numbers show trees at
0.34% vs the net at 0.40%, i.e. the net's edge over trees is small and may
not exist on 56 names. If the MLP cannot beat the GBDT out-of-sample, the
NN adds nothing and the GBDT (or the grade system alone) is the answer.
Selection only — sizing stays flat, risk stays HAR/ridge, timing stays a rule.

---

## 4. Go / No-Go — this section follows from the survey (§1), not the other way round

### GO (immediate, cheap, falsifiable)
1. **Kronos zero-shot evaluation** as a 6th ranking signal: compute its
   20-session RankIC on our 56 names, walk-forward (tune 2022–2024 / test
   2025–2026), and test whether adding its rank improves grade calibration
   on the test period alone. No training, open weights, days of work.
   Success bar (pre-register before running): walk-forward RankIC > 0 with
   Diebold–Mariano significance vs chance, AND a calibration gain on test
   alone (A mean excess or win rate up vs grades-alone).
1b. **TimesFM-3 zero-shot joint forecast (research-only)** — run alongside
   the Kronos test, not after it: a joint forecast of our 56 names (SPY, VIX,
   rates as covariates), implied 20-session rank vs the univariate-forecast
   rank on the same walk-forward. Success bar: implied rank beats the
   univariate rank with DM significance AND improves grade calibration on
   test alone. Its non-commercial licence means it can only ever be a
   research signal, never the live model — if it passes, the question is
   whether the multivariate mechanism is worth replicating in a from-scratch
   model, not whether to deploy TimesFM-3 itself.

### CONDITIONAL GO (only if a precondition is met)
2. **From-scratch shallow MLP + GBDT control** (§3.4) — only if (a) Kronos
   or TimesFM-3 shows walk-forward signal, OR (b) new PIT-safe features are added first
   (sentiment via FinBERT on earnings releases, earnings surprise, analyst
   revisions). If neither holds, the correct conclusion is NO-GO: the
   bottleneck is features/signal, not model capacity, and a bigger model on
   the same 9 features that produced AUC 0.37 is a more expensive way to
   overfit.

### NO-GO
3. **One multi-task model for selection + sizing + risk + timing.** Fails on
   sample-size imbalance (7 vs 2,637 vs ~54,000), gradient conflict (return
   head wants high-momentum names; risk head wants to avoid them), error
   compounding across stages, and interpretability (Ani must judge dashboard
   actions).
4. **Fine-tuning a generic TSFM as the core model.** Wrong pretraining data,
   wrong problem shape (univariate), zero-shot mostly fails vs ARIMA,
   fine-tuning usually hurts.
5. **Any NN for sizing alone.** 7 sleeve entries; three independent failures;
   the sizing question is answered (flat).
6. **Reinforcement learning.** No episodes (7 entries); no pre-trained policy.

### Decision tree
Kronos zero-shot RankIC walk-forward (and TimesFM-3 joint-forecast rank,
run alongside) → if both ≈ 0, pre-trained route closed; do not build a NN
until new features exist → if either > 0 with significance, test it as a
6th analyst; if it improves calibration on test alone, adopt as a signal
(not as a replacement system) → from-scratch MLP only after that, with
GBDT control, same gate.

---

## 5. Key risks and how each recommendation handles them

| Risk | How the recommendation handles it |
|---|---|
| **Small data** (~250 A name-sessions; 7 sleeve entries; 51 resets) | No model is trained on sleeve entries at all (sizing stays flat). The NN, if built, trains on all 2,637 name-sessions, not just A names. Kronos needs no training. The risk model trains on ~54,000 name-days. |
| **Overfitting / backtest overfitting surface** (each new test is another chance to find a lucky pass; HLZ t≈3.0 bar; McLean-Pontiff decay) | One model, one pre-registered verdict, walk-forward, same gate, GBDT control, DM significance for Kronos. No model-shopping, no tuning on test. |
| **Transfer mismatch** (pretrained on weather/energy/traffic, or on 45 exchanges' K-lines that are mostly not our 56 names) | Generic TSFMs rejected for this reason. Kronos tested zero-shot *on our universe* before any adoption — transfer is measured, not assumed. |
| **Look-ahead / PIT leakage** | §3.3 discipline: filed dates, announcement dates, publication timestamps, train-only scalers, walk-forward splits. The FinBERT sentiment feature is the highest-leakage-risk item and needs timestamp discipline stated in its own test. |
| **Single-trade dependence** (H3's pass rests on MU) | No recommendation here claims to fix it. The NN is judged by whether it improves *selection ranking* (calibration), not by whether it reproduces a headline return. The paper trade remains the arbiter (May 2027). |
| **Interpretability / Ani must judge the dashboard** | Grade system stays rule-based and explainable; any NN output enters only as a named analyst signal with a calibration number attached; sizing and timing stay rules. |
| **Cost / compute** | Kronos base (102M) runs locally; FinBERT is a BERT-base; the MLP is tiny. The DGX Sparks are not needed for any of this — the data is the constraint, not compute. Do not let GPU availability justify a bigger model. |

---

## Sources

- Grading-system test, ML sizing test, sizing-rules test (this workspace,
  2026-11-08): `grading-system-test-2026-11-08.md`,
  `ml-sizing-test-2026-11-08.md`, `sizing-rules-test-2026-11-08.md`.
- Gu, Kelly & Xiu (2020), "Empirical Asset Pricing via Machine Learning",
  Rev. Financ. Stud. — NN monthly OOS R² 0.40%, GBT 0.34%, GLM 0.19%;
  long-short Sharpe 2.45 EW / 1.35 VW; edge in microcaps, dies to costs.
- Chen, Pelger & Zhu (2024), Manag. Sci. — no-arbitrage deep learning beats
  benchmarks OOS. Kelly, Kuznetsov, Malamud & Xu (2025) — transformer SDF.
- Harvey, Liu & Zhu (2016), RFS — 316 factors, new-factor |t| bar ≈ 3.0.
  Hou, Xue & Zhang (2020), RFS — 452 anomalies, 65% fail |t| > 1.96.
  McLean & Pontiff (2016), J. Finance — 97 predictors, −26% OOS, −58%
  post-publication.
- Caruana (1997) — multi-task learning, hard parameter sharing. Standley et
  al. (2020) — best task partition often beats one big MTL net and separate nets.
- Kronos: Shi et al., arXiv:2508.02739, AAAI 2026 — 12B+ K-lines, 45 exchanges;
  zero-shot RankIC 0.048 (base); +93% vs leading TSFM. Independent review
  (andrew.ooo, Nov 2026): direction accuracy near coin flip in community
  tests, mean-reversion bias, acknowledged fine-tuning leakage bug.
- FinCast: CIKM 2025, ~1B params, ~20B financial time points (per secondary
  summary; less independently verified than Kronos).
- TimesFM / Chronos / Moirai / Lag-Llama / TimeGPT: Bank of England / SNB
  real-time evaluation (Stucki, CCBS MPC, Jun 2026) — median relRMSFE vs
  ARIMA: TimeGPT 1.047, TimesFM 1.108, Chronos-2 1.109, Chronos 1.147,
  Moirai 1.158, Lag-Llama 1.864; fine-tuning beats zero-shot 27% of
  head-to-heads (TimeGPT 58%). "Pretrained Time-Series Foundation Models for
  Financial Return Forecasting" (Jun 2026): 5 liquid US equities, 20-day
  horizon — TSFMs 8/10 task wins but gains over random walk small; DM
  significant only for Chronos/AMZN and Moirai/GOOG.
- Moirai LOTSA corpus: 0.10% economic/financial (mantis-foundation-model
  research doc, 2026-07-18). Time-MoE: 413,696 finance points of 309B
  (~0.0001%). LOTSA composition (Woo et al. 2024, arXiv:2402.02592): 27.6B
  observations across nine domains — energy, transport, climate, cloud
  operations, web, sales, healthcare, economics/finance, nature; sub-dataset
  contributions capped at 0.001 before renormalisation. Moirai evaluated on
  six unseen sets (Electricity, Solar, Walmart, Weather, Istanbul Traffic,
  Turkey Power).
- TimesFM-3 (Google Research, Aug 31, 2026): 330M params, >1 trillion real +
  synthetic time points, first natively multivariate TSFM (multiple related
  series + past/future covariates), top average rank across GIFT-Eval,
  fev-bench, TIME. Weights under timesfm-non-commercial-license-v1.0
  (research only; commercial route is BigQuery AI.FORECAST). TimesFM 2.5
  (Mar 2026): 200M params, 16,384 context, 400B points, XReg covariates mode.
- Chronos (Ansari et al. 2024, arXiv:2403.07815): 84B observations, ~890K
  series, 28 training datasets; 42-dataset benchmark (15 in-corpus,
  27 out-of-corpus zero-shot). Chronos-2: encoder-only T5 with group
  attention across series in a batch (zero-shot multivariate in-context
  forecasts). Zero-shot traffic-flow study (Sci. Rep. 2026, 16:20472):
  Chronos and Lag-Llama vs deep-learning models — foundation models beat DL
  under normal and disruptive conditions, but Lag-Llama had higher MAE/RMSE
  than DL models on the full dataset. Lag-Llama (Rasul et al. 2023,
  arXiv:2310.08278): 27 datasets, six domains, 7,965 series, ~352M tokens.
- VOLARE realised-volatility study (2026): only Tiny Time Mixers beats
  Log-HAR at every horizon, by 1.3–1.8%; other 8 TSFMs do not beat Log-HAR
  on average.
- FinBERT: Araci (2019); Yang et al. (2020). J. Risk Financial Manag. 2025,
  18, 412 (~1.86M headlines): FinBERT sentiment lacks robust predictive
  power; accuracy near random; VIX implied sentiment explains ~45–50% of
  return variation. Lopez-Lira & Tang (2023): ChatGPT headline sentiment
  predicts next-day returns.
- FinGPT (AI4Finance Foundation): sentiment F1 up to 87.62%, headline
  classification 95.50%, stock-movement prediction 45–53%. BloombergGPT:
  50B params, ~$3M training, proprietary, internal-only.
- HAR: Corsi (2009). Audrino et al. (2024, 1,455 stocks): HAR beats ML with
  proper fitting. Kilic (2026, Fed FEDS 2025-061r1): ML does not
  systematically beat the econometric set. Oct 2026 horse race (25
  instruments, 2013–2026): ridge on extended set best single forecaster
  (QLIKE ratio 0.70 vs HAR).
- LiMT (2026 preprint, arXiv): multi-task return/volume/volatility with
  MoE + cross-task gating; CSI300 backtest Sharpe 1.22 → 1.86.
- Jegadeesh & Titman (1993) momentum; Moskowitz, Ooi & Pedersen (2012)
  time-series momentum; Frazzini & Pedersen (2014) BAB; Ang et al. (2006)
  idiosyncratic volatility; Bernard & Thomas (PEAD); Asness, Frazzini &
  Pedersen (2019) quality; Hou, Xue & Zhang q-factor (profitability +
  investment); Tetlock (2007) pessimism.
