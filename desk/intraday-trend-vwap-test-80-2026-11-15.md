# Test #80 — Touch hold-through conditioned on TREND × VWAP extension (BACKTEST)

**Registered 2026-11-15 before running**, at Ani's explicit direction ("you can get the data from all sessions too. You don't have to wait"). **This is a backtest verdict**: the hypothesis was formed partly from this era's tape (IREN's decline), so a supportive result here is weaker evidence than #79's forward-only design would give. #79 continues forward, untouched.

## The question

#77 (time-of-day), #78 (VWAP side) and #79 (VWAP extension, forward) never used **trend** as a variable. Ani's claim: in a downtrend, a bounce that stretches away from VWAP gets sold — counter-trend touches that arrive **extended** from VWAP should fail to hold into the close more often, because price tends to continue in the direction of the trend relative to VWAP.

## Design (as registered)

- **Events**: #78's saved 512 touches (byte-for-byte #77/#78/#79 definitions), 12 names × 60 sessions, 2026-08-21 → 2026-11-13. Reconciliation: 512 touches, unconditional hold **55.08%** vs #77's 55.1% ✓.
- **Trend (primary, point-in-time)**: from daily bars up to the prior session only — UP iff prior close > prior 21 EMA and that EMA is above its value 5 sessions earlier; DOWN iff mirror; else FLAT. EMA is #78's series (SMA-21 seed, k = 2/22).
- **Extension arm**: exactly #79's — up touch EXTENDED iff level > VWAP at the touch bar; down touch EXTENDED iff level < VWAP; else UN-EXTENDED.
- **Claim cell**: COUNTER-TREND (up touch in DOWN trend, or down touch in UP trend) + EXTENDED — the IREN-bounce case.
- **Bars**: SUPPORTED iff (i) claim cell holds ≥ 10pp below with-trend (all extensions), n ≥ 40 claim / n ≥ 100 with-trend, AND (ii) claim cell holds less than counter-trend + un-extended.

## Verification (passed before the verdict was read)

- 6 events hand-checked end-to-end via an independent code path (fresh daily pulls, separately implemented EMA, arm recomputed numerically from level vs VWAP, hold recomputed from the close): **all six agree on every field** — trend label, prior session, prior close, both EMA values, arm, hold flag. (`-verify.py`, `-verify-output.txt`.)
- Sanity: IREN sessions in Nov 2026 label DOWN (e.g. 2026-11-03 event: prior close 22.02 vs EMA 29.79, EMA falling); MU and NVDA in Sep 2026 label UP. Per-symbol month-by-month label counts are in `-verify.txt` and match the known tape.

## Results

| Cell | n | Hold-through |
|---|---|---|
| **Claim: counter-trend + extended** | **201** | **48.3%** |
| With-trend (all extensions) | 167 | 61.1% |
| Counter-trend + un-extended | 40 | 80.0% |
| Counter-trend (all) | 241 | 53.5% |
| With-trend + extended | 116 | 54.3% |
| With-trend + un-extended | 51 | 76.5% |
| FLAT trend (all) | 104 | 49.0% |
| #77 unconditional baseline | 512 | 55.1% |

- **Leg (i):** 61.1% − 48.3% = **12.8pp ≥ 10pp** ✓; floors met (claim n = 201 ≥ 40; with-trend n = 167 ≥ 100) ✓.
- **Leg (ii):** 48.3% < 80.0% ✓.
- Claim cell vs baseline: 48.3% vs 55.1% (−6.8pp).
- **Plain trend split** (extension ignored): with-trend 61.1% vs counter-trend 53.5% — a 7.5pp gap; trend alone separates less than trend × extension.
- The claim cell's core: **DOWN-trend up-touches extended (the pure bounce-into-a-level case): n = 121, hold 43.8%** — the largest and weakest cell in the grid. The other counter arm, UP-trend down-touches extended: n = 80, 55.0%.
- Full grid (trend × direction × extension): UP↑ext 36/61.1%, UP↑unext 13/69.2%, UP↓ext 80/55.0%, UP↓unext 17/70.6%, DOWN↑ext 121/43.8%, DOWN↑unext 23/87.0%, DOWN↓ext 80/51.3%, DOWN↓unext 38/79.0%, FLAT↑ext 49/38.8%, FLAT↑unext 7/71.4%, FLAT↓ext 39/46.2%, FLAT↓unext 9/100%.
- Extension separates hold rates inside **every** trend class (with 54.3 vs 76.5; counter 48.3 vs 80.0; FLAT ≈42 vs ≈85 pooled) — consistent with #79's hypothesis, but on the same window that generated it, so it is not independent evidence for #79. #80's genuinely new variable is the trend conditioning, and Ani's specific cell (counter-trend + extended) is where the weakness concentrates.
- **Secondary (descriptive only)**: intraday VWAP trend at the touch — overall: rising 39.1% (n = 115), falling 51.8% (112), flat 62.8% (285). Inside the claim cell: rising 35.7% (70), falling 61.5% (39), flat 52.2% (92). Claim-cell touches printed while VWAP was still rising into the touch (the bounce still climbing) held worst. No verdict weight.

## Verdict

**SUPPORTED (backtest)** — both registered legs pass with the n floors met. On this window, Ani's claim is right: counter-trend touches stretched from VWAP held only 48.3% of the time, 12.8pp below with-trend touches, and far below counter-trend touches that arrived un-extended (80.0%).

## Caveats

- **Backtest on the hypothesis-generating era.** The window contains the IREN decline that prompted the claim; treat this as the claim surviving its first honest test, not as proof. #79's forward sample remains the clean arbiter for the extension leg.
- **Cell composition**: the claim cell pools both counter directions and is dominated by DOWN-trend up-touches (121 of 201) — appropriate, since that is Ani's stated case, but the UP-trend down-touch arm alone (55.0%) is less weak.
- **Counter-trend un-extended n = 40** is modest; leg (ii)'s comparison rests on it (80.0% on 40 touches).
- **Data vintage** (from #78's re-verification): Yahoo 15m opening bars are unstable across pulls; point estimates carry ±0.3pp. The 12.8pp gap is far outside that noise; the event set here is #78's saved canonical set, not a re-fetch.
- Study only — no alert, hook, dashboard, or live rule changes under this registration.

## Files

- `intraday-trend-vwap-test-80-2026-11-15.py` — main script
- `intraday-trend-vwap-test-80-2026-11-15-events.csv` — 512 touches with trend/arm fields
- `intraday-trend-vwap-test-80-2026-11-15-results.json` — cells + verdict
- `intraday-trend-vwap-test-80-2026-11-15-verify.py` / `-verify-output.txt` — independent hand-checks
- `intraday-trend-vwap-test-80-2026-11-15-verify.txt` — trend-label sanity dump
