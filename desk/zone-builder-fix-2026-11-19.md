# Zone Builder Fix — 2026-11-19

**Scope:** `files/h3-paper-trading/build_zones_trendlines.py` + regenerated `files/zones_trendlines.json` only. No cron bodies, hooks, or plan files were touched. The JSON was **not** hand-edited — everything below is what the construction produces.

Three defects were confirmed in the pre-fix file (generated 2026-11-19T12:41Z, data as of 2026-11-18): (1) zones existed on the daily timeframe only; (2) IREN `pivots_week` was byte-identical to `pivots_day` (P 15.51 both) — the code aggregated the *current partial* week and `floor_pivots` reads only the last bar, so it silently duplicated the daily pivots; (3) IREN daily `support_zones` was empty while the operative decision zone [14.95–16.09, 6 touches] lived only in the Nov 18 audit / week plan.

---

## 1. What changed in the code

**Weekly + monthly zones (new).** The zone construction was factored into `build_zones(bars, last_close)` (fractal 5-bar swing pivots → extremes clustered within 0.5 × that timeframe's ATR(14) → nearest 3 support below / 3 resistance above the last close, plus inside zones) and is now run on three timeframes per ticker. The daily call is the unchanged 1y construction. Weekly and monthly bars come from `resample_bars()` (ISO week / calendar month; open = first, high = max, low = min, close = last, date = the period's last trading day) applied to the ticker's **full available daily history**. Results are stored additively as `zones_weekly` / `zones_monthly`, each `{support, resistance, inside}` with zone entries in the same `{lo, hi, touches, last_touch}` shape. All pre-existing fields keep their names, shapes, and semantics.

**History-fetch trap found and avoided.** Yahoo's `range=max&interval=1d` silently returns **weekly** bars (verified tonight: IREN `range=max` = 263 bars at 7-day spacing vs 1,254 true daily bars over 5y). The long-history fetch (`fetch_bars_long`) therefore uses `period1=0&period2=<now>&interval=1d`, which returns true daily bars back to listing (IREN: 1,257 bars, 2021-11-17 → today). If that fetch fails, the builder falls back to the 1y bars for the resamples.

**`pivots_week` fixed.** New `last_completed_week_pivots()`: groups bars by ISO week, takes the most recent week **strictly before** the week containing the last bar, aggregates it as one bar (high = week high, low = week low, close = that week's last close, date = its last trading day), and computes classic floor pivots from it. The docstring and the JSON `source` string now state this.

## 2. Verification

**IREN `pivots_week` hand-check (passes).** Independent hand aggregation of the last completed week, Nov 9–13, 2026: H 22.31, L 17.39, C 18.17 → P = (22.31 + 17.39 + 18.17)/3 = **19.29**, R1 21.19, S1 16.27, R2 24.21, S2 14.37, date 2026-11-13. The builder's stored value matches exactly, and differs from `pivots_day` (P 15.08, from the Nov 19 bar). Across the universe, `pivots_week` ≠ `pivots_day` for **95/95** tickers (QQQ: week P 679.16 vs day P 655.28).

**Regenerated JSON (passes).** Valid JSON, 95 tickers — the same ticker set as the previous file (none lost, none gained). Per-ticker key sets are identical to before except exactly two added keys, `zones_weekly` and `zones_monthly`. Every zone entry on every timeframe has exactly `{lo, hi, touches, last_touch}`; every pivots object has exactly `{p, r1, s1, r2, s2, date}`. Weekly zones are non-empty for 95/95 tickers, monthly for 94/95. Values in pre-existing fields moved only as expected from one new session of data (zones forming/expiring, trendline statuses updating).

**IREN zones per timeframe** (regenerated file, as of 2026-11-19, close $14.41):

| Timeframe | Support | Resistance | Inside |
|---|---|---|---|
| Daily (1y) | **none** | 28.88–28.88 (1 touch, 2026-10-28); 42.24–43.72 (3, 2026-08-04); 45.35–45.54 (2, 2026-07-09) | — |
| Weekly (full history) | 6.03–8.55 (2, 2024-08-09); 1.02–5.12 (7, 2025-04-11) | **15.75–17.97 (3, 2024-12-06)**; 49.37–49.37 (1, 2026-09-25); 63.59–63.59 (1, 2026-01-30) | — |
| Monthly (full history) | 1.02–5.12 (3, 2025-04-30) | 70.71–76.87 (2, 2026-06-30) | **9.69–15.92 (2, 2024-12-31)** — price sits inside this monthly zone |

## 3. Reconciliation with the audit zone [14.95–16.09, 6 touches]

**The construction DOES reproduce the audit zone exactly — on full-history daily bars.** A diagnostic run of the same swing/cluster method over IREN's full daily history (1,257 bars; diagnostic only, not stored) produces the cluster **[14.95–16.09], 6 touches, last touch 2024-12-06** — identical lo, hi, and touch count to the Nov 18 audit / zones-validation (2026-11-09) figure. Because price has now closed below it ($14.41), that cluster screens as the nearest *resistance* in the diagnostic. Cross-check in the other direction: the new weekly construction reproduces the Nov 9 validation study's weekly zone **[15.75–17.97], 3 touches** exactly, which validates the resampling implementation against the earlier independent study.

**Remaining mismatch (flagged, not forced):** the stored daily fields still use the 1y window (kept as-is per the fix's scope), so [14.95–16.09] does **not** appear in the stored daily lists — daily support is still empty and the first stored daily resistance is 28.88–28.88 (1 touch). The stored weekly timeframe produces a *different, wider* overhead cluster ([15.75–17.97], 3 touches), and the monthly timeframe places price inside [9.69–15.92] (2 touches). Bringing the audit zone into the stored daily fields would require extending the daily window to full history — a method decision beyond this fix. Nothing was hand-edited to force it in.

## 4. The next downside zone below $14.95 — the direct answer

**There is no provenanced zone at $14–$14.18 on any timeframe.** $14.18 is only the Nov 18 bar's rolling daily pivot S2 (the regenerated file's Nov 19 S2 is $12.60) — a computed pivot, not a zone. What the construction actually produces below the broken [14.95–16.09] zone:

- **Full-history daily (the construction that reproduces the audit zone):** next support is **[11.21–13.56], 5 touches, last touch 2024-06-28**. (The unfiltered cluster list also holds a single-touch extreme at 14.72, last touch 2025-08-01 — one touch, and above the current close, so it screens as overhead, not support.)
- **Stored weekly:** nothing between price and **[6.03–8.55], 2 touches**.
- **Stored monthly:** price is inside **[9.69–15.92], 2 touches**; the next monthly support below it is [1.02–5.12], 3 touches.

So on the construction that matches the audit, the real next provenanced downside zone is **[11.21–13.56] (5 touches)** — nothing provenanced exists between $13.56 and the broken zone.

## 5. Remaining gaps

- **SNDK is absent from the regenerated file** — because Yahoo currently returns only **3 bars** for SNDK on every range (Nov 17–19 only), apparently while it rebuilds the series around the 8-for-1 split effective after today's close; the builder requires ≥60 daily bars. SNDK was already absent from the previous zones file, so no consumer lost it in this regeneration, and the old code would fail identically. It should restore automatically on a later builder run once Yahoo serves a full series again — worth confirming on the next scheduled refresh.
- **Stored daily window is still 1y** (see §3): the audit's full-history zone is reproducible but not yet in the stored daily fields. Extending the daily window is a method decision for Ani.
- Zone `last_touch` dates on resampled timeframes are the period's last trading day (e.g. the weekly zone's 2024-12-06 vs the Nov 9 study's 2024-12-02 for the same cluster) — a dating convention, not a discrepancy in lo/hi/touches.
