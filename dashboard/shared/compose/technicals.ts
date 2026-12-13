// Technicals/math, shared verbatim. Artifact refresh and desk snapshot
// builder compute the same fields from the same bars.
import { emaSeries } from "./math";
import type { Bar } from "./snapshot";

// Math helpers
// ---------------------------------------------------------------------------
export function lastOf(series: (number | null)[]): number | null {
  for (let i = series.length - 1; i >= 0; i--) if (series[i] != null) return series[i]!;
  return null;
}
export function sma(vals: number[]): number {
  return vals.reduce((a, b) => a + b, 0) / Math.max(1, vals.length);
}
export function smaSeries(closes: number[], period: number): (number | null)[] {
  const out: (number | null)[] = new Array(closes.length).fill(null);
  if (closes.length < period) return out;
  let sum = 0;
  for (let i = 0; i < closes.length; i++) {
    sum += closes[i]!;
    if (i >= period) sum -= closes[i - period]!;
    if (i >= period - 1) out[i] = sum / period;
  }
  return out;
}
// Wilder ADX(14) — trend strength only (no direction). Used for the
// Bollinger mean-reversion gate: bands are a range tool, not a downtrend
// tool (Fang, Jacobsen & Qin 2017).
export function adxSeries(points: Bar[], period = 14): (number | null)[] {
  const out: (number | null)[] = new Array(points.length).fill(null);
  const n = points.length;
  if (n < period * 2 + 1) return out;
  const tr: number[] = new Array(n).fill(0);
  const pdm: number[] = new Array(n).fill(0);
  const ndm: number[] = new Array(n).fill(0);
  for (let i = 1; i < n; i++) {
    const h = points[i]!.high;
    const l = points[i]!.low;
    const ph = points[i - 1]!.high;
    const pl = points[i - 1]!.low;
    const pc = points[i - 1]!.close;
    if (h == null || l == null || ph == null || pl == null || pc == null) continue;
    tr[i] = Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc));
    const up = h - ph;
    const dn = pl - l;
    pdm[i] = up > dn && up > 0 ? up : 0;
    ndm[i] = dn > up && dn > 0 ? dn : 0;
  }
  let sTr = 0;
  let sP = 0;
  let sN = 0;
  for (let i = 1; i <= period; i++) {
    sTr += tr[i]!;
    sP += pdm[i]!;
    sN += ndm[i]!;
  }
  const dx: (number | null)[] = new Array(n).fill(null);
  const dxAt = (t: number, p: number, m: number): number | null => {
    if (t <= 0) return null;
    const diP = (p / t) * 100;
    const diN = (m / t) * 100;
    const denom = diP + diN;
    return denom > 0 ? (Math.abs(diP - diN) / denom) * 100 : 0;
  };
  dx[period] = dxAt(sTr, sP, sN);
  for (let i = period + 1; i < n; i++) {
    sTr = sTr - sTr / period + tr[i]!;
    sP = sP - sP / period + pdm[i]!;
    sN = sN - sN / period + ndm[i]!;
    dx[i] = dxAt(sTr, sP, sN);
  }
  const firstDx: number[] = [];
  for (let i = period; i < n && firstDx.length < period; i++) if (dx[i] != null) firstDx.push(dx[i]!);
  if (firstDx.length < period) return out;
  let adx = sma(firstDx);
  const firstIdx = period + period - 1;
  if (firstIdx < n) out[firstIdx] = adx;
  for (let i = firstIdx + 1; i < n; i++) {
    if (dx[i] == null) {
      out[i] = out[i - 1] ?? null;
      continue;
    }
    adx = (adx * (period - 1) + dx[i]!) / period;
    out[i] = adx;
  }
  return out;
}
// Annualised realised volatility (%) from the last `window` daily returns.
export function realisedVolPct(closes: number[], window = 20): number | null {
  if (closes.length < window + 1) return null;
  const rets: number[] = [];
  for (let i = closes.length - window; i < closes.length; i++) {
    const a = closes[i - 1]!;
    const b = closes[i]!;
    if (a > 0 && b > 0) rets.push(Math.log(b / a));
  }
  if (rets.length < 5) return null;
  const mean = sma(rets);
  const variance = sma(rets.map((r) => (r - mean) ** 2));
  return Math.sqrt(variance) * Math.sqrt(252) * 100;
}
export function atr(points: Bar[], period = 14): number | null {
  if (points.length < period + 1) return null;
  const trs: number[] = [];
  for (let i = 1; i < points.length; i++) {
    const p = points[i]!;
    const prev = points[i - 1]!;
    if (p.high == null || p.low == null || prev.close == null) continue;
    trs.push(Math.max(p.high - p.low, Math.abs(p.high - prev.close), Math.abs(p.low - prev.close)));
  }
  if (trs.length < period) return null;
  return sma(trs.slice(-period));
}
export function rsi(closes: number[], period = 14): number | null {
  if (closes.length < period + 1) return null;
  let gains = 0;
  let losses = 0;
  const recent = closes.slice(-(period + 1));
  for (let i = 1; i < recent.length; i++) {
    const d = recent[i]! - recent[i - 1]!;
    if (d >= 0) gains += d;
    else losses -= d;
  }
  if (losses === 0) return 100;
  const rs = gains / period / (losses / period);
  return 100 - 100 / (1 + rs);
}
export function bollinger(closes: number[], period = 20): { upper: number; mid: number; lower: number } | null {
  if (closes.length < period) return null;
  const win = closes.slice(-period);
  const mid = sma(win);
  const sd = Math.sqrt(sma(win.map((v) => (v - mid) ** 2)));
  return { upper: mid + 2 * sd, mid, lower: mid - 2 * sd };
}
export function candlePattern(points: Bar[]): string | null {
  const n = points.length;
  if (n < 2) return null;
  const c = points[n - 1]!;
  const p = points[n - 2]!;
  if (c.open == null || c.close == null || c.high == null || c.low == null) return null;
  const range = c.high - c.low;
  if (range <= 0) return null;
  const body = Math.abs(c.close - c.open);
  const upperWick = c.high - Math.max(c.open, c.close);
  const lowerWick = Math.min(c.open, c.close) - c.low;
  if (p.open != null && p.close != null) {
    if (c.close > p.open && c.open < p.close && p.close < p.open) return "Bullish engulfing";
    if (c.close < p.open && c.open > p.close && p.close > p.open) return "Bearish engulfing";
  }
  if (body <= 0.1 * range) return "Doji — indecision";
  if (lowerWick > 2 * body && upperWick < body) return c.close >= c.open ? "Hammer — lower-wick rejection" : "Long lower wick — rejection";
  if (upperWick > 2 * body && lowerWick < body) return "Shooting star — upper-wick rejection";
  if (upperWick > 0.45 * range) return "Long upper wick — rejection at highs";
  if (lowerWick > 0.45 * range) return "Long lower wick — rejection at lows";
  return c.close >= c.open ? "Green body" : "Red body";
}
export function fmt(n: number | null | undefined, digits = 2): string {
  if (n == null || !Number.isFinite(n)) return "—";
  return n.toFixed(digits);
}
export function shortCompanyName(name: string | null | undefined, ticker: string): string {
  if (!name || name.trim() === "" || name.trim().toUpperCase() === ticker.toUpperCase()) return ticker;
  const cleaned = name
    .replace(/,?\s*(Inc\.?|Corp\.?|Corporation|Ltd\.?|PLC|N\.V\.|Company|Group\s+N\.V\.)$/i, "")
    .replace(/,\s*$/, "")
    .trim();
  return cleaned.length > 0 ? cleaned : ticker;
}

// week. Gives every ticker a weekly 9/21 EMA (the refresh used to fetch
// real weekly bars only for IREN/QQQ) for the detail view's weekly EMA
// stats, computed the same way for the whole watchlist.
export function weeklyCloses(points: Bar[]): number[] {
  const byWeek = new Map<string, number>();
  for (const p of points) {
    if (p.close == null) continue;
    const d = new Date(`${p.date}T12:00:00Z`);
    if (Number.isNaN(d.getTime())) continue;
    // ISO-ish week key: year + week number from the week's Monday.
    const monday = new Date(d);
    monday.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
    byWeek.set(monday.toISOString().slice(0, 10), p.close);
  }
  return [...byWeek.values()];
}

// Full weekly OHLCV bars aggregated from daily bars, keyed by the week's
// Monday (matching the provider's native 1w bar dates). With the ~260-bar
// daily window this yields ~52 weekly candles — a full year on the weekly
// view — without an extra fetch per ticker.
export function aggregateWeekly(points: Bar[]): Bar[] {
  const byWeek = new Map<string, Bar[]>();
  for (const p of points) {
    const d = new Date(`${p.date}T12:00:00Z`);
    if (Number.isNaN(d.getTime())) continue;
    const monday = new Date(d);
    monday.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
    const key = monday.toISOString().slice(0, 10);
    const arr = byWeek.get(key) ?? [];
    arr.push(p);
    byWeek.set(key, arr);
  }
  const out: Bar[] = [];
  for (const [key, arr] of byWeek) {
    const first = arr[0]!;
    const last = arr[arr.length - 1]!;
    const highs = arr.map((b) => b.high).filter((v): v is number => v != null);
    const lows = arr.map((b) => b.low).filter((v): v is number => v != null);
    const vols = arr.map((b) => b.volume).filter((v): v is number => v != null);
    out.push({
      date: key,
      open: first.open,
      high: highs.length ? Math.max(...highs) : null,
      low: lows.length ? Math.min(...lows) : null,
      close: last.close,
      volume: vols.length ? vols.reduce((a, b) => a + b, 0) : null,
    });
  }
  return out;
}

// Period-tail repair (2026-12-06, verified live): the stored weekly /
// monthly series come from the same lagging provider history as the
// daily one, so their final, in-progress period bar can carry a close
// a session behind the daily series (IREN's week-of-Nov-30 bar closed
// $16.30 — Dec 3 — while the daily series ended Dec 4 at $14.48, and
// its December monthly bar likewise). Repair the tail from the daily
// points themselves: replace a stale final period bar with the daily
// aggregation of its own period (real OHLCV from the same price data),
// or append the current period when the stored series ends before it.
// Older bars are never touched; the repair recomputes on every serve,
// so it cannot itself go stale.
//
// 2026-12-13 (SNDK/IREN Monthly: December showed only the price dot,
// no candle): the provider's in-progress period bar can arrive
// stamped with the last session's date (2026-12-11, not 2026-12-01)
// and/or with null open/high/low while its close already matches the
// daily close. The old repair kept that bar verbatim in both cases
// (date > period key bailed out; equal close bailed out), and
// CandleShape draws nothing for null OHLC — hence dot, no candle,
// and the December grade marker (keyed 2026-12-01) had no candle
// under it. Fix: normalize every period bar's date to its period
// key (dedupe, last wins), fill missing periods, and ALWAYS rebuild
// the current partial period by aggregating its daily bars.
export function repairPeriodTail(bars: Bar[], points: Bar[], keyOf: (date: string) => string): Bar[] {
  const aggOf = (key: string, pts: Bar[]): Bar => {
    const highs = pts.map((b) => b.high ?? b.close).filter((v): v is number => v != null);
    const lows = pts.map((b) => b.low ?? b.close).filter((v): v is number => v != null);
    const vols = pts.map((b) => b.volume).filter((v): v is number => v != null);
    return {
      date: key,
      open: pts.find((b) => b.open != null)?.open ?? pts[0]!.close,
      high: highs.length ? Math.max(...highs) : null,
      low: lows.length ? Math.min(...lows) : null,
      close: pts[pts.length - 1]!.close,
      volume: vols.length ? vols.reduce((a, b) => a + b, 0) : null,
    };
  };
  // Normalize stamps to period keys; duplicate keys keep the last bar.
  const byKey = new Map<string, Bar>();
  for (const b of [...bars].sort((a, c) => (a.date < c.date ? -1 : 1))) {
    const k = keyOf(b.date);
    byKey.set(k, { ...b, date: k });
  }
  bars = [...byKey.values()].sort((a, b) => (a.date < b.date ? -1 : 1));
  if (points.length === 0) return bars;
  // Fill any period the daily series covers but the period series
  // lacks (monthly grade markers sat in months with no monthly
  // candle) by aggregating that period's real daily bars.
  {
    const have = new Set(bars.map((b) => b.date));
    const byPeriod = new Map<string, Bar[]>();
    for (const pt of points) {
      if (pt.close == null) continue;
      const k = keyOf(pt.date);
      if (!have.has(k)) byPeriod.set(k, [...(byPeriod.get(k) ?? []), pt]);
    }
    if (byPeriod.size > 0) {
      bars = [...bars, ...[...byPeriod].map(([k, pts]) => aggOf(k, pts))].sort((a, b) => (a.date < b.date ? -1 : 1));
    }
  }
  const daily = points.filter((p) => p.close != null);
  if (daily.length === 0) return bars;
  const currentKey = keyOf(daily[daily.length - 1]!.date);
  // A period bar past the daily series' current period means the
  // daily series lags the period series; nothing honest to rebuild.
  if (bars.length > 0 && bars[bars.length - 1]!.date > currentKey) return bars;
  const inPeriod = daily.filter((p) => keyOf(p.date) === currentKey);
  if (inPeriod.length === 0) return bars;
  const agg = aggOf(currentKey, inPeriod);
  if (bars.length > 0 && bars[bars.length - 1]!.date === currentKey) {
    return [...bars.slice(0, -1), agg];
  }
  return [...bars, agg];
}

// ---------------------------------------------------------------------------
// Support/resistance zones + trendlines — computed from the ticker's own
// stored daily bars with EXACTLY the method of the live system's
// build_zones_trendlines.py (zones_trendlines.json feeds the watchlist
// alerts and the daily notes), so the chart shows the same zones and
// trendlines the alerts fire on. Ani's doctrine (2026-11-09): entries come
// from zones and trendlines; EMAs are lagging context only.
// Method: fractal swing pivots (5 bars each side) on daily highs/lows;
// swing extremes clustered into bands within 0.5 × ATR(14) (touch counts
// kept); the nearest band above the last close is the resistance zone,
// the nearest below it the support zone. Trendlines run through the last
// two MAJOR swing points (>= 20 sessions apart): descending through swing
// highs when the second is lower, ascending through swing lows when the
// second is higher — stored as two (date, price) anchors + a per-calendar-
// day slope so the client can evaluate the line at any bar date and extend
// it across the visible window. Each line also carries `broken` +
// `breakDate`: a descending line is broken once a daily close above it
// occurs after its second anchor, an ascending line once a daily close
// below it occurs after its second anchor (breakDate = that session).
// The broken flag drives the buy-candidate trigger (a confirmed break
// is the entry event); since the 2026-12-06 declutter the CHART draws
// active lines only, per the rebuilt nightly chart standard.

// --- Snapshot technical composition (one code path) ---
// Exactly the refreshDashboard computation: EMAs/BB/ATR/RSI/SMA200/
// ADX/realised vol/returns/distances/vol ratio/candle/swings/score/
// bullSignals/closes from the bar series + current price. ret3y is
// QQQ-only from weekly closes (156-week lookback), as in the artifact.
export interface Technicals {
  ema9: number | null; ema21: number | null; ema50: number | null;
  ema9w: number | null; ema21w: number | null;
  bbUpper: number | null; bbMid: number | null; bbLower: number | null;
  atr14: number | null; rsi14: number | null; sma200: number | null;
  ret12m: number | null; ret3y: number | null; adx14: number | null;
  realisedVol: number | null; ret5d: number | null; ret1m: number | null;
  dist9: number | null; dist21: number | null; volRatio: number | null;
  candle: string | null; swingHigh20: number | null; swingLow20: number | null;
  score: number; bullSignals: number; closes: number[];
}
export function buildTechnicals(ticker: string, points: Bar[], price: number, weeklyPoints?: { date: string; close: number }[]): Technicals {
  const closes = points.map((p) => p.close!).filter((c) => c != null);
  const e9 = lastOf(emaSeries(closes, 9));
  const e21 = lastOf(emaSeries(closes, 21));
  const e50 = lastOf(emaSeries(closes, 50));
  const bb = bollinger(closes);
  const derivedWeekly = weeklyCloses(points);
  let ema9w: number | null = lastOf(emaSeries(derivedWeekly, 9));
  let ema21w: number | null = lastOf(emaSeries(derivedWeekly, 21));
  if (weeklyPoints && weeklyPoints.length > 0) {
    const wcloses = weeklyPoints.map((p) => p.close);
    ema9w = lastOf(emaSeries(wcloses, 9)) ?? ema9w;
    ema21w = lastOf(emaSeries(wcloses, 21)) ?? ema21w;
  }
  const ret3y =
    ticker === "QQQ" && weeklyPoints && weeklyPoints.length > 156 && weeklyPoints[weeklyPoints.length - 157]!.close > 0
      ? ((weeklyPoints[weeklyPoints.length - 1]!.close - weeklyPoints[weeklyPoints.length - 157]!.close) / weeklyPoints[weeklyPoints.length - 157]!.close) * 100
      : null;
  const last20 = points.slice(-20);
  const swingHigh20 = last20.length ? Math.max(...last20.map((p) => p.high ?? -Infinity)) : null;
  const swingLow20 = last20.length ? Math.min(...last20.map((p) => p.low ?? Infinity)) : null;
  let bullSignals = 0;
  if (e9 != null && price > e9) bullSignals++;
  if (e21 != null && price > e21) bullSignals++;
  if (e9 != null && e21 != null && e9 > e21) bullSignals++;
  const ret5d = closes.length >= 6 ? ((closes[closes.length - 1]! - closes[closes.length - 6]!) / closes[closes.length - 6]!) * 100 : null;
  if ((ret5d ?? 0) > 0) bullSignals++;
  const vols = points.slice(-21, -1).map((p) => p.volume).filter((v): v is number => v != null);
  const lastVol = points[points.length - 1]?.volume ?? null;
  const volRatio = vols.length && lastVol != null ? lastVol / sma(vols) : null;
  if ((volRatio ?? 0) > 1.2) bullSignals++;
  let score = 0;
  const d9 = e9 != null ? ((price - e9) / e9) * 100 : null;
  const d21 = e21 != null ? ((price - e21) / e21) * 100 : null;
  if (d9 != null) score += d9 >= 0 ? 3 : Math.max(0, 3 - Math.abs(d9) / 2);
  if (d21 != null) score += d21 >= 0 ? 2 : Math.max(0, 2 - Math.abs(d21) / 3);
  if (e9 != null && e21 != null && e9 > e21) score += 1;
  if ((ret5d ?? 0) > 0) score += 1;
  if ((volRatio ?? 0) > 1.2) score += 1;
  return {
    ema9: e9, ema21: e21, ema50: e50, ema9w, ema21w,
    bbUpper: bb?.upper ?? null, bbMid: bb?.mid ?? null, bbLower: bb?.lower ?? null,
    atr14: atr(points), rsi14: rsi(closes), sma200: lastOf(smaSeries(closes, 200)),
    ret12m: closes.length > 252 && closes[closes.length - 253]! > 0 ? ((closes[closes.length - 1]! - closes[closes.length - 253]!) / closes[closes.length - 253]!) * 100 : null,
    ret3y, adx14: lastOf(adxSeries(points)), realisedVol: realisedVolPct(closes),
    ret5d,
    ret1m: closes.length >= 22 ? ((closes[closes.length - 1]! - closes[closes.length - 22]!) / closes[closes.length - 22]!) * 100 : null,
    dist9: d9, dist21: d21, volRatio, candle: candlePattern(points),
    swingHigh20: swingHigh20 != null && Number.isFinite(swingHigh20) ? swingHigh20 : null,
    swingLow20: swingLow20 != null && Number.isFinite(swingLow20) ? swingLow20 : null,
    score: Math.round(score * 10) / 10, bullSignals, closes: closes.slice(-30),
  };
}

// Beta vs a benchmark from aligned daily closes (desk builder fallback
// when the quote source carries no beta; method: OLS slope of daily
// simple returns over the aligned window, min 60 observations).
export function betaVsBenchmark(points: Bar[], bench: Bar[], window = 252): number | null {
  const benchByDate = new Map(bench.filter((b) => b.close != null).map((b) => [b.date, b.close!]));
  const pairs: [number, number][] = [];
  for (const p of points) {
    if (p.close == null) continue;
    const b = benchByDate.get(p.date);
    if (b != null) pairs.push([p.close, b]);
  }
  const win = pairs.slice(-(window + 1));
  if (win.length < 61) return null;
  const xs: number[] = []; const ys: number[] = [];
  for (let i = 1; i < win.length; i++) {
    xs.push(win[i]![1] / win[i - 1]![1] - 1);
    ys.push(win[i]![0] / win[i - 1]![0] - 1);
  }
  const mx = sma(xs); const my = sma(ys);
  let cov = 0; let varx = 0;
  for (let i = 0; i < xs.length; i++) { cov += (xs[i]! - mx) * (ys[i]! - my); varx += (xs[i]! - mx) ** 2; }
  return varx > 0 ? Math.round((cov / varx) * 100) / 100 : null;
}
