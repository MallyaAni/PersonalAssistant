# Test #134 registration — ATR/sigma/beta-normalized VWAP extension (2026-12-19, before running)

Ani correction: raw % extension is not comparable across stocks; beta,
gap size and volatility differ. Re-run A/G/H/O/B/C/F with normalized
extension. No live change; adoption is Ani's. Bars unchanged from #131
(forward n>=30/scenario, mean>0 after costs, win>=55%, worst decile no
worse than holding, system-first >=80%). In-sample = shadow hypotheses.

Universe: pooled expanded = union of 65 board tickers (grades.json) and
120 earnings-log tickers (earnings_dates.json), plus QQQ benchmark.
Board-only results also reported where grade/basket definitions apply.
Yahoo 5m/60d regular session + daily 1y. Grades = lookahead proxy,
labeled. Ceiling/support = prior-20 close high/low proxy.

Normalization per event (all point-in-time, prior close):
- ext_pct = price/VWAP - 1 (raw, as before).
- ATR14% = mean true range of prior 14 sessions / prior close.
  ext_atr = ext_pct / ATR14%.
- sigma_day = stdev of prior 20 daily log returns.
  ext_sigma = ext_pct / sigma_day.
- realized intraday vol RV = mean over prior up-to-20 intraday sessions
  of sqrt(sum of squared 5m log returns). ext_rv = ext_pct / RV.
- beta = OLS slope of ticker daily returns on QQQ daily returns, prior
  60 sessions (min 40). beta_adj_ext = ext_pct - beta * QQQ ext_pct at
  same clock time. Beta-adjusted outcome = hold_fwd - beta*QQQ_fwd
  (trim benefit = -12.5% sleeve of that; buy = that minus 0.10% cost).
- gap_atr = (open/prior close - 1) / ATR14%.

Pre-registered thresholds: 0.5 / 1.0 / 1.5 / 2.0 ATR (and same for
sigma/RV bins). Bins: <0.5, 0.5-1, 1-1.5, 1.5-2, >=2 (signed where
flush/gap). Raw-% comparison bins: <1, 1-2, 2-3, >=3 (signed mirror).
Trigger variants (first bar meeting, per ticker-day):
- A_atr{T}: ext_atr>=T and price>=0.98*prior20 high, trim. T in set.
  Compare A_raw3 (ext>=3%, same ceiling rule, test131 definition).
- B_atr{T}: flush ext_atr<=-T, then reclaim VWAP then 9EMA, higher low,
  basket ext>=0 where basket exists (board A/A+ only, as #131); pooled
  B_all_atr{T} drops grade/basket gates. Compare B_raw2 (flush<=-2%).
- C: board B-grade lagger definition as #131, bucketed by ext_atr/
  ext_sigma/beta_adj_ext at trigger; pooled C_all: ret20 < QQQ ret20
  (lagger vs market), break prior-day high, ext>0, pace>1.2, QQQ day
  ret>0 at trigger. Bucketed same way.
- F_atr{T}: gap_atr<=-T then reclaim open+VWAP, buy. Compare F_raw1
  (gap<=-1%). Also F* near-20d-low slice from #131 slices, normalized.
- G/H/O: #131 definitions unchanged; events bucketed by ext_atr,
  ext_sigma, beta_adj_ext, raw ext bins, and trend (prior close vs
  9/21EMA: UP/DOWN/MIXED as #132).

Downtrend-trim mechanism (pre-registered diagnostics, trim scenarios
A/G/H/O, UP vs DOWN): prior ret5/ret20, distance to prior-20 low
support in % and ATR units, distance to ceiling, ext_atr at trigger,
gap_atr, bounce rate = share with hold_fwd +1/+5 > 0, mean hold_fwd,
mean max bounce (highest daily high next 5 sessions / trigger price-1),
mean max drawdown (lowest daily low next 5 / trigger -1). Question:
is downtrend trim failure because price already fell / sits near support
(selling into bounce zone) vs uptrend trim selling into strength far
from support?

Outcomes +1/+5 session close from trigger price; trim benefit on 12.5%
sleeve, buys net 0.10%. Report n/mean/median/win/worst-decile, raw and
beta-adjusted, pooled and board-only. Date-clustered n overstates
independence; one regime window. No threshold tuning beyond the
pre-registered set; best cell in-sample is a shadow hypothesis only.

## Continuation-risk addendum (Ani Dec 19, before running this part)
After a trim trigger (A_raw3, A_atr0.5, G, H, O-not-reclaimed), per
ext_atr bucket (<0.5, 0.5-1, >=1) and trend: (a) P(price reaches
trigger +1 ATR% / +2 ATR% intraday remainder and within +5 sessions
before first closing back at/below trigger-session VWAP level);
(b) MAE = max adverse excursion for trim sleeve = highest high after
trigger (intraday remainder, +1, +5 sessions) / trigger - 1, mean/
median/p90; MFE favorable = lowest low similarly. (c) Staged trim
(half sleeve at trigger, half at +0.5 ATR further extension or +1
session close, whichever first; if neither, half at +5 close) vs
all-at-once (full sleeve at trigger), scored as benefit vs holding
to +5 close on 12.5% sleeve, costs 0.05% per leg. (d) Re-entry rule
candidates, pre-registered: rebuy trimmed sleeve on first close back
below trigger VWAP level within 5 sessions; or on -0.5 ATR pullback
from trigger price; score vs never re-entering (hold proceeds cash)
to +5/+10 close. IREN Dec 18 as worked example only, not evidence.

## Trim+rebuy-on-compression addendum (Ani Dec 19, before running)
Sequence: trim sleeve (12.5%) at A trigger (A_raw3 and A_atr0.5, near
ceiling). Rebuy sleeve intraday same session when VWAP gap compresses:
ext falls to <=50% of trigger ext (variant: ext<=+0.5% absolute; variant
ext_atr<=0.25) WHILE price holds >= trigger price -0.25 ATR (holding,
not collapsing through VWAP). If no compression-hold by close, variants:
(a) rebuy at close, (b) stay cash to +5. Compare three policies on
sleeve to +1/+5 close: hold-all, trim-hold-cash, trim+rebuy-compression.
Opportunity cost explicit: trim-hold-cash minus hold-all; rebuy minus
trim-hold-cash; rebuy minus hold-all. Costs 0.05% per leg. Split trend
UP/DOWN, basket day up/down at trigger (board peers; pooled QQQ day),
ext_atr bucket. Also score missed-run rate: P(close>trigger and no
rebuy fired). Dec 18 IREN worked example only.
