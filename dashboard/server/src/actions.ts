// Stock Dashboard actions.
//
// Data path (per DATA-PLAN.md):
// - refreshDashboard fetches live quotes + daily OHLCV history for the whole
//   watchlist via ctx.tool.finance_ticker, computes technicals server-side
//   (9/21/50 EMAs, Bollinger Bands, ATR, RSI, candle structure, setup score),
//   refreshes sourced catalysts / earnings via web search, and upserts one
//   snapshot row per ticker. For tickers with H3 grade markers it also
//   stores deep weekly + monthly bars so every grade marker has a chart
//   bar to sit on.
// - getDashboard serves the cached snapshots instantly (Friday-close data
//   on a weekend open), plus market mood, the catalyst guard state, the
//   QQQ-gated IREN scenarios and the H3 grades snapshot — all computed
//   from the cached rows so level edits re-derive instantly without a
//   refetch.
// - refreshPrices is the live-poll path: while the dashboard is open
//   during market or extended hours (pre-market / after-hours /
//   overnight) the client calls it about every 90 seconds and
//   it updates the quote fields (price, day change, day high/low,
//   as-of) in the stored snapshots, maintains the separate
//   extended-hours price line (snapshot ext* fields — display only,
//   never a decision input; see the extended-hours block above
//   fetchYahooExtended), AND recomputes the price-driven
//   valuation multiples from the live price over the stored
//   fundamentals (applyLiveValuation / liveValuationPatch), so the
//   sector medians and CHEAP/RICH verdicts move with prices. Grades,
//   the paper trade, the guard, risk and holdings are never touched
//   by it; the fundamentals themselves change only at the full
//   refresh.
// - Quote source: ctx.tool.finance_ticker is primary; when its resolver
//   misses a symbol (the 2026-11-09 outage: QQQ, MU, SPY, NVDA, MSFT,
//   ORCL, NBIS, VIXY, JPM, COST, LIN) the Yahoo Finance chart API
//   (fetchYahoo below) supplies the quote and history instead. Both
//   refresh paths use the same primary → fallback chain, and a ticker
//   is reported failed only when both sources miss.
// - getTickerDetail returns one ticker's chart payload: candles with
//   per-bar EMAs on daily / weekly / monthly bars, its own levels (the
//   user's saved levels for IREN/QQQ; calculated pivot / support /
//   resistance from its own price data for every other ticker), the H3
//   grade markers resolved by date onto each series, the support /
//   resistance zones + trendlines computed from its daily bars with the
//   live system's zones_trendlines method, and a NEXT if-then actionable
//   box. Ideas are proposed leans only — never buy/sell calls; the final
//   decision is always Ani's.
// - The board carries ONLY the live strategy (H3 grades + paper trade +
//   holdings). The superseded 9/21 reclaim system — signal arrows,
//   per-ticker backtests, the Strategy panel, Best Buy / Best Sell ideas,
//   the rotation read — was removed entirely on 2026-11-08 at Ani's
//   direction, server payloads included.

import { defineAction, z, type ActionsModule, type Ctx } from "@hatch/space-sdk";
import { asc, eq } from "drizzle-orm";
import { privileged } from "@space/privileged";
import * as schema from "./schema";

// ---------------------------------------------------------------------------
// Watchlist universe (user's tiers; AVAV excluded per her instruction; no
// crypto). VIX index is not fetchable (see DATA-PLAN) — VIXY is the labelled
// volatility proxy; her VIX level lives in settings as a reference.
// ---------------------------------------------------------------------------
const TIERS: { tier: number; label: string; tickers: string[] }[] = [
  { tier: 1, label: "Holdings & context", tickers: ["IREN", "QQQ"] },
  { tier: 2, label: "Neoclouds", tickers: ["CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"] },
  {
    tier: 3,
    label: "Big tech · AI · semis · memory",
    tickers: ["NVDA", "MSFT", "GOOGL", "META", "AMD", "AVGO", "ORCL", "PLTR", "MU", "WDC", "STX", "SNDK", "TSM", "ASML", "LRCX", "AMAT", "KLAC", "SNPS", "CDNS", "ARM", "AAPL", "ETN", "CRDO", "COHR", "ANET", "CLS"],
  },
  { tier: 4, label: "Macro", tickers: ["SPY", "VIXY"] },
  {
    tier: 5,
    label: "Defensive / safe plays",
    tickers: ["SCHD", "XOM", "CVX", "COP", "EOG", "SLB", "XLE", "JNJ", "UNH", "LLY", "PG", "KO", "WMT", "COST", "HD", "JPM", "GE", "CAT", "NEE", "LIN"],
  },
];
const ALL_TICKERS = TIERS.flatMap((t) => t.tickers);
const TIER_OF = new Map(ALL_TICKERS.map((tk) => [tk, TIERS.find((t) => t.tickers.includes(tk))!.tier]));

// ---------------------------------------------------------------------------
// Schemas
// ---------------------------------------------------------------------------
// A saved level is a single price — or, when `priceHi` is present, a
// ZONE: `price` is the zone's low edge (for a support zone, the
// decision trigger — a close below it breaks the zone; a close inside
// it is tested, not broken) and `priceHi` its high edge. Ani's level
// doctrine (2026-11-18, from the level audit): every decision level
// is a zone with stated provenance (swing extremes + touches) or a
// rolling computed pivot — never a bare cent-exact single with no
// basis, never a frozen one-day computation carried as a constant.
const levelSchema = z.object({ label: z.string(), price: z.number(), kind: z.string(), priceHi: z.number().optional() });
type Level = z.infer<typeof levelSchema>;

const pointSchema = z.object({
  date: z.string(),
  open: z.number().nullable(),
  high: z.number().nullable(),
  low: z.number().nullable(),
  close: z.number().nullable(),
  volume: z.number().nullable(),
});
type Bar = z.infer<typeof pointSchema>;

const snapshotSchema = z.object({
  ticker: z.string(),
  name: z.string(),
  tier: z.number(),
  price: z.number().nullable(),
  change: z.number().nullable(),
  changePercent: z.number().nullable(),
  prevClose: z.number().nullable(),
  dayHigh: z.number().nullable(),
  dayLow: z.number().nullable(),
  // Extended-hours quote (added 2026-11-17, Ani: "Fix it — add
  // overnight prices" / "it should work at any time"). A SEPARATE
  // line next to the regular close, never an input: price, day
  // change, triggers, scenarios and valuations all keep running on
  // the regular-session price exactly as before. extPrice is the
  // latest trade of the extended session currently in progress —
  // pre-market 04:00–09:30, after-hours 16:00–20:00, overnight
  // 20:00–04:00 ET — extChangePercent is measured against the
  // regular close, extSession names the session ("Pre-market" /
  // "After-hours" / "Overnight") and extAsOf is that trade's own
  // time. All four are null whenever no extended session is live,
  // and null inside one until the name has actually traded in it —
  // a finished session's figure is never carried into the next.
  // Sources (see the extended-hours block below): Yahoo Finance v7
  // quote pre/post-market fields via the crumb flow for pre-market
  // and after-hours (CNBC's quote API as the pre/post fallback); for
  // the overnight session, since 2026-12-06, the overnight price
  // writer's file (hidden_files/overnight-prices.json, read through
  // the privileged layer) — the file is the ONLY overnight source,
  // and a missing file or entry means no overnight line.
  // `.default(null)` keeps
  // pre-edit snapshots parseable until the next refresh fills them.
  extPrice: z.number().nullable().default(null),
  extChangePercent: z.number().nullable().default(null),
  extSession: z.string().nullable().default(null),
  extAsOf: z.string().nullable().default(null),
  beta: z.number().nullable(),
  marketCap: z.number().nullable(),
  week52High: z.number().nullable(),
  week52Low: z.number().nullable(),
  ema9: z.number().nullable(),
  ema21: z.number().nullable(),
  ema50: z.number().nullable(),
  ema9w: z.number().nullable(),
  ema21w: z.number().nullable(),
  bbUpper: z.number().nullable(),
  bbMid: z.number().nullable(),
  bbLower: z.number().nullable(),
  atr14: z.number().nullable(),
  rsi14: z.number().nullable(),
  // Paper-based strategy inputs (added 2026-11-07). `.default(null)` keeps
  // snapshots stored before this edit parseable until the next refresh
  // fills them in for real.
  sma200: z.number().nullable().default(null),
  ret12m: z.number().nullable().default(null),
  // QQQ only: trailing 3-year return (%) from its stored weekly bars —
  // the Cooper et al. (2004) regime definition, used by the live gate.
  ret3y: z.number().nullable().default(null),
  adx14: z.number().nullable().default(null),
  realisedVol: z.number().nullable().default(null),
  // Valuation multiples (added 2026-11-13, Ani's ask: the metrics each
  // name is valued on, against its sector). Sourced from Yahoo Finance
  // (quote + quoteSummary via the crumb flow — see fetchYahooValuations)
  // at each full refresh; `.default(null)` keeps pre-edit snapshots
  // parseable, and getTickerDetail backfills a missing set lazily.
  // Multiples that are not meaningful are null, never faked: trailing
  // P/E is null for loss-makers, a negative forward P/E / EV/EBITDA /
  // PEG is stored as null. profitMargin / revenueGrowth are percents.
  peTrailing: z.number().nullable().default(null),
  peForward: z.number().nullable().default(null),
  peg: z.number().nullable().default(null),
  priceSales: z.number().nullable().default(null),
  evSales: z.number().nullable().default(null),
  evEbitda: z.number().nullable().default(null),
  profitMargin: z.number().nullable().default(null),
  revenueGrowth: z.number().nullable().default(null),
  valuationAsOf: z.string().nullable().default(null),
  // Stored fundamentals behind the multiples (added for live
  // valuations): the price the multiples were fetched at, shares
  // outstanding, net debt (EV − market cap), TTM revenue, implied
  // EBITDA (EV ÷ EV/EBITDA), TTM EPS and implied forward EPS
  // (base price ÷ forward P/E). The price-driven multiples are
  // RECOMPUTED from these + the live price on every serve and every
  // 90s price poll (see applyLiveValuation) — market cap and EV
  // scale with price while the fundamentals underneath change only
  // at filings / the 8am/8pm full refresh. valuationAsOf stays the
  // FUNDAMENTALS time; valuationLiveAt is when the displayed
  // multiples were last recomputed from a live price. All
  // `.default(null)` so pre-edit snapshots stay parseable; a row
  // without an anchor keeps its stored multiples until the next
  // full refresh stores the fundamentals.
  valuationBasePrice: z.number().nullable().default(null),
  sharesOutstanding: z.number().nullable().default(null),
  netDebt: z.number().nullable().default(null),
  totalRevenue: z.number().nullable().default(null),
  ebitda: z.number().nullable().default(null),
  epsTtm: z.number().nullable().default(null),
  epsForward: z.number().nullable().default(null),
  valuationLiveAt: z.string().nullable().default(null),
  // Forward-sales read (2026-11-13 fix, Ani: the trailing-only EV/S
  // headline misleads on ramping names — IREN showed ~21.5× trailing
  // while trading ~2.4× forward sales vs a ~5.2–5.4× historical
  // average; and the ONE comparison metric is ENTERPRISE VALUE, not
  // P/S — P/S hides debt entirely, e.g. CRWV's ~$62B net debt).
  // revenueForward is the next-twelve-months CONSENSUS revenue built
  // at the full refresh from Yahoo's earningsTrend (quarterly +
  // fiscal-year revenue estimates) — see ntmRevenueFromTrend.
  // evSalesForward is THE headline multiple: enterprise value (live
  // market cap + stored net debt) ÷ that NTM revenue, recomputed
  // from the LIVE price on every serve / poll exactly like the
  // trailing multiples; priceSalesForward is the same denominator
  // on market cap alone, kept as a minor secondary figure only.
  // evHistAvg is the name's OWN historical average EV/S: the mean of
  // quarter-end trailing EV/S over the last evHistQuarters quarters
  // (3 years where available), computed from SEC EDGAR filing
  // revenue, shares, debt and cash plus Yahoo monthly closes — see
  // fetchEvHistSeries. Every one of these is null when its source
  // genuinely has no reliable figure — the UI shows "n/a", never a
  // swapped-in different-basis number. All stored fundamentals are
  // USD (non-USD statement figures are FX-converted at fetch) and
  // every forward multiple passed the validation gate (see the
  // gate note above ntmRevenueFromTrend: EV integrity vs market
  // cap, NTM anchor within 0.5–8.0× TTM revenue, EV / fwd sales
  // within 0.25–60×) — a quarantined figure is stored null, and
  // the serve path re-checks stored rows so a pre-gate row can
  // never display a failed multiple either.
  evSalesForward: z.number().nullable().default(null),
  priceSalesForward: z.number().nullable().default(null),
  revenueForward: z.number().nullable().default(null),
  evHistAvg: z.number().nullable().default(null),
  evHistQuarters: z.number().nullable().default(null),
  // Point-in-time trailing EV/S history (2026-11-13): one point per
  // usable quarter end from the SAME EDGAR reconstruction behind
  // evHistAvg — that quarter's trailing EV/S, its TTM revenue, net
  // debt and shares. Stored as the input the history average is
  // computed from at refresh (and lazily backfilled on detail open
  // when a stored row predates the series). It is NOT served as a
  // fair-value history payload: the chart overlay it once fed was
  // removed 2026-11-14 and the detail payload field with it on
  // 2026-11-15. `.default([])` keeps pre-edit rows parseable.
  evHistSeries: z
    .array(
      z.object({
        date: z.string(),
        evSales: z.number(),
        ttmRevenue: z.number(),
        netDebt: z.number(),
        shares: z.number(),
      }),
    )
    .default([]),
  ret5d: z.number().nullable(),
  ret1m: z.number().nullable(),
  dist9: z.number().nullable(),
  dist21: z.number().nullable(),
  volRatio: z.number().nullable(),
  candle: z.string().nullable(),
  swingHigh20: z.number().nullable(),
  swingLow20: z.number().nullable(),
  score: z.number(),
  bullSignals: z.number(),
  closes: z.array(z.number()),
  asOf: z.string().nullable(),
});
type Snapshot = z.infer<typeof snapshotSchema>;

const settingsSchema = z.object({
  ticker: z.string(),
  shares: z.number().nullable(),
  entryPrice: z.number().nullable(),
  levels: z.array(levelSchema),
  // Today-panel position note (see ticker_settings.note). `.default`
  // keeps settings payloads written before the note columns parseable.
  note: z.string().nullable().default(null),
  noteUntil: z.string().nullable().default(null),
});

const actionableSchema = z.object({
  headline: z.string(),
  strength: z.string(),
  lines: z.array(z.string()),
});

// Math helpers
// ---------------------------------------------------------------------------
function emaSeries(closes: number[], period: number): (number | null)[] {
  const out: (number | null)[] = new Array(closes.length).fill(null);
  if (closes.length < period) return out;
  let seed = 0;
  for (let i = 0; i < period; i++) seed += closes[i]!;
  let prev = seed / period;
  out[period - 1] = prev;
  const k = 2 / (period + 1);
  for (let i = period; i < closes.length; i++) {
    prev = closes[i]! * k + prev * (1 - k);
    out[i] = prev;
  }
  return out;
}
function lastOf(series: (number | null)[]): number | null {
  for (let i = series.length - 1; i >= 0; i--) if (series[i] != null) return series[i]!;
  return null;
}
function sma(vals: number[]): number {
  return vals.reduce((a, b) => a + b, 0) / Math.max(1, vals.length);
}
function smaSeries(closes: number[], period: number): (number | null)[] {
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
function adxSeries(points: Bar[], period = 14): (number | null)[] {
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
function realisedVolPct(closes: number[], window = 20): number | null {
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
function atr(points: Bar[], period = 14): number | null {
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
function rsi(closes: number[], period = 14): number | null {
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
function bollinger(closes: number[], period = 20): { upper: number; mid: number; lower: number } | null {
  if (closes.length < period) return null;
  const win = closes.slice(-period);
  const mid = sma(win);
  const sd = Math.sqrt(sma(win.map((v) => (v - mid) ** 2)));
  return { upper: mid + 2 * sd, mid, lower: mid - 2 * sd };
}
function candlePattern(points: Bar[]): string | null {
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
function fmt(n: number | null | undefined, digits = 2): string {
  if (n == null || !Number.isFinite(n)) return "—";
  return n.toFixed(digits);
}
const ET_DATE_FMT = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" });
function todayET(): string {
  return ET_DATE_FMT.format(new Date());
}
function daysUntil(dateStr: string): number {
  const a = new Date(`${todayET()}T00:00:00`);
  const b = new Date(`${dateStr}T00:00:00`);
  return Math.round((b.getTime() - a.getTime()) / 86400000);
}
// A major_events row arms the catalyst guard only when its scope is
// "all" (elections / major policy). Rows scoped "context" — the FOMC
// meetings since the 2026-12-02 test #89 verdict removed the FOMC leg
// (FOMC is context only, never a guard event) — stay on the Catalysts
// calendar but never block entries.
function isGuardEvent(m: { scope: string }): boolean {
  return m.scope === "all";
}
function shiftDateStr(dateStr: string, days: number): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}
// Trading days (Mon–Fri) from today ET to dateStr: positive when the
// date is ahead, negative when past, 0 when today. The catalyst guard
// window is stated in trading days (Ani's rule: no new buy in the 5
// trading days before a guarded event, the day of, or the day after),
// so the window is measured in trading days, never calendar days —
// a calendar count would arm the guard early across a weekend.
function tradingDaysUntil(dateStr: string): number {
  const today = todayET();
  if (dateStr === today) return 0;
  const step = dateStr > today ? 1 : -1;
  let count = 0;
  let cur = today;
  for (let i = 0; i < 3700 && cur !== dateStr; i++) {
    cur = shiftDateStr(cur, step);
    const dow = new Date(`${cur}T12:00:00Z`).getUTCDay();
    if (dow !== 0 && dow !== 6) count += step;
  }
  return count;
}
// The guard window: from 5 trading days before the event's first day
// through the trading day after its last day (endDate covers
// multi-day events whose results land after the event day).
function guardWindowArmed(eventDate: string, endDate: string): boolean {
  return tradingDaysUntil(eventDate) <= 5 && tradingDaysUntil(endDate) >= -1;
}
function fmtDateShort(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return dateStr;
  const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${weekdays[d.getUTCDay()]} ${months[d.getUTCMonth()]} ${d.getUTCDate()}`;
}
function fmtDateFull(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return dateStr;
  const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${weekdays[d.getUTCDay()]} ${months[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
}
// "Dec 9" — month + day only, for the scenario basis stamp
// ("as of close Dec 9").
function fmtMonDay(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return dateStr;
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${months[d.getUTCMonth()]} ${d.getUTCDate()}`;
}
function shortCompanyName(name: string | null | undefined, ticker: string): string {
  if (!name || name.trim() === "" || name.trim().toUpperCase() === ticker.toUpperCase()) return ticker;
  const cleaned = name
    .replace(/,?\s*(Inc\.?|Corp\.?|Corporation|Ltd\.?|PLC|N\.V\.|Company|Group\s+N\.V\.)$/i, "")
    .replace(/,\s*$/, "")
    .trim();
  return cleaned.length > 0 ? cleaned : ticker;
}

// ---------------------------------------------------------------------------
// Instrument-identity guard. The managed resolver sometimes matches a
// symbol to the WRONG instrument: TSM → "Direxion Daily TSM Bear 1X
// ETF" ($7.85 for Taiwan Semi), WULF → "Wulff Yhtiot Oyj" (a Finnish
// namesake of TeraWulf), LRCX → an "IncomeShares … Options ETP", EOG →
// a price ~25× the real stock. Two checks, applied wherever the
// primary is consumed: (1) the returned name brands the instrument as
// a leveraged/inverse wrapper, an ETP, or a foreign namesake of a
// plain US-listed symbol; (2) a price cross-check against Yahoo's
// chart API, which is symbol-exact and serves as the identity anchor
// — a >15% disagreement means the primary resolved a different
// instrument, and Yahoo serves the ticker instead.
// ---------------------------------------------------------------------------
function primaryLooksWrong(name: string | null | undefined): boolean {
  if (!name) return false;
  return /\b(bear|inverse|leveraged|ETP|yhtiot|yhtiöt)\b/i.test(name) || /\b\d+x\b/i.test(name);
}

// ---------------------------------------------------------------------------
// Fallback quote source — Yahoo Finance chart API (public, keyless),
// reached with a plain fetch from the action worker.
//
// Why: on 2026-11-09 ctx.tool.finance_ticker's resolver stopped resolving
// 11 of the 55 watchlist symbols (QQQ, MU, SPY, NVDA, MSFT, ORCL, NBIS,
// VIXY, JPM, COST, LIN — resolved.matched "none", instrument null), so
// those tickers never updated on the live poll or the full refresh and
// QQQ sat on Friday's $656.10 close. The chart API resolves every
// watchlist symbol and returns the fields the dashboard consumes:
// latest price, day high/low, 52-week range and OHLCV history for
// 1d / 1wk / 1mo. It is a FALLBACK only — the managed provider stays
// primary wherever it resolves, and a ticker is reported failed only
// when both sources miss. Probed live 2026-11-09 (market hours): QQQ
// regularMarketPrice $677.82, +3.31% on the day, regularMarketTime
// current, while finance_ticker returned matched "none"; MU returned
// 500 daily bars over range=2y. Beta and market cap are not in the
// chart API's meta — the full refresh carries a fallback ticker's
// previously stored values forward rather than blanking them.
// ---------------------------------------------------------------------------
type QuoteData = {
  name: string | null;
  price: number;
  change: number | null;
  changePercent: number | null;
  high: number | null;
  low: number | null;
  week52High: number | null;
  week52Low: number | null;
  asOf: string | null;
  points: Bar[];
};
type YahooChartBody = {
  chart?: {
    result?: Array<{
      meta?: {
        regularMarketPrice?: number;
        regularMarketDayHigh?: number;
        regularMarketDayLow?: number;
        regularMarketTime?: number;
        fiftyTwoWeekHigh?: number;
        fiftyTwoWeekLow?: number;
        longName?: string;
        shortName?: string;
      };
      timestamp?: number[];
      indicators?: {
        quote?: Array<{
          open?: (number | null)[];
          high?: (number | null)[];
          low?: (number | null)[];
          close?: (number | null)[];
          volume?: (number | null)[];
        }>;
      };
    } | null> | null;
  } | null;
};
function mondayOf(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
}
async function fetchYahoo(ticker: string, interval: "1d" | "1wk" | "1mo", range: string): Promise<QuoteData | null> {
  for (const host of ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 12000);
      let body: YahooChartBody | null = null;
      try {
        const res = await fetch(`https://${host}/v8/finance/chart/${encodeURIComponent(ticker)}?range=${range}&interval=${interval}`, {
          headers: { "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" },
          signal: ctrl.signal,
        });
        if (!res.ok) continue;
        body = (await res.json()) as YahooChartBody;
      } finally {
        clearTimeout(timer);
      }
      const result = body?.chart?.result?.[0];
      const meta = result?.meta;
      if (!result || !meta || typeof meta.regularMarketPrice !== "number" || !Number.isFinite(meta.regularMarketPrice)) continue;
      const quote = result.indicators?.quote?.[0] ?? {};
      const stamps = Array.isArray(result.timestamp) ? result.timestamp : [];
      const points: Bar[] = [];
      for (let i = 0; i < stamps.length; i++) {
        const close = quote.close?.[i];
        if (close == null || !Number.isFinite(close)) continue;
        let date = ET_DATE_FMT.format(new Date(stamps[i]! * 1000));
        // Match the managed provider's bar keys: weekly bars keyed by
        // their Monday, monthly bars by their month start.
        if (interval === "1wk") date = mondayOf(date);
        else if (interval === "1mo") date = `${date.slice(0, 7)}-01`;
        points.push({ date, open: quote.open?.[i] ?? null, high: quote.high?.[i] ?? null, low: quote.low?.[i] ?? null, close, volume: quote.volume?.[i] ?? null });
      }
      points.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
      // Session change from the last two bars — the final bar is
      // today's in-progress bar while the market is open. (The meta's
      // chartPreviousClose is the close before the requested RANGE,
      // not yesterday's close, so it is never used for the day change.)
      let change: number | null = null;
      let changePercent: number | null = null;
      if (points.length >= 2) {
        const prev = points[points.length - 2]!.close!;
        if (prev > 0) {
          change = Math.round((meta.regularMarketPrice - prev) * 10000) / 10000;
          changePercent = (change / prev) * 100;
        }
      }
      return {
        name: meta.longName ?? meta.shortName ?? null,
        price: meta.regularMarketPrice,
        change,
        changePercent,
        high: typeof meta.regularMarketDayHigh === "number" ? meta.regularMarketDayHigh : null,
        low: typeof meta.regularMarketDayLow === "number" ? meta.regularMarketDayLow : null,
        week52High: typeof meta.fiftyTwoWeekHigh === "number" ? meta.fiftyTwoWeekHigh : null,
        week52Low: typeof meta.fiftyTwoWeekLow === "number" ? meta.fiftyTwoWeekLow : null,
        asOf: typeof meta.regularMarketTime === "number" ? new Date(meta.regularMarketTime * 1000).toISOString() : null,
        points,
      };
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return null;
}

// ---------------------------------------------------------------------------
// Extended-hours quotes (2026-11-17, Ani: "why dashboard isnt updating
// overnight prices" → "Fix it — add overnight prices" → "it should
// work at any time").
//
// Root cause of the report: no source the board read carried an
// extended-hours trade at all. The managed provider's instrument has
// no pre/post-market fields (its schema carries price / change /
// high / low / as-of only) and the Yahoo chart API's
// regularMarketPrice freezes at the 16:00 close — so after 20:00 ET
// every "successful" poll rewrote the same close under a fresh
// timestamp. The fix is a separate, labelled extended-hours line
// stored next to the close (snapshot ext* fields); every decision on
// the board — triggers, scenarios, valuations, day change — keeps
// running on the regular-session price, unchanged.
//
// Sources, probed live on 2026-11-17 at 20:02–20:15 ET (IREN had
// just reported; regular close $15.805, after-hours last trade
// $17.41 at 19:59:56 ET, +10.14%):
// - Pre-market / after-hours: Yahoo Finance v7 quote (the cookie +
//   crumb flow fetchYahooValuations already uses) — one batched call
//   returns preMarketPrice / preMarketTime / postMarketPrice /
//   postMarketTime per symbol. CNBC's quote API (below) is the
//   fallback for a name Yahoo missed.
// - Overnight (20:00–04:00 ET): Yahoo carries no overnight session.
//   From 2026-11-17 to 2026-12-06 the source was CNBC's quote API
//   (quote.cnbc.com restQuote, batched, keyless): its
//   ExtendedMktQuote carries the live extended session's last sale
//   with a full ISO timestamp, and its regular close matched the
//   board's verified close on every name probed (QQQ 656.95,
//   IREN 15.81, AAPL 351.91, META 618.87, CRWV 49.89, SPY 732.44).
//   CNBC remains the pre/post fallback only.
// - Overnight from 2026-12-06 (Ani: "does dashboard show sunday
//   prices? it should work like the market never closes"): the
//   source is the overnight price writer's file,
//   hidden_files/overnight-prices.json in the stock goal workspace,
//   read through the privileged layer on every poll / refresh that
//   lands in the overnight session. Format: per-ticker
//   { price, pct_vs_prior_close, read_at_et, session: "overnight" }
//   — BOATS reads (Sun 20:00–Fri 04:00 ET) written by a separate
//   job. The file is the ONLY overnight source: a missing file, a
//   missing entry, or a read stamped outside the live session
//   stores NO overnight line rather than an invented or carried
//   price. A read inside the session but older than ~40 minutes is
//   still stored — the client renders it visibly aged (muted, with
//   its read time), never as live.
// - REJECTED source: the Nasdaq public quote API
//   (api.nasdaq.com/api/quote/<SYM>/info). Probed the same evening,
//   its primaryData was incoherent with the board's verified closes
//   on multiple names — QQQ $754.12 (+15.0% over its own secondary
//   close $655.78), META $589.25 (−4.8% vs its $618.87 close while
//   CNBC/Yahoo showed +0.67%), and an AAPL record ~24% off the
//   board's close on both its primary and secondary figures. A
//   source that prints phantom extended prices is worse than no
//   line at all, so it is not used anywhere here.
// - Coherence gate (both sources): a source's extended print is
//   accepted only when that source's own regular close for the name
//   sits within 2% of the board's fresh regular price — the same
//   right-instrument discipline the valuation gate applies.
//
// Honesty rules: a quote is stored only when its own trade timestamp
// falls inside the extended session in progress right now — the
// start boundary is exact, no slack, because a finished session's
// final prints land fractions of a second before the next session
// opens and must never be presented as that session's trades —
// and outside the extended sessions the fields are cleared to
// null. A name that has not traded yet in the live session simply
// has no line.
// ---------------------------------------------------------------------------
type ExtQuote = { price: number; changePercent: number | null; session: string; asOf: string };
type ExtSession = "pre" | "regular" | "post" | "overnight" | "closed";
type YahooExt = {
  regularPrice: number | null;
  prePrice: number | null;
  preTime: number | null;
  postPrice: number | null;
  postTime: number | null;
};
type CnbcExt = { close: number | null; price: number | null; atMs: number | null };
// One ticker's entry from the overnight price writer's file:
// the BOATS price, the writer's own % vs the prior close (the
// resolver prefers it; it falls back to computing against the
// board's regular price), and the read instant (ms).
type OvernightFileQuote = { price: number; pct: number | null; atMs: number };

const ET_PARTS_FMT = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  weekday: "short",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

function etParts(d: Date): { wd: string; minutes: number; key: string } {
  const parts = ET_PARTS_FMT.formatToParts(d);
  const wd = parts.find((p) => p.type === "weekday")?.value ?? "";
  const hh = Number(parts.find((p) => p.type === "hour")?.value ?? 0) % 24;
  const mm = Number(parts.find((p) => p.type === "minute")?.value ?? 0);
  return { wd, minutes: hh * 60 + mm, key: ET_DATE_FMT.format(d) };
}

// The ET session in progress at `d`. Overnight sessions run
// 20:00–04:00 ET starting Sunday–Thursday evenings (Blue Ocean);
// Friday night and the weekend are closed.
function extSessionOf(d: Date): ExtSession {
  const { wd, minutes: t } = etParts(d);
  const weekday = wd !== "Sat" && wd !== "Sun";
  if (weekday && t >= 570 && t < 960) return "regular";
  if (weekday && t >= 240 && t < 570) return "pre";
  if (weekday && t >= 960 && t < 1200) return "post";
  if ((wd === "Sun" || wd === "Mon" || wd === "Tue" || wd === "Wed" || wd === "Thu") && t >= 1200) return "overnight";
  if (weekday && t < 240) return "overnight";
  return "closed";
}

// UTC instant (ms) of an ET wall-clock time on a given ET date
// (YYYY-MM-DD). Two-pass offset resolution via Intl, so the offset
// actually in force that day (EST vs EDT) is what applies.
function etWallMs(dateKey: string, hh: number, mm: number): number {
  const [y = 1970, mo = 1, da = 1] = dateKey.split("-").map(Number);
  const guess = Date.UTC(y, mo - 1, da, hh, mm);
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
  const parts = fmt.formatToParts(new Date(guess));
  const gy = Number(parts.find((p) => p.type === "year")?.value ?? y);
  const gm = Number(parts.find((p) => p.type === "month")?.value ?? mo);
  const gd = Number(parts.find((p) => p.type === "day")?.value ?? da);
  const gh = Number(parts.find((p) => p.type === "hour")?.value ?? hh) % 24;
  const gmn = Number(parts.find((p) => p.type === "minute")?.value ?? mm);
  const renderedAsUtc = Date.UTC(gy, gm - 1, gd, gh, gmn);
  return guess + (guess - renderedAsUtc);
}

// Start instant (ms) of the extended session in progress at `now`.
function extSessionStartMs(session: ExtSession, now: Date): number {
  const { key, minutes: t } = etParts(now);
  if (session === "pre") return etWallMs(key, 4, 0);
  if (session === "post") return etWallMs(key, 16, 0);
  if (session === "overnight") {
    if (t >= 1200) return etWallMs(key, 20, 0);
    // Morning continuation — the session started yesterday evening.
    const y = new Date(now.getTime() - 24 * 3600 * 1000);
    return etWallMs(ET_DATE_FMT.format(y), 20, 0);
  }
  return 0;
}

// Batched Yahoo v7 quote read of just the extended-hours fields —
// one call per 25 symbols through the same crumb flow as
// fetchYahooValuations. An auth failure returns an empty map and the
// resolver falls back to the CNBC batch.
async function fetchYahooExtended(tickers: string[]): Promise<Map<string, YahooExt>> {
  const out = new Map<string, YahooExt>();
  const auth = await getYahooAuth();
  if (!auth) return out;
  const crumbQ = `crumb=${encodeURIComponent(auth.crumb)}`;
  const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
  for (let i = 0; i < tickers.length; i += 25) {
    const chunk = tickers.slice(i, i + 25);
    const body = (await yahooApi(`/v7/finance/quote?symbols=${chunk.map(encodeURIComponent).join(",")}&${crumbQ}`, auth)) as {
      quoteResponse?: { result?: Record<string, unknown>[] };
    } | null;
    for (const q of body?.quoteResponse?.result ?? []) {
      const sym = typeof q.symbol === "string" ? q.symbol : null;
      if (!sym) continue;
      out.set(sym, {
        regularPrice: num(q.regularMarketPrice),
        prePrice: num(q.preMarketPrice),
        preTime: num(q.preMarketTime),
        postPrice: num(q.postMarketPrice),
        postTime: num(q.postMarketTime),
      });
    }
  }
  return out;
}

// Batched CNBC quote read: one call per 25 symbols (pipe-joined)
// returns each name's regular close plus its ExtendedMktQuote —
// the live extended session's last sale with a full ISO timestamp
// (offset included, so no wall-clock parsing). The session the
// print belongs to is decided by the resolver from that timestamp,
// never from CNBC's own session label.
async function fetchCnbcExtended(tickers: string[]): Promise<Map<string, CnbcExt>> {
  const out = new Map<string, CnbcExt>();
  const num = (v: unknown): number | null => {
    const n = typeof v === "string" ? Number(v.replace(/[$,]/g, "")) : typeof v === "number" ? v : null;
    return n != null && Number.isFinite(n) ? n : null;
  };
  for (let i = 0; i < tickers.length; i += 25) {
    const chunk = tickers.slice(i, i + 25);
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 12000);
      try {
        const res = await fetch(
          `https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=${chunk.map(encodeURIComponent).join("%7C")}&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json`,
          { headers: { "User-Agent": YAHOO_UA }, signal: ctrl.signal },
        );
        if (!res.ok) continue;
        const body = (await res.json()) as {
          FormattedQuoteResult?: {
            FormattedQuote?: Array<{
              symbol?: string;
              last?: string;
              ExtendedMktQuote?: { last?: string; last_time?: string };
            }>;
          };
        } | null;
        for (const q of body?.FormattedQuoteResult?.FormattedQuote ?? []) {
          const sym = typeof q.symbol === "string" ? q.symbol : null;
          if (!sym) continue;
          const atMsRaw = q.ExtendedMktQuote?.last_time ? Date.parse(q.ExtendedMktQuote.last_time) : NaN;
          out.set(sym, {
            close: num(q.last),
            price: num(q.ExtendedMktQuote?.last),
            atMs: Number.isFinite(atMsRaw) ? atMsRaw : null,
          });
        }
      } finally {
        clearTimeout(timer);
      }
    } catch {
      /* chunk missed — those names simply get no CNBC figure */
    }
  }
  return out;
}

// The writer's read_at_et → an instant (ms). Accepted shapes: an
// epoch number (s or ms); an ISO string carrying its own zone
// (parsed directly); a naive "YYYY-MM-DD HH:MM[:SS]" (an ET wall
// time — resolved through etWallMs, never the host's local zone);
// and a bare ET wall time "HH:MM[:SS]" (today's ET date, or
// yesterday's when today's reading would land in the future —
// the post-midnight continuation of an evening session). Anything
// else is unparseable and the entry is dropped: a read whose time
// cannot be placed is never shown.
function overnightReadMs(v: unknown, now: Date): number | null {
  if (typeof v === "number" && Number.isFinite(v)) return v < 1e12 ? v * 1000 : v;
  if (typeof v !== "string") return null;
  const s = v.trim();
  if (!s) return null;
  const timeOnly = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(s);
  if (timeOnly) {
    const hh = Number(timeOnly[1]);
    const mm = Number(timeOnly[2]);
    const ss = Number(timeOnly[3] ?? 0);
    let ms = etWallMs(ET_DATE_FMT.format(now), hh, mm) + ss * 1000;
    if (ms > now.getTime() + 2 * 60 * 1000) {
      ms = etWallMs(ET_DATE_FMT.format(new Date(now.getTime() - 24 * 3600 * 1000)), hh, mm) + ss * 1000;
    }
    return ms;
  }
  const naive = /^(\d{4}-\d{2}-\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(s);
  if (naive) return etWallMs(naive[1]!, Number(naive[2]), Number(naive[3])) + Number(naive[4] ?? 0) * 1000;
  const parsed = Date.parse(s);
  return Number.isFinite(parsed) ? parsed : null;
}

// Parse the overnight price writer's file into per-ticker quotes.
// The documented shape is a flat per-ticker map; a `prices` /
// `tickers` wrapper object is also accepted. Entries with no
// usable price, a non-overnight session tag, or an unplaceable
// read time are skipped — the resolver's session-window rule then
// decides what is actually shown.
function parseOvernightPrices(content: string, now: Date): Map<string, OvernightFileQuote> {
  const out = new Map<string, OvernightFileQuote>();
  let doc: unknown;
  try {
    doc = JSON.parse(content);
  } catch {
    return out;
  }
  if (!doc || typeof doc !== "object") return out;
  const root = doc as Record<string, unknown>;
  const wrapped =
    root.prices && typeof root.prices === "object"
      ? (root.prices as Record<string, unknown>)
      : root.tickers && typeof root.tickers === "object"
        ? (root.tickers as Record<string, unknown>)
        : root;
  for (const [key, raw] of Object.entries(wrapped)) {
    if (!raw || typeof raw !== "object") continue;
    const e = raw as Record<string, unknown>;
    const price = typeof e.price === "number" && Number.isFinite(e.price) ? e.price : null;
    if (price == null || price <= 0) continue;
    if (typeof e.session === "string" && e.session.toLowerCase() !== "overnight") continue;
    const atMs = overnightReadMs(e.read_at_et ?? e.read_at ?? e.as_of, now);
    if (atMs == null) continue;
    const pctRaw = e.pct_vs_prior_close ?? e.pct;
    const pct = typeof pctRaw === "number" && Number.isFinite(pctRaw) ? pctRaw : null;
    out.set(key.toUpperCase(), { price, pct, atMs });
  }
  return out;
}

// Read + parse the overnight writer's file through the privileged
// layer. Any failure — file missing, unreadable, malformed —
// yields an empty map, and the overnight resolver stores no line:
// the honest empty state, never an invented price.
async function loadOvernightFileQuotes(ctx: Ctx, now: Date): Promise<Map<string, OvernightFileQuote>> {
  try {
    const res = await ctx.executePrivileged(privileged.readOvernightPrices, {});
    if (!res.found || !res.content) return new Map();
    return parseOvernightPrices(res.content, now);
  } catch {
    return new Map();
  }
}

// Resolve one ticker's extended-hours quote for the session in
// progress at `now` from the pre-fetched Yahoo and CNBC batches —
// or, in the overnight session, from the writer file's entry.
// regularPrice is the name's fresh regular-session price — the
// close every decision on the board runs on: the extended change
// percent is measured against it, and a source's print is accepted
// only when that source's own regular close for the name coheres
// with it (within 2% — the coherence gate above). Returns null
// outside the extended sessions, and null inside one until the
// name has actually traded in it.
function resolveExtQuote(
  regularPrice: number | null,
  yahoo: YahooExt | undefined,
  cnbc: CnbcExt | undefined,
  file: OvernightFileQuote | undefined,
  session: ExtSession,
  now: Date,
): ExtQuote | null {
  if (session !== "pre" && session !== "post" && session !== "overnight") return null;
  const startMs = extSessionStartMs(session, now);
  const nowMs = now.getTime();
  // The lower bound IS the session start, no slack: CNBC stamps
  // the after-hours session's final prints at 19:59:59.x, so even
  // 30 seconds of slack presented them as overnight trades on the
  // first live poll — before the names had traded overnight at
  // all. (The upper bound keeps 2 minutes for source clock skew.)
  const inWindow = (ms: number) => ms >= startMs && ms <= nowMs + 2 * 60 * 1000;
  const coherent = (srcClose: number | null | undefined) =>
    srcClose != null && regularPrice != null && regularPrice > 0 && Math.abs(srcClose - regularPrice) / regularPrice <= 0.02;
  const build = (price: number, atMs: number, label: string): ExtQuote | null => {
    if (!(price > 0) || !inWindow(atMs)) return null;
    return {
      price: Math.round(price * 10000) / 10000,
      changePercent:
        regularPrice != null && regularPrice > 0 ? Math.round(((price - regularPrice) / regularPrice) * 10000) / 100 : null,
      session: label,
      asOf: new Date(atMs).toISOString(),
    };
  };
  const label = session === "pre" ? "Pre-market" : session === "post" ? "After-hours" : "Overnight";
  // Overnight: the writer's file is the ONLY source (2026-12-06 —
  // see the block comment above). The same session-window rule
  // applies to the read's own timestamp: a read stamped before
  // this session opened belongs to a finished session and is
  // never carried into this one. A read inside the session is
  // stored however old it is — ageing is a display treatment
  // (the client mutes a read older than ~40 minutes and keeps its
  // read time on the line), not a reason to hide the last real
  // price the writer saw.
  if (session === "overnight") {
    if (!file || !inWindow(file.atMs)) return null;
    return {
      price: Math.round(file.price * 10000) / 10000,
      changePercent:
        file.pct != null
          ? Math.round(file.pct * 100) / 100
          : regularPrice != null && regularPrice > 0
            ? Math.round(((file.price - regularPrice) / regularPrice) * 10000) / 100
            : null,
      session: label,
      asOf: new Date(file.atMs).toISOString(),
    };
  }
  // Yahoo first for pre-market / after-hours (the consolidated
  // tape); it carries no overnight session at all.
  if (session === "pre" && yahoo?.prePrice != null && yahoo?.preTime != null && coherent(yahoo.regularPrice)) {
    const q = build(yahoo.prePrice, yahoo.preTime * 1000, label);
    if (q) return q;
  }
  if (session === "post" && yahoo?.postPrice != null && yahoo?.postTime != null && coherent(yahoo.regularPrice)) {
    const q = build(yahoo.postPrice, yahoo.postTime * 1000, label);
    if (q) return q;
  }
  // CNBC: the pre/post fallback for a name Yahoo missed or failed
  // the coherence gate. (Its overnight prints are no longer read —
  // the writer's file owns the overnight session, above.)
  if (cnbc?.price != null && cnbc?.atMs != null && coherent(cnbc.close)) {
    const q = build(cnbc.price, cnbc.atMs, label);
    if (q) return q;
  }
  return null;
}

// ---------------------------------------------------------------------------
// Day-change base (2026-12-06 correctness fix). Every day-change %
// and "vs prior close" figure on the board — board rows/cards, the
// Now panel, detail headers, decision strips — must run off ONE
// base: the prior regular close taken from the name's own daily
// series, the close the zones file records as last_close for the
// most recent completed session (the stored daily bars carry the
// identical value; verified 2026-12-06 against zones_trendlines.json
// as_of 2026-12-04 — IREN 14.48, ORCL 97.52, QQQ 654.41).
//
// The quote providers' own change fields are NOT a safe base, and
// neither is a prevClose derived from them: the managed provider
// computes its change against its history's last bar, and when that
// history lags a session (verified 2026-12-06: IREN's price was the
// Dec 4 close $14.48 while its history stopped at Dec 3, $16.30)
// the stored change — and the prevClose derived from it — sat a
// full session stale: the board showed IREN −12.1% (−1.97 vs
// $16.30) for what was a −1.0% move off the true $14.48 prior
// close, while QQQ's −2.6% came off a different, correct base.
// chartPreviousClose stays banned (it is the close before the
// requested range, never yesterday's close). Both refresh paths
// therefore derive change / changePercent / prevClose from the
// stored daily bars through this one helper:
//
// - changeBase — the close before the session the snapshot's
//   regular price belongs to: the prior bar when the last bar is
//   today's in-progress bar (regular session) or the last completed
//   bar (pre-market / closed: the regular price IS that close, so
//   its day change is that session's own); the series' last bar
//   when the price's session has completed but its bar has not
//   reached the stored series yet (an evening refreshPrices poll —
//   the fresh regular price is that session's close, so the base
//   is the close before it, which is the last stored bar).
// - lastCompletedClose — the most recent completed regular close:
//   the base a live extended-hours print is measured against (a
//   Sunday-night print runs off Friday's close).
//
// The stored prevClose is lastCompletedClose when the snapshot
// carries a live extended print for the name, else changeBase —
// the client measures the displayed live price against prevClose,
// and the regular price's own $ change must equal its change
// field. Returns null when the series cannot support the
// computation (under two usable bars where a prior bar is needed);
// callers then keep their previous fallback rather than invent one.
// ---------------------------------------------------------------------------
function prevWeekdayKey(dateKey: string): string {
  const d = new Date(`${dateKey}T12:00:00Z`);
  do {
    d.setUTCDate(d.getUTCDate() - 1);
  } while (d.getUTCDay() === 0 || d.getUTCDay() === 6);
  return d.toISOString().slice(0, 10);
}

function dailySeriesBases(
  points: Bar[],
  regularPrice: number | null,
  now: Date,
): { changeBase: number; lastCompletedClose: number } | null {
  const bars = points.filter((p) => p.close != null && p.close > 0);
  if (bars.length === 0) return null;
  const last = bars[bars.length - 1]!;
  const prev = bars.length >= 2 ? bars[bars.length - 2]! : null;
  const session = extSessionOf(now);
  const { key: todayKey, minutes: t, wd } = etParts(now);
  // regBarIdx — which stored bar the regular price belongs to.
  // bars.length is virtual: the price's session completed after the
  // series' last bar, so the fresh regular price IS that session's
  // close and no stored bar carries it. -1 (regular session only):
  // the price is today's in-progress trade and the last stored bar
  // is the prior session.
  let regBarIdx: number;
  if (session === "regular") {
    regBarIdx = last.date >= todayKey ? bars.length - 1 : -1;
  } else if (session === "pre" || session === "closed") {
    regBarIdx = bars.length - 1;
  } else if (session === "post") {
    regBarIdx = last.date >= todayKey ? bars.length - 1 : bars.length;
  } else if (t >= 1200) {
    // Overnight, evening start: on a weekday the regular session
    // completed today; on Sunday the last completed session is the
    // series' last bar (Friday).
    regBarIdx = wd === "Sun" ? bars.length - 1 : last.date >= todayKey ? bars.length - 1 : bars.length;
  } else {
    // Overnight, morning continuation: the last completed session
    // is the previous weekday's.
    regBarIdx = last.date >= prevWeekdayKey(todayKey) ? bars.length - 1 : bars.length;
  }
  let changeBase: number;
  let lastCompletedClose: number;
  if (regBarIdx < 0) {
    changeBase = last.close!;
    lastCompletedClose = last.close!;
  } else if (regBarIdx >= bars.length) {
    changeBase = last.close!;
    lastCompletedClose = regularPrice != null && regularPrice > 0 ? regularPrice : last.close!;
  } else {
    if (!prev) return null;
    changeBase = prev.close!;
    lastCompletedClose = session === "regular" ? prev.close! : last.close!;
  }
  if (!(changeBase > 0) || !(lastCompletedClose > 0)) return null;
  return { changeBase, lastCompletedClose };
}

// The last COMPLETED daily bar in a stored series: during the
// regular session a bar dated today is still in progress — its
// "close" is just the live price (the Yahoo series' own comment in
// fetchYahoo says exactly this) — so the last completed bar is the
// one before it. In every other session the series' last bar is a
// finished session's bar (today's, once the regular session has
// completed; an earlier session's otherwise). Anything that must
// run off a CLOSE — above all the decision strip's confirmed-close
// test — resolves its close through here or through the zones
// file's verified last_close, never through a raw last bar: on
// 2026-12-08 an in-progress bar's live print ($13.01, below the
// [13.07–14.05] inside zone) was read as IREN's "last close" and
// printed TRIM ON CONFIRMED CLOSE / "TRIM IREN 15%" intraday, when
// the completed-close read was WAIT all day (the actual close,
// $13.35, finished back inside the zone).
function lastCompletedDailyBar(points: Bar[], now: Date): { date: string; close: number } | null {
  const bars = points.filter((p) => p.close != null && p.close > 0);
  if (bars.length === 0) return null;
  const last = bars[bars.length - 1]!;
  if (extSessionOf(now) === "regular" && last.date >= etParts(now).key) {
    const prev = bars.length >= 2 ? bars[bars.length - 2]! : null;
    return prev ? { date: prev.date, close: prev.close! } : null;
  }
  return { date: last.date, close: last.close! };
}

// ---------------------------------------------------------------------------
// Intraday bars from the same Yahoo chart API. The managed quote source
// (ctx.tool.finance_ticker) offers only 1m / 30m intraday — 15m errors
// ("Invalid Date") and 1m returns 0 points (both probed 2026-11-11) —
// while Yahoo serves real 15-minute bars (IREN: 115 bars over range=5d,
// probed 2026-11-11). Bars keep their full ISO timestamps (no date
// keying): the intraday chart keys bars by timestamp so bars within a
// day stay distinct, exactly like the managed provider's 30m points.
// ---------------------------------------------------------------------------
type IntradayBar = { ts: string; open: number | null; high: number | null; low: number | null; close: number | null; volume: number | null };
async function fetchYahooIntraday(ticker: string, interval: "1m" | "15m" | "30m", range: string): Promise<IntradayBar[]> {
  for (const host of ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 12000);
      let body: YahooChartBody | null = null;
      try {
        const res = await fetch(`https://${host}/v8/finance/chart/${encodeURIComponent(ticker)}?range=${range}&interval=${interval}`, {
          headers: { "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" },
          signal: ctrl.signal,
        });
        if (!res.ok) continue;
        body = (await res.json()) as YahooChartBody;
      } finally {
        clearTimeout(timer);
      }
      const result = body?.chart?.result?.[0];
      if (!result) continue;
      const quote = result.indicators?.quote?.[0] ?? {};
      const stamps = Array.isArray(result.timestamp) ? result.timestamp : [];
      const bars: IntradayBar[] = [];
      for (let i = 0; i < stamps.length; i++) {
        const close = quote.close?.[i];
        if (close == null || !Number.isFinite(close)) continue;
        bars.push({
          ts: new Date(stamps[i]! * 1000).toISOString(),
          open: quote.open?.[i] ?? null,
          high: quote.high?.[i] ?? null,
          low: quote.low?.[i] ?? null,
          close,
          volume: quote.volume?.[i] ?? null,
        });
      }
      bars.sort((a, b) => (a.ts < b.ts ? -1 : a.ts > b.ts ? 1 : 0));
      if (bars.length > 0) return bars;
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return [];
}

// Last-good intraday series per ticker|interval|range (2026-12-09
// live-chart pass): the detail view now polls the intraday endpoints
// every few seconds during the regular session, so a transient Yahoo
// miss must not flip the chart to its fallback source or blank the
// forming bar — on an empty fetch, the previous real series is served
// again while it is under 2 minutes old. Stale beyond that, the
// honest empty result stands.
const intradayCache = new Map<string, { at: number; bars: IntradayBar[] }>();
async function fetchYahooIntradayCached(ticker: string, interval: "1m" | "15m" | "30m", range: string): Promise<IntradayBar[]> {
  const key = `${ticker}|${interval}|${range}`;
  const fresh = await fetchYahooIntraday(ticker, interval, range);
  if (fresh.length > 0) {
    intradayCache.set(key, { at: Date.now(), bars: fresh });
    return fresh;
  }
  const cached = intradayCache.get(key);
  return cached && Date.now() - cached.at < 120_000 ? cached.bars : [];
}

// ---------------------------------------------------------------------------
// Valuation multiples — Yahoo Finance quote + quoteSummary (Ani's ask,
// 2026-11-13: for each stock, the metrics it is valued on — P/E and
// forward P/E, and for the loss-making builders EV/Sales — read against
// its sector, so a name trading cheap while the market values the
// sector higher is visible at a glance). The chart API above needs no
// auth, but quote / quoteSummary reject requests without Yahoo's
// cookie + crumb pair, so the flow is: GET fc.yahoo.com for cookies,
// GET /v1/test/getcrumb, then call the APIs carrying both. Probed live
// from the action runtime 2026-11-13: NVDA trailing P/E 21.0 / forward
// 10.5 / EV/Sales 13.1 / EV/EBITDA 19.8; IREN forward P/E 72.1,
// EV/Sales 21.5, no trailing P/E (loss-making); MU forward P/E 3.8.
// The auth pair is cached in-module and dropped on a 401/403 so the
// next call re-mints it. Failure of the whole source leaves each name's
// previously stored multiples in place — never invented values.
// The fetch also captures the FUNDAMENTALS behind the multiples
// (anchor price, shares, net debt from enterprise value, TTM
// revenue, implied EBITDA, TTM / forward EPS): between full
// refreshes the multiples are recomputed live from price over those
// stored fundamentals (see applyLiveValuation) — the multiples move
// every 90s poll; the fundamentals move only here.
// Sanitation: a multiple that is not meaningful is stored null —
// trailing P/E absent for loss-makers stays null; a negative forward
// P/E or EV/EBITDA is null; PEG is kept only for profitable names.
// No analyst price targets are read or shown anywhere (Ani: targets
// are a wide range and wrong most of the time).
// ---------------------------------------------------------------------------
type ValuationData = {
  peTrailing: number | null;
  peForward: number | null;
  peg: number | null;
  priceSales: number | null;
  evSales: number | null;
  evEbitda: number | null;
  profitMargin: number | null;
  revenueGrowth: number | null;
  // Fundamentals captured alongside the multiples (see the snapshot
  // schema note): the anchor every live recompute scales from.
  valuationBasePrice: number | null;
  sharesOutstanding: number | null;
  netDebt: number | null;
  totalRevenue: number | null;
  ebitda: number | null;
  epsTtm: number | null;
  epsForward: number | null;
  // Forward-sales read (see the snapshot schema note): NTM consensus
  // revenue, EV / fwd sales and P/S (fwd) at the anchor price, and
  // the name's own historical average EV/S with the number of
  // quarters behind it.
  evSalesForward: number | null;
  priceSalesForward: number | null;
  revenueForward: number | null;
  evHistAvg: number | null;
  evHistQuarters: number | null;
  evHistSeries: EvHistPoint[];
};

const YAHOO_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36";
let yahooAuthCache: { cookie: string; crumb: string; at: number } | null = null;

async function getYahooAuth(): Promise<{ cookie: string; crumb: string } | null> {
  if (yahooAuthCache && Date.now() - yahooAuthCache.at < 10 * 60 * 1000) return yahooAuthCache;
  try {
    const r1 = await fetch("https://fc.yahoo.com", { headers: { "User-Agent": YAHOO_UA } });
    const setCookies = typeof r1.headers.getSetCookie === "function" ? r1.headers.getSetCookie() : [];
    const cookie = setCookies.map((c) => c.split(";")[0]).filter(Boolean).join("; ");
    if (!cookie) return null;
    const r2 = await fetch("https://query2.finance.yahoo.com/v1/test/getcrumb", {
      headers: { "User-Agent": YAHOO_UA, Cookie: cookie },
    });
    if (!r2.ok) return null;
    const crumb = (await r2.text()).trim();
    if (!crumb || crumb.length > 64) return null;
    yahooAuthCache = { cookie, crumb, at: Date.now() };
    return yahooAuthCache;
  } catch {
    return null;
  }
}

async function yahooApi(path: string, auth: { cookie: string; crumb: string }): Promise<unknown | null> {
  for (const host of ["query2.finance.yahoo.com", "query1.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 15000);
      try {
        const res = await fetch(`https://${host}${path}`, {
          headers: { "User-Agent": YAHOO_UA, Cookie: auth.cookie },
          signal: ctrl.signal,
        });
        if (res.status === 401 || res.status === 403) {
          yahooAuthCache = null;
          return null;
        }
        if (!res.ok) continue;
        return await res.json();
      } finally {
        clearTimeout(timer);
      }
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return null;
}

// ---------------------------------------------------------------------------
// Valuation validation gate (2026-11-13 repair — Ani's report: ASML
// published "EV / Fwd Sales (NTM) 561× — rich vs sector").
// Root cause, found by auditing all 56 names against the live
// source: ASML's NTM revenue anchor was sound (€56.8B, closing
// against its fiscal-year consensus, 1.44× its TTM revenue) — the
// poison was Yahoo's enterpriseValue for ASML, $31.85 TRILLION
// (55× its market cap). Net debt is derived as EV − market cap, so
// every EV multiple exploded (trailing EV/S 807×; the same EV over
// the NTM anchor = 561×). TSM carries the same disease in milder
// form (EV 6.6× its market cap, an EV struck in TWD scale against
// a USD cap). The gate validates BOTH inputs of every EV multiple
// — the EV itself and the NTM anchor — at fetch time, and mirrors
// the checks at serve time (quarantineStoredValuation) so a stored
// row written before the gate can never display a failed multiple:
//   1. EV integrity: enterprise value must sit within [0.4, 4.0]×
//      market cap. Legitimate range audited live 2026-11-13:
//      0.74× (JPM) to 3.18× (CRWV, genuinely levered). A Yahoo EV
//      that fails is rebuilt from the same source's balance-sheet
//      lines (financialData totalDebt − totalCash) and re-gated —
//      the rebuild reproduces Yahoo's EV within ~4% on healthy
//      names and lands ASML at EV €510B / EV / fwd sales ~9.0×,
//      matching independent sources (stockanalysis.com: ASML EV
//      €501B, cash €12.74B, debt €1.96B, net cash €10.77B — the
//      same cash/debt lines the rebuild uses; AlphaSpread forward
//      EV/S 9.1–11.5×). If the rebuild also fails, every EV
//      multiple for the name is quarantined to n/a — never shown.
//   2. Currency: Yahoo statement figures (TTM revenue, EBITDA,
//      debt/cash, and the earnings-trend revenue estimates behind
//      the NTM anchor) are in the name's FINANCIAL currency
//      (quote.financialCurrency — EUR for ASML, TWD for TSM),
//      while market cap and EV are USD. Non-USD fundamentals are
//      converted at the Yahoo FX quote (<CCY>USD=X) before any
//      multiple is computed; with no FX rate they are quarantined
//      rather than mixed (TSM's P/S read 0.42× on mixed units).
//   3. NTM anchor plausibility: NTM consensus revenue must sit
//      within [0.5, 8.0]× reported TTM revenue. Audited legitimate
//      range: 0.93× (KO) to 6.95× (NBIS — a sourced hypergrowth
//      consensus; IREN 5.68×). Below 0.5× the anchor implies a
//      collapse no consensus supports; above 8× it outruns every
//      corroborating figure on the board.
//   4. Forward-multiple sanity: a computed EV / fwd sales outside
//      [0.25, 60] is quarantined together with its anchor (the
//      anchor is nulled too, so the live recompute cannot
//      resurrect the multiple between refreshes). Audited
//      legitimate range: 0.86× (CLS) to 33.75× (PLTR); ASML's
//      broken 561× fails on this leg alone.
// Every quarantine is logged (console + the refresh log note).
// ---------------------------------------------------------------------------
const EV_MCAP_MIN = 0.4;
const EV_MCAP_MAX = 4.0;
const NTM_TTM_MIN = 0.5;
const NTM_TTM_MAX = 8.0;
const EV_FWD_MIN = 0.25;
const EV_FWD_MAX = 60;

function evPassesIntegrity(ev: number | null, mcap: number | null): boolean {
  if (ev == null || mcap == null || ev <= 0 || mcap <= 0) return false;
  const ratio = ev / mcap;
  return ratio >= EV_MCAP_MIN && ratio <= EV_MCAP_MAX;
}

type ValuationGateFields = {
  netDebt: number | null;
  totalRevenue: number | null;
  revenueForward: number | null;
  evSales: number | null;
  evEbitda: number | null;
  evSalesForward: number | null;
  priceSales: number | null;
  priceSalesForward: number | null;
};

// Serve-time mirror of the fetch gate, run over STORED fields
// before any live recompute: a row written before the gate existed
// (ASML's stored net debt is $31.28T) must render n/a, not the
// failed multiple, until the next full refresh replaces it. The
// checks use the stored multiples' own internal coherence —
// EV/Sales ÷ P/S is EV ÷ market cap at the stored anchor — so
// they do not drift with the live price. The EV/cap serve bounds
// ([0.35, 5.0]) are slightly wider than the fetch gate's because a
// stored pair can mix two quote sources for a few names (CRWV's
// cap counts both share classes in one source, not the other);
// ASML (55×) and TSM (6.6×) fail at any sane bound, and a trailing
// EV/S above 100× (legitimate board maximum: CIFR 56×) or a P/S
// below 0.5× (the currency-mix signature; legitimate minimum:
// UNH 0.81×) is quarantined on its own.
function quarantineStoredValuation<F extends ValuationGateFields>(f: F): F {
  const out = { ...f };
  const evCoherent =
    out.evSales == null
      ? true
      : out.priceSales == null || out.priceSales <= 0
        ? out.evSales <= 100
        : out.evSales / out.priceSales >= 0.35 && out.evSales / out.priceSales <= 5.0 && out.evSales <= 100;
  if (!evCoherent) {
    out.netDebt = null;
    out.evSales = null;
    out.evEbitda = null;
    out.evSalesForward = null;
  }
  if (out.priceSales != null && out.priceSales < 0.5) {
    // The TTM revenue denominator itself is unit-suspect (a P/S
    // under 0.5× on this board is the mixed-currency signature —
    // TSM stored 0.42× on TWD revenue against a USD cap). Null it
    // too, or the live recompute rebuilds the same bad P/S from
    // market cap ÷ revenue on every serve / poll.
    out.priceSales = null;
    out.priceSalesForward = null;
    out.totalRevenue = null;
  }
  if (out.revenueForward != null && out.totalRevenue != null && out.totalRevenue > 0) {
    const ratio = out.revenueForward / out.totalRevenue;
    if (ratio < NTM_TTM_MIN || ratio > NTM_TTM_MAX) {
      out.revenueForward = null;
      out.evSalesForward = null;
      out.priceSalesForward = null;
    }
  }
  if (out.evSalesForward != null && (out.evSalesForward < EV_FWD_MIN || out.evSalesForward > EV_FWD_MAX)) {
    out.evSalesForward = null;
    out.priceSalesForward = null;
  }
  return out;
}

// ---------------------------------------------------------------------------
// Forward sales (NTM) + own-history average EV/S — the 2026-11-13 fix.
// Ani, verbatim: "google ai says different for iren valuation as 2.4x
// forward sales while historical avg is 5.4x" — the trailing-only
// EV/S headline (IREN ~21.5× on $695M TTM revenue) made a ramping
// name look far more expensive than the forward picture. Every
// multiple on the board now carries its basis label; the headline
// is EV / fwd sales (enterprise value — the one metric that counts
// debt; P/S hides it, e.g. CRWV's ~$62B net debt), stated
// Google-AI-style against the stock's OWN historical average EV/S,
// and peer medians are computed on the identical basis as the
// headline (never mixed). Companion EV / fwd EBITDA is omitted:
// no available source carries an NTM EBITDA consensus (Yahoo's
// earningsTrend holds EPS + revenue estimates only, probed
// 2026-11-13), so it is left out rather than fabricated.
//
// NTM consensus revenue, from Yahoo's earningsTrend (the same crumb
// flow as the other multiples): the next four quarters are anchored
// on the two DIRECT quarterly consensus estimates (0q, +1q); the
// rest of the current fiscal year comes from the current-year (0y)
// consensus total minus the quarters already reported (quarterly
// income statements) and the two estimates; any quarters still
// needed from next fiscal year use the next-year (+1y) consensus
// total ÷ 4. Reliability gate: every estimate used must carry ≥2
// analysts, every remainder that actually enters the sum must be
// positive (a remainder with no quarters left is unused and does
// not veto), and the fiscal-year end must sit in the coming year.
// Anything less → null → the UI shows "n/a"; no figure is invented.
// ---------------------------------------------------------------------------
function ntmRevenueFromTrend(trend: unknown, actuals: { endMs: number; rev: number }[], todayMs: number): number | null {
  if (!Array.isArray(trend)) return null;
  type Est = { avg: number; analysts: number; endMs: number };
  const byPeriod = new Map<string, Est>();
  for (const t of trend as Record<string, unknown>[]) {
    const period = typeof t?.period === "string" ? t.period : null;
    const endDate = typeof t?.endDate === "string" ? t.endDate : null;
    const re = t?.revenueEstimate as { avg?: { raw?: unknown }; numberOfAnalysts?: { raw?: unknown } } | undefined;
    const avg = typeof re?.avg?.raw === "number" ? re.avg.raw : null;
    const analysts = typeof re?.numberOfAnalysts?.raw === "number" ? re.numberOfAnalysts.raw : null;
    const endMs = endDate ? Date.parse(`${endDate}T00:00:00Z`) : NaN;
    if (!period || avg == null || analysts == null || !Number.isFinite(endMs)) continue;
    byPeriod.set(period, { avg, analysts, endMs });
  }
  const q0 = byPeriod.get("0q");
  const q1 = byPeriod.get("+1q");
  const y0 = byPeriod.get("0y");
  const y1 = byPeriod.get("+1y");
  if (!q0 || !q1 || !y0 || !y1) return null;
  if ([q0, q1, y0, y1].some((e) => e.avg <= 0 || e.analysts < 2)) return null;
  const DAY = 86400000;
  // The current fiscal year must end in the coming year — a stale
  // trend (year already over) is not a forward figure.
  if (y0.endMs < todayMs - 45 * DAY || y0.endMs > todayMs + 400 * DAY) return null;
  // Quarters of the current fiscal year already reported before the
  // 0q estimate's quarter: actuals inside the fiscal window, ending
  // before 0q, consecutive with no gaps.
  const elapsed = actuals
    // Strictly inside the current fiscal year: a quarter ending
    // more than ~350 days before the fiscal year-end belongs to
    // the PRIOR fiscal year (its last quarter ends on the same
    // calendar day a year earlier) and must not be counted as an
    // elapsed quarter of this one — that off-by-one-FY inclusion
    // broke the arithmetic for June/December year-ends.
    .filter((a) => a.endMs > y0.endMs - 350 * DAY && a.endMs < q0.endMs - 20 * DAY)
    .sort((a, b) => a.endMs - b.endMs);
  if (elapsed.length > 3) return null;
  for (let i = 1; i < elapsed.length; i++) {
    const gap = (elapsed[i]!.endMs - elapsed[i - 1]!.endMs) / DAY;
    if (gap < 60 || gap > 130) return null;
  }
  if (elapsed.length > 0) {
    const gap = (q0.endMs - elapsed[elapsed.length - 1]!.endMs) / DAY;
    if (gap < 60 || gap > 130) return null;
  }
  const sumActuals = elapsed.reduce((a, b) => a + b.rev, 0);
  // Revenue of the current fiscal year still to come after 0q, and
  // how many quarters that is. A remainder is only validated when
  // it is actually USED (its quarter count > 0): when the fiscal
  // year is already fully covered by reported quarters + the two
  // direct estimates, the leftover difference between the annual
  // consensus and the quarterly path never enters the NTM sum, so
  // it must not veto it (CRWV's annual consensus runs ahead of its
  // own quarterly path — the direct quarterly estimates are the
  // better-sourced figures for the quarters they cover).
  const remAfterQ0 = y0.avg - sumActuals - q0.avg;
  const nRemAfterQ0 = 4 - elapsed.length - 1;
  if (nRemAfterQ0 < 0) return null;
  if (nRemAfterQ0 > 0 && remAfterQ0 <= 0) return null;
  const fy1PerQuarter = y1.avg / 4;
  // Which fiscal year +1q belongs to is decided by the DISTANCE
  // from 0q's end to the fiscal year-end, not by +1q's stated end
  // date: Yahoo sometimes repeats 0q's end date on +1q (CRWV,
  // probed 2026-11-13: both read 2026-12-31), which would file the
  // next fiscal year's first quarter inside the current one and
  // break the arithmetic. If 0q ends within ~a quarter of the
  // year-end, +1q is next fiscal year's first quarter; if 0q
  // itself ends after the year-end, the trend is inconsistent.
  if (q0.endMs > y0.endMs + 20 * DAY) return null;
  if (y0.endMs - q0.endMs <= 45 * DAY) {
    // +1q is already the first quarter of next fiscal year.
    const nFy1 = 2 - nRemAfterQ0;
    if (nFy1 < 0) return null;
    const ntm = q0.avg + (nRemAfterQ0 > 0 ? remAfterQ0 : 0) + q1.avg + nFy1 * fy1PerQuarter;
    return ntm > 0 ? ntm : null;
  }
  {
    // +1q still inside the current fiscal year.
    const remAfterQ1 = remAfterQ0 - q1.avg;
    const nRemAfterQ1 = nRemAfterQ0 - 1;
    if (nRemAfterQ1 < 0) return null;
    if (nRemAfterQ1 > 0 && remAfterQ1 <= 0) return null;
    const nFy1 = 4 - 2 - nRemAfterQ1;
    if (nFy1 < 0) return null;
    const ntm = q0.avg + q1.avg + (nRemAfterQ1 > 0 ? remAfterQ1 : 0) + nFy1 * fy1PerQuarter;
    return ntm > 0 ? ntm : null;
  }
}

// ---------------------------------------------------------------------------
// Own-history average EV/S from SEC EDGAR filings + Yahoo monthly
// closes. For each reported quarter: trailing-twelve-month revenue
// (EDGAR company facts — the revenue tag with the most usable
// calendar-quarter frames), shares outstanding at that quarter
// (dei EntityCommonStockSharesOutstanding, falling back to the
// weighted diluted share count), total debt and cash from the
// balance-sheet facts, and the month-end close (Yahoo chart API,
// 6y monthly). EV at that quarter end = price × shares + debt
// (+ preferred / minority interest when the filings carry them)
// − cash; EV/S = EV ÷ TTM revenue. The average runs over the last
// 12 quarter ends (3 years where available; shorter filing
// histories produce a shorter span, labeled as such) and needs ≥4
// usable quarter-end points, else null → "n/a". Sources probed
// live 2026-11-13:
// EDGAR company facts return IREN quarterly revenue frames back
// years, share counts and balance-sheet debt/cash per quarter;
// Yahoo quoteSummary's own balance-sheet history is stripped to
// dates only, which is why this comes from EDGAR. Foreign private
// issuers and ETFs often have no usable US-GAAP series — they
// honestly land on null.
// Gap audit 2026-11-13 (17 non-ETF names sat at n/a): filers
// migrate between EDGAR tags over time, so revenue is the merged
// framed ∪ duration series of whichever candidate tag reaches the
// latest quarter end, cash walks a three-tag chain, balance-sheet
// items carry forward up to 200 days to the filer's last reported
// value, a one-legged debt sum yields to a reported combined
// total, and a filer with no nonzero debt reported within a year
// of the quarter end reads as debt-free (debt 0) rather than
// missing. Two late finds closed JPM (bank revenue tag
// RevenuesNetOfInterestExpense) and XOM (CIK override — see
// CIK_OVERRIDES below). Names that still land on null: only the
// 20-F annual-only foreign filers (TSM, ASML, NBIS) — EDGAR
// companyfacts carries no usable quarterly US-GAAP series for
// them, so a quarterly EV/S history cannot be built honestly.
// ---------------------------------------------------------------------------
const SEC_UA = "Muse Dashboard research@example.com";
let secCikCache: Map<string, string> | null = null;

async function secCikMap(): Promise<Map<string, string> | null> {
  if (secCikCache) return secCikCache;
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 20000);
    try {
      const res = await fetch("https://www.sec.gov/files/company_tickers.json", {
        headers: { "User-Agent": SEC_UA },
        signal: ctrl.signal,
      });
      if (!res.ok) return null;
      const body = (await res.json()) as Record<string, { cik_str?: number; ticker?: string }>;
      const map = new Map<string, string>();
      for (const row of Object.values(body)) {
        if (row.ticker && typeof row.cik_str === "number") map.set(row.ticker, String(row.cik_str).padStart(10, "0"));
      }
      if (map.size === 0) return null;
      secCikCache = map;
      return map;
    } finally {
      clearTimeout(timer);
    }
  } catch {
    return null;
  }
}

async function fetchMonthlyCloses(ticker: string): Promise<{ ms: number; close: number }[]> {
  for (const host of ["query2.finance.yahoo.com", "query1.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 15000);
      try {
        const res = await fetch(`https://${host}/v8/finance/chart/${encodeURIComponent(ticker)}?range=6y&interval=1mo`, {
          headers: { "User-Agent": YAHOO_UA },
          signal: ctrl.signal,
        });
        if (!res.ok) continue;
        const body = (await res.json()) as {
          chart?: { result?: { timestamp?: number[]; indicators?: { quote?: { close?: (number | null)[] }[] } }[] };
        };
        const r = body?.chart?.result?.[0];
        const ts = r?.timestamp ?? [];
        const closes = r?.indicators?.quote?.[0]?.close ?? [];
        const out: { ms: number; close: number }[] = [];
        for (let i = 0; i < ts.length; i++) {
          const c = closes[i];
          if (typeof ts[i] === "number" && typeof c === "number" && c > 0) out.push({ ms: ts[i]! * 1000, close: c });
        }
        if (out.length > 0) return out;
      } finally {
        clearTimeout(timer);
      }
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return [];
}

// CIK overrides where SEC's company_tickers.json maps a ticker to
// a registrant other than the operating company whose filings carry
// the history. XOM: the file maps it to CIK 2115436 (ExxonMobil
// Holdings Corp, a 2025 registrant whose companyfacts carry only
// 2025–26 data); the operating company — Exxon Mobil Corporation,
// CIK 34088, referenced by the accession numbers inside the
// holdings entity's own facts — carries the full quarterly history.
const CIK_OVERRIDES: Record<string, string> = { XOM: "0000034088" };

type EvHistPoint = { date: string; evSales: number; ttmRevenue: number; netDebt: number; shares: number };
type EvHistSeries = { avg: number | null; quarters: number; points: EvHistPoint[] };

async function fetchEvHistSeries(ticker: string): Promise<EvHistSeries | null> {
  const cikMap = await secCikMap();
  const cik = CIK_OVERRIDES[ticker] ?? cikMap?.get(ticker);
  if (!cik) return null;
  let facts: Record<string, unknown> | null = null;
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 25000);
    try {
      const res = await fetch(`https://data.sec.gov/api/xbrl/companyfacts/CIK${cik}.json`, {
        headers: { "User-Agent": SEC_UA },
        signal: ctrl.signal,
      });
      if (!res.ok) return null;
      facts = (await res.json()) as Record<string, unknown>;
    } finally {
      clearTimeout(timer);
    }
  } catch {
    return null;
  }
  const DAY = 86400000;
  type FactPt = { start?: string; end?: string; val?: number; form?: string; filed?: string; frame?: string };
  const units = (taxonomy: string, tag: string, unit: string): FactPt[] => {
    const t = (facts as { facts?: Record<string, Record<string, { units?: Record<string, FactPt[]> }>> })?.facts?.[taxonomy]?.[tag];
    return t?.units?.[unit] ?? [];
  };
  // Quarterly revenue: calendar-quarter frames are EDGAR's own
  // clean quarterly values; fall back to ~3-month duration entries
  // (latest filing wins per end date) when frames are sparse.
  const REV_TAGS = [
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "SalesRevenueGoodsNet",
    // Regulated utilities (NEE) report operating revenue under
    // their own tag once the generic ones go stale.
    "RegulatedAndUnregulatedOperatingRevenue",
    // Banks present revenue net of interest expense (JPM) — the
    // standard bank top line; non-banks never report this tag.
    "RevenuesNetOfInterestExpense",
  ];
  // Full-history extension (2026-11-13, Ani: the fair-value lines
  // "dont go back to all of irens history. they need to for all
  // stocks"). The framed/duration QUARTER series above starts late
  // for two whole classes of filer: (1) names that reported under
  // IFRS as foreign private issuers before redomiciling — IREN's
  // us-gaap quarters start Sep 2024, but its ifrs-full Revenue
  // spans (20-F / 6-K, USD) run back to FY2020 and agree with the
  // us-gaap figures to the dollar where they overlap (FY2023:
  // $75,509k in both); (2) filers whose early reporting is
  // cumulative only (half-year / nine-month / year-to-date spans),
  // where individual quarters and trailing-twelve-month totals
  // exist only as exact differences / partitions of reported
  // spans. So revenue is now built from the filer's reported
  // PERIOD SPANS (60–420 days: quarters, halves, nine-month and
  // YTD cumulatives, fiscal years) across every candidate source:
  // the winning source (latest quarter end, most quarters breaks
  // a tie — the gap-audit rule) seeds the pool, any other source
  // that AGREES with the pool on at least one identical span
  // (same start+end, value within 1% — proof it is the same top
  // line in the same currency) merges in, missing quarters are
  // derived by exact span differences iterated to a fixpoint
  // (annual − 9M = Q4, 9M − H1 = Q3, H1 − Q1 = Q2 — the old Q4
  // derivation is the special case), and a TTM total is accepted
  // from a 4-quarter sum, a reported fiscal-year span, or an
  // exact partition of the trailing year into reported spans
  // (e.g. IREN Dec 2023 = Mar-23 qtr + Jun-23 qtr + H1 FY24).
  // Nothing is interpolated: a quarter end whose TTM cannot be
  // assembled from reported spans stays missing. USD units only,
  // exactly as before — non-USD IFRS filers (TSM TWD, ASML EUR)
  // still land on null rather than a mixed-currency EV.
  const REV_SOURCES: { taxonomy: string; tag: string }[] = [
    ...REV_TAGS.map((tag) => ({ taxonomy: "us-gaap", tag })),
    { taxonomy: "ifrs-full", tag: "Revenue" },
  ];
  type RevSpan = { startMs: number; endMs: number; val: number };
  const spanKey = (s: number, e: number): string => `${s}|${e}`;
  const spansOf = (taxonomy: string, tag: string): Map<string, RevSpan> => {
    const raw = new Map<string, { val: number; filed: string; startMs: number; endMs: number }>();
    for (const p of units(taxonomy, tag, "USD")) {
      if (typeof p.val !== "number" || p.val <= 0 || !p.start || !p.end) continue;
      const startMs = Date.parse(`${p.start}T00:00:00Z`);
      const endMs = Date.parse(`${p.end}T00:00:00Z`);
      const dur = (endMs - startMs) / DAY;
      if (dur < 60 || dur > 420) continue;
      const k = spanKey(startMs, endMs);
      const prev = raw.get(k);
      if (!prev || (p.filed ?? "") >= prev.filed) raw.set(k, { val: p.val, filed: p.filed ?? "", startMs, endMs });
    }
    return new Map([...raw.values()].map((s) => [spanKey(s.startMs, s.endMs), { startMs: s.startMs, endMs: s.endMs, val: s.val }]));
  };
  // A source's direct quarters: calendar-quarter frames UNION
  // ~3-month duration entries (framed value wins a tie) — the
  // pre-extension series, unchanged.
  const quartersOf = (taxonomy: string, tag: string): Map<number, number> => {
    const byEnd = new Map<number, { rev: number; filed: string }>();
    for (const p of units(taxonomy, tag, "USD")) {
      if (typeof p.val !== "number" || p.val <= 0 || !p.end) continue;
      if (p.start) {
        const dur = (Date.parse(`${p.end}T00:00:00Z`) - Date.parse(`${p.start}T00:00:00Z`)) / DAY;
        if (dur >= 75 && dur <= 120) {
          const endMs = Date.parse(`${p.end}T00:00:00Z`);
          const prev = byEnd.get(endMs);
          if (!prev || (p.filed ?? "") >= prev.filed) byEnd.set(endMs, { rev: p.val, filed: p.filed ?? "" });
        }
      }
      if (p.frame && /^CY\d{4}Q[1-4]$/.test(p.frame)) {
        const endMs = Date.parse(`${p.end}T00:00:00Z`);
        byEnd.set(endMs, { rev: p.val!, filed: p.filed ?? "" });
      }
    }
    return new Map([...byEnd.entries()].map(([endMs, v]) => [endMs, v.rev]));
  };
  let pool: Map<string, RevSpan> | null = null;
  let directQuarters: Map<number, number> | null = null;
  {
    let bestLatest = -1;
    let bestCount = -1;
    for (const src of REV_SOURCES) {
      const q = quartersOf(src.taxonomy, src.tag);
      if (q.size === 0) continue;
      const latest = Math.max(...q.keys());
      if (latest > bestLatest || (latest === bestLatest && q.size > bestCount)) {
        bestLatest = latest;
        bestCount = q.size;
        directQuarters = q;
        pool = spansOf(src.taxonomy, src.tag);
      }
    }
    // Annual-only fallback: a filer with no reported quarters at
    // all (NBIS — 20-F annuals only) still seeds a pool from its
    // fiscal-year spans when no quarterly source exists, so its
    // year-end TTM points can form. The points gate below decides
    // how much of a series that makes (NBIS: Dec 2024 + Dec 2025,
    // the whole of its traded life since relisting).
    if (!pool) {
      let bestA: { spans: Map<string, RevSpan>; latest: number; count: number } | null = null;
      for (const src of REV_SOURCES) {
        const spans = spansOf(src.taxonomy, src.tag);
        const annuals = [...spans.values()].filter((s) => {
          const d = (s.endMs - s.startMs) / DAY;
          return d >= 330 && d <= 400;
        });
        if (annuals.length === 0) continue;
        const latest = Math.max(...annuals.map((s) => s.endMs));
        if (!bestA || latest > bestA.latest || (latest === bestA.latest && annuals.length > bestA.count))
          bestA = { spans, latest, count: annuals.length };
      }
      if (bestA) {
        pool = bestA.spans;
        directQuarters = new Map();
      }
    }
    if (pool && directQuarters) {
      for (const src of REV_SOURCES) {
        const spans = spansOf(src.taxonomy, src.tag);
        if (spans.size === 0) continue;
        let agrees = false;
        for (const [k, s] of spans) {
          const w = pool.get(k);
          if (w && Math.abs(w.val - s.val) / Math.max(w.val, s.val) <= 0.01) {
            agrees = true;
            break;
          }
        }
        if (!agrees) continue;
        for (const [k, s] of spans) if (!pool.has(k)) pool.set(k, s);
        for (const [endMs, rev] of quartersOf(src.taxonomy, src.tag)) if (!directQuarters.has(endMs)) directQuarters.set(endMs, rev);
      }
    }
  }
  if (!pool || !directQuarters) return null;
  // Direct quarters that exist only as frames join the pool as
  // spans (start chained from the previous quarter end) so the
  // difference / partition machinery can use them.
  {
    const ends = [...directQuarters.keys()].sort((a, b) => a - b);
    for (let i = 0; i < ends.length; i++) {
      const endMs = ends[i]!;
      const hasSpan = [...pool.values()].some((s) => s.endMs === endMs && (s.endMs - s.startMs) / DAY >= 75 && (s.endMs - s.startMs) / DAY <= 120);
      if (hasSpan) continue;
      const startMs = (i > 0 ? ends[i - 1]! + DAY : endMs - 91 * DAY);
      pool.set(spanKey(startMs, endMs), { startMs, endMs, val: directQuarters.get(endMs)! });
    }
  }
  // Derived quarters by exact span differences, to a fixpoint:
  // (a,c) − (a,b) is the quarter (b+1d, c); (a,c) − (b,c) is the
  // quarter (a, b−1d). Only quarter-length differences qualify.
  for (let pass = 0; pass < 4; pass++) {
    const spans = [...pool.values()];
    let added = false;
    for (const a of spans) {
      for (const b of spans) {
        if (a === b) continue;
        if (a.startMs === b.startMs && b.endMs < a.endMs) {
          const startMs = b.endMs + DAY;
          const dur = Math.round((a.endMs - b.endMs) / DAY);
          if (dur >= 75 && dur <= 121 && a.val - b.val > 0 && !pool.has(spanKey(startMs, a.endMs))) {
            pool.set(spanKey(startMs, a.endMs), { startMs, endMs: a.endMs, val: a.val - b.val });
            added = true;
          }
        }
        if (a.endMs === b.endMs && b.startMs > a.startMs) {
          const endMs = b.startMs - DAY;
          const dur = Math.round((b.startMs - a.startMs) / DAY);
          if (dur >= 75 && dur <= 121 && a.val - b.val > 0 && !pool.has(spanKey(a.startMs, endMs))) {
            pool.set(spanKey(a.startMs, endMs), { startMs: a.startMs, endMs, val: a.val - b.val });
            added = true;
          }
        }
      }
    }
    if (!added) break;
  }
  // The quarter series: every quarter-length pool span by end,
  // with the direct (framed / reported) value winning its end.
  const quarterMap = new Map<number, number>();
  for (const s of pool.values()) {
    const dur = (s.endMs - s.startMs) / DAY;
    if (dur >= 75 && dur <= 121 && !quarterMap.has(s.endMs)) quarterMap.set(s.endMs, s.val);
  }
  for (const [endMs, rev] of directQuarters) quarterMap.set(endMs, rev);
  const quarters: { endMs: number; rev: number }[] = [...quarterMap.entries()]
    .map(([endMs, rev]) => ({ endMs, rev }))
    .sort((a, b) => a.endMs - b.endMs);
  // Candidate EV/S point ends: every quarter end, plus every
  // fiscal-year span end (a year-end TTM is the annual itself,
  // even when an individual quarter of that year was never
  // reported separately — IREN's Jun 2022 point).
  const candidateEnds = new Set<number>(quarters.map((q) => q.endMs));
  for (const s of pool.values()) {
    const dur = (s.endMs - s.startMs) / DAY;
    if (dur >= 330 && dur <= 400) candidateEnds.add(s.endMs);
  }
  if (candidateEnds.size < 2) return null;
  // Trailing-twelve-month revenue at a quarter end, three honest
  // routes in order: a reported fiscal-year span ending there
  // (the audited TTM by definition); the 4-quarter sum (the
  // pre-extension rule, gaps checked); an exact partition of the
  // trailing year into reported spans, walked backwards from the
  // end (annual → halves → quarters, largest first), total
  // length 330–400 days.
  const spansByEnd = new Map<number, RevSpan[]>();
  for (const s of pool.values()) {
    const list = spansByEnd.get(s.endMs) ?? [];
    list.push(s);
    spansByEnd.set(s.endMs, list);
  }
  const coverBack = (curEnd: number, accDays: number, accVal: number, depth: number, memo: Set<string>): number | null => {
    if (accDays >= 330 && accDays <= 400) return accVal;
    if (accDays > 400 || depth > 5) return null;
    const memoKey = `${curEnd}|${accDays}`;
    if (memo.has(memoKey)) return null;
    memo.add(memoKey);
    const cands = (spansByEnd.get(curEnd) ?? [])
      .filter((s) => {
        const dur = Math.round((s.endMs - s.startMs) / DAY) + 1;
        return dur >= 60 && accDays + dur <= 400;
      })
      .sort((x, y) => y.endMs - y.startMs - (x.endMs - x.startMs));
    for (const s of cands) {
      const dur = Math.round((s.endMs - s.startMs) / DAY) + 1;
      const r = coverBack(s.startMs - DAY, accDays + dur, accVal + s.val, depth + 1, memo);
      if (r != null) return r;
    }
    return null;
  };
  const ttmAt = (endMs: number): number | null => {
    // A reported fiscal-year span ending here IS the trailing
    // twelve months by definition — the audited total wins over
    // any sum of quarterly vintages (IREN's FY23 quarters, drawn
    // from three different filing vintages, sum 1.7% off its
    // audited annual).
    for (const s of spansByEnd.get(endMs) ?? []) {
      const dur = (s.endMs - s.startMs) / DAY;
      if (dur >= 330 && dur <= 400) return s.val;
    }
    const idx = quarters.findIndex((q) => q.endMs === endMs);
    if (idx >= 3) {
      let ok = true;
      let ttm = 0;
      for (let j = idx - 3; j <= idx; j++) {
        ttm += quarters[j]!.rev;
        if (j > idx - 3) {
          const gap = (quarters[j]!.endMs - quarters[j - 1]!.endMs) / DAY;
          if (gap < 60 || gap > 130) ok = false;
        }
      }
      if (ok && ttm > 0) return ttm;
    }
    return coverBack(endMs, 0, 0, 0, new Set<string>());
  };
  // Shares outstanding per quarter (instant values, reported ~a
  // month after quarter end), with the weighted diluted count for
  // the same calendar quarter as fallback.
  const sharePts = units("dei", "EntityCommonStockSharesOutstanding", "shares")
    .filter((p) => typeof p.val === "number" && p.val > 0 && p.end)
    .map((p) => ({ endMs: Date.parse(`${p.end}T00:00:00Z`), val: p.val! }));
  const dilutedByFrame = new Map<string, number>();
  for (const p of units("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding", "shares")) {
    if (p.frame && /^CY\d{4}Q[1-4]$/.test(p.frame) && typeof p.val === "number" && p.val > 0) dilutedByFrame.set(p.frame, p.val);
  }
  // IFRS weighted-share frames (full-history extension): filers
  // that reported under IFRS before redomiciling carry their
  // quarterly weighted counts only there (IREN's CY2021Q4–
  // CY2024Q1 frames). Same frame key, same fallback role.
  for (const tag of ["WeightedAverageShares", "AdjustedWeightedAverageShares"]) {
    for (const p of units("ifrs-full", tag, "shares")) {
      if (p.frame && /^CY\d{4}Q[1-4]$/.test(p.frame) && typeof p.val === "number" && p.val > 0 && !dilutedByFrame.has(p.frame))
        dilutedByFrame.set(p.frame, p.val);
    }
  }
  // Duration-based weighted shares (full-history extension): a
  // weighted count whose reported period ENDS at the quarter end
  // (quarter span preferred over the fiscal-year span — IREN has
  // no dei counts before Oct 2025 and no Q2 frames, but its FY22 /
  // FY25 weighted diluted counts end exactly on those year ends).
  const weightedByEnd = new Map<number, { val: number; dur: number; filed: string }>();
  {
    const addWeighted = (taxonomy: string, tag: string) => {
      for (const p of units(taxonomy, tag, "shares")) {
        if (typeof p.val !== "number" || p.val <= 0 || !p.start || !p.end) continue;
        const dur = (Date.parse(`${p.end}T00:00:00Z`) - Date.parse(`${p.start}T00:00:00Z`)) / DAY;
        if (dur < 75 || dur > 400) continue;
        const endMs = Date.parse(`${p.end}T00:00:00Z`);
        const prev = weightedByEnd.get(endMs);
        if (!prev || dur < prev.dur || (dur === prev.dur && (p.filed ?? "") >= prev.filed)) weightedByEnd.set(endMs, { val: p.val, dur, filed: p.filed ?? "" });
      }
    };
    addWeighted("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding");
    addWeighted("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic");
    addWeighted("ifrs-full", "WeightedAverageShares");
    addWeighted("ifrs-full", "AdjustedWeightedAverageShares");
  }
  const frameOf = (endMs: number): string => {
    const d = new Date(endMs);
    return `CY${d.getUTCFullYear()}Q${Math.floor(d.getUTCMonth() / 3) + 1}`;
  };
  const sharesAt = (endMs: number): number | null => {
    let best: { dist: number; val: number } | null = null;
    for (const p of sharePts) {
      if (p.endMs < endMs - 15 * DAY || p.endMs > endMs + 75 * DAY) continue;
      const dist = Math.abs(p.endMs - (endMs + 30 * DAY));
      if (!best || dist < best.dist) best = { dist, val: p.val };
    }
    if (best) return best.val;
    const framed = dilutedByFrame.get(frameOf(endMs));
    if (framed != null) return framed;
    for (const [e, w] of weightedByEnd) {
      if (Math.abs(e - endMs) <= 3 * DAY) return w.val;
    }
    return null;
  };
  // Balance-sheet instants (debt / cash / preferred / minority) —
  // reported AS OF the quarter end itself, so the match window hugs
  // the quarter end. Zero is a real value (a debt-free filer reports
  // 0); a tag that never appears leaves its series empty.
  const instantSeries = (tag: string, taxonomy = "us-gaap"): { endMs: number; val: number }[] => {
    const byEnd = new Map<number, { val: number; filed: string }>();
    for (const p of units(taxonomy, tag, "USD")) {
      if (typeof p.val !== "number" || p.val < 0 || !p.end) continue;
      const endMs = Date.parse(`${p.end}T00:00:00Z`);
      const prev = byEnd.get(endMs);
      if (!prev || (p.filed ?? "") >= prev.filed) byEnd.set(endMs, { val: p.val, filed: p.filed ?? "" });
    }
    return [...byEnd.entries()].map(([endMs, v]) => ({ endMs, val: v.val }));
  };
  // Two balance-sheet lookups, kept strictly separate: a value
  // REPORTED at the quarter end always beats a carried one, across
  // every tag — a stale carried total must never shadow an exact
  // current figure from another tag (IREN's annual LongTermDebt,
  // carried, vs its convertible notes reported that very quarter).
  const atWindow = (series: { endMs: number; val: number }[], endMs: number): number | null => {
    let best: { dist: number; val: number } | null = null;
    for (const p of series) {
      if (p.endMs < endMs - 50 * DAY || p.endMs > endMs + 15 * DAY) continue;
      const dist = Math.abs(p.endMs - endMs);
      if (!best || dist < best.dist) best = { dist, val: p.val };
    }
    return best?.val ?? null;
  };
  // Carry-forward: a balance-sheet item persists until the filer
  // reports it again, so when nothing was reported in the window
  // (a filer skipped the tag for a quarter or two — WULF's 2025
  // debt ends, CDNS's new notes), the filer's LAST reported value
  // within the prior 200 days is the honest read. Never carried
  // from the future, never across more than ~2 quarters.
  const atCarried = (series: { endMs: number; val: number }[], endMs: number): number | null => {
    let carried: { endMs: number; val: number } | null = null;
    for (const p of series) {
      if (p.endMs > endMs + 15 * DAY || p.endMs < endMs - 200 * DAY) continue;
      if (!carried || p.endMs > carried.endMs) carried = p;
    }
    return carried?.val ?? null;
  };
  const atQuarterEnd = (series: { endMs: number; val: number }[], endMs: number): number | null =>
    atWindow(series, endMs) ?? atCarried(series, endMs);
  const firstAt = (
    list: { endMs: number; val: number }[][],
    endMs: number,
    fn: (s: { endMs: number; val: number }[], e: number) => number | null,
  ): number | null => {
    for (const s of list) {
      const v = fn(s, endMs);
      if (v != null) return v;
    }
    return null;
  };
  const debtCurrentS = instantSeries("DebtCurrent");
  const debtNoncurrentS = instantSeries("LongTermDebtNoncurrent");
  const debtLtdCurrentS = instantSeries("LongTermDebtCurrent");
  // Total-debt candidates in priority order — exactly ONE source is
  // used per quarter end, never a sum across tags (the annual
  // LongTermDebt figure already includes what the converts tag
  // carries quarterly for names like IREN, whose debt is mostly
  // convertible notes reported quarterly under their own tag and
  // only annually under LongTermDebt*). The combined-amount tag
  // leads: GE reports its whole debt stack under it quarterly while
  // its noncurrent component tag is absent.
  const debtTotalSeries = [
    instantSeries("DebtLongtermAndShorttermCombinedAmount"),
    instantSeries("LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"),
    instantSeries("LongTermDebt"),
    instantSeries("ConvertibleNotesPayable"),
    // IREN's converts sit under the long-term tag in its annual
    // filings (a reported 0 at Jun 2024 — before the Dec 2024
    // issuance — is what lets its Jun 2024 point resolve).
    instantSeries("ConvertibleLongTermNotesPayable"),
    instantSeries("LongTermNotesPayable"),
    instantSeries("NotesPayable"),
    instantSeries("LongtermBorrowings"),
    // IFRS total borrowings (full-history extension): the only
    // debt line IREN reported in its 20-F / 6-K years.
    instantSeries("Borrowings", "ifrs-full"),
  ];
  const allDebtSeries = [debtCurrentS, debtNoncurrentS, debtLtdCurrentS, ...debtTotalSeries];
  // Cash tag chain — filers migrate here too (gap audit 2026-11-13):
  // SLB moved to plain "Cash" in 2016; PG and GE moved to the
  // combined cash + restricted-cash line (the ASU 2016-18 ending
  // cash total) around 2018–2020, which is exactly where their
  // carrying-value series stop. First tag with a value at the
  // quarter end wins.
  const cashSeries = [
    instantSeries("CashAndCashEquivalentsAtCarryingValue"),
    instantSeries("Cash"),
    instantSeries("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"),
    // IFRS cash (full-history extension): reported at every
    // quarter end of IREN's 20-F / 6-K years, where the us-gaap
    // carrying-value series has not started yet.
    instantSeries("CashAndCashEquivalents", "ifrs-full"),
  ];
  const prefS = instantSeries("PreferredStockValue");
  const minorityS = instantSeries("MinorityInterest");
  const netDebtAt = (endMs: number): number | null => {
    // Debt selection, in strict order (reported-at-the-quarter
    // values before carried ones, complete figures before partial):
    // 1. both component legs reported in the window — their sum;
    // 2. a total reported in the window (a one-legged sum
    //    understates the stack — GE: current leg only, noncurrent
    //    tag absent, combined total present);
    // 3. a one-legged window sum, upgraded to a CARRIED total when
    //    one exists (MU reports only its current portion quarterly;
    //    its total is annual — the carried total is far truer than
    //    the current portion alone);
    // 4. carried components, then a carried total (WULF's skipped
    //    2025 debt quarters, CDNS's sparse new notes).
    // DebtCurrent and LongTermDebtCurrent are the same current leg
    // under two names — one or the other, never both.
    const dcW = atWindow(debtCurrentS, endMs) ?? atWindow(debtLtdCurrentS, endMs);
    const dncW = atWindow(debtNoncurrentS, endMs);
    const compW = dcW != null || dncW != null ? (dcW ?? 0) + (dncW ?? 0) : null;
    const windowTotal = firstAt(debtTotalSeries, endMs, atWindow);
    const carriedTotal = firstAt(debtTotalSeries, endMs, atCarried);
    let debt: number | null;
    if (compW != null && dcW != null && dncW != null) debt = compW;
    else if (windowTotal != null) debt = windowTotal;
    else if (compW != null) debt = carriedTotal ?? compW;
    else {
      const dcC = atCarried(debtCurrentS, endMs) ?? atCarried(debtLtdCurrentS, endMs);
      const dncC = atCarried(debtNoncurrentS, endMs);
      const compC = dcC != null || dncC != null ? (dcC ?? 0) + (dncC ?? 0) : null;
      debt = compC ?? carriedTotal;
    }
    // Cash: the whole tag chain on reported values first, then the
    // whole chain carried — a carried value from an earlier tag
    // never shadows a reported value from a later one.
    const cash = firstAt(cashSeries, endMs, atWindow) ?? firstAt(cashSeries, endMs, atCarried);
    if (debt == null && cash != null) {
      // Debt-free read: no debt figure at this quarter end AND no
      // nonzero debt reported within a year either way — the filer
      // genuinely carries no debt (ANET, CRDO, ARM and PLTR in their
      // debt-free years). A levered filer reports debt at least
      // annually, so the ±370-day scan keeps this from ever zeroing
      // a name that actually owes.
      let anyDebtNear = false;
      for (const s of allDebtSeries) {
        for (const p of s) {
          if (p.val > 0 && Math.abs(p.endMs - endMs) <= 370 * DAY) {
            anyDebtNear = true;
            break;
          }
        }
        if (anyDebtNear) break;
      }
      if (!anyDebtNear) debt = 0;
    }
    if (debt == null || cash == null) return null;
    return debt + (atQuarterEnd(prefS, endMs) ?? 0) + (atQuarterEnd(minorityS, endMs) ?? 0) - cash;
  };
  const monthly = await fetchMonthlyCloses(ticker);
  if (monthly.length === 0) return null;
  const priceAt = (endMs: number): number | null => {
    const d = new Date(endMs);
    const monthStart = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1);
    let fallback: number | null = null;
    for (const b of monthly) {
      if (b.ms === monthStart) return b.close;
      if (b.ms <= endMs + 40 * DAY) fallback = b.close;
    }
    return fallback;
  };
  // Quarter-end trailing EV/S points: TTM revenue at that
  // quarter end (see ttmAt — four-quarter sum, reported fiscal
  // year, or an exact span partition), and the quarter's EV needs
  // shares, price and net debt all present. Each point
  // keeps its fundamentals (TTM revenue / net debt / shares) so
  // the fair-value chart can invert the EV identity at that
  // quarter: fair price = (anchor multiple × TTM revenue −
  // net debt) ÷ shares.
  const points: EvHistPoint[] = [];
  for (const endMs of [...candidateEnds].sort((a, b) => a - b)) {
    const ttm = ttmAt(endMs);
    if (ttm == null || ttm <= 0) continue;
    const shares = sharesAt(endMs);
    const price = priceAt(endMs);
    const netDebt = netDebtAt(endMs);
    if (shares == null || price == null || netDebt == null) continue;
    const ev = price * shares + netDebt;
    if (!(ev > 0)) continue;
    const evs = ev / ttm;
    if (Number.isFinite(evs) && evs > 0)
      points.push({
        date: new Date(endMs).toISOString().slice(0, 10),
        evSales: Math.round(evs * 100) / 100,
        ttmRevenue: Math.round(ttm),
        netDebt: Math.round(netDebt),
        shares: Math.round(shares),
      });
  }
  // The SERIES (chart points) needs only ≥2 points — an annual-
  // only filer's two year-end steps still span its traded history
  // (NBIS). The own-history AVERAGE keeps its ≥4-point gate: with
  // fewer points the average is null (n/a), never a two-point mean
  // dressed up as a history average.
  if (points.length < 2) return null;
  const last = points.slice(-12);
  const avg = last.length >= 4 ? Math.round((last.reduce((a, b) => a + b.evSales, 0) / last.length) * 100) / 100 : null;
  return { avg, quarters: avg != null ? last.length : 0, points };
}

// Names whose EDGAR series was attempted by the detail-view lazy
// backfill and honestly does not exist (ETFs, 20-F filers) — the
// backfill does not re-fetch them on every open in this worker.
const lazyHistMissed = new Set<string>();
// Names whose stored series the detail view already tried to
// EXTEND once in this worker (full-history reconstruction — a
// series stored before it can start years after the name's price
// history). One attempt per name per worker session; the stored
// series is replaced only when the refetch reaches earlier or
// resolves more points.
const lazyHistExtendTried = new Set<string>();

async function fetchYahooValuations(tickers: string[], quarantines?: string[]): Promise<Map<string, ValuationData>> {
  const out = new Map<string, ValuationData>();
  const auth = await getYahooAuth();
  if (!auth) return out;
  const crumbQ = `crumb=${encodeURIComponent(auth.crumb)}`;
  const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
  const raw = (o: unknown): number | null =>
    o != null && typeof o === "object" && "raw" in o ? num((o as { raw?: unknown }).raw) : null;
  const pos = (v: number | null): number | null => (v != null && v > 0 ? v : null);
  const r2 = (v: number | null): number | null => (v == null ? null : Math.round(v * 100) / 100);

  // Batch quotes (25 symbols per call): trailing / forward P/E, TTM
  // EPS (the PEG gate), market cap (the P/S numerator), the quote's
  // own price (the live-recompute anchor), shares outstanding and
  // the FINANCIAL currency the name's statements are reported in
  // (the gate's currency leg — see the gate note above).
  const quotes = new Map<
    string,
    {
      peTrailing: number | null;
      peForward: number | null;
      epsTtm: number | null;
      marketCap: number | null;
      basePrice: number | null;
      shares: number | null;
      finCurrency: string | null;
    }
  >();
  for (let i = 0; i < tickers.length; i += 25) {
    const chunk = tickers.slice(i, i + 25);
    const body = (await yahooApi(`/v7/finance/quote?symbols=${chunk.map(encodeURIComponent).join(",")}&${crumbQ}`, auth)) as {
      quoteResponse?: { result?: Record<string, unknown>[] };
    } | null;
    for (const q of body?.quoteResponse?.result ?? []) {
      const sym = typeof q.symbol === "string" ? q.symbol : null;
      if (!sym) continue;
      quotes.set(sym, {
        peTrailing: pos(num(q.trailingPE)),
        peForward: pos(num(q.forwardPE)),
        epsTtm: num(q.epsTrailingTwelveMonths),
        marketCap: pos(num(q.marketCap)),
        basePrice: pos(num(q.regularMarketPrice)),
        shares: pos(num(q.sharesOutstanding)),
        finCurrency: typeof q.financialCurrency === "string" ? q.financialCurrency : null,
      });
    }
  }
  // FX rates for the non-USD financial currencies present (EUR for
  // ASML, TWD for TSM in this universe): one batch quote for
  // <CCY>USD=X per distinct currency, with the inverse quote as
  // fallback. A currency with no rate stays absent from the map and
  // fetchOne quarantines that name's currency-dependent figures.
  const fxRates = new Map<string, number>([["USD", 1]]);
  const fxNeeded = [...new Set([...quotes.values()].map((q) => q.finCurrency).filter((c): c is string => c != null && c !== "USD"))];
  if (fxNeeded.length > 0) {
    const fxBody = (await yahooApi(
      `/v7/finance/quote?symbols=${fxNeeded.map((c) => encodeURIComponent(`${c}USD=X`)).join(",")}&${crumbQ}`,
      auth,
    )) as { quoteResponse?: { result?: Record<string, unknown>[] } } | null;
    for (const q of fxBody?.quoteResponse?.result ?? []) {
      const sym = typeof q.symbol === "string" ? q.symbol : "";
      const rate = pos(num(q.regularMarketPrice));
      if (sym.endsWith("USD=X") && rate != null) fxRates.set(sym.slice(0, 3), rate);
    }
    for (const c of fxNeeded) {
      if (fxRates.has(c)) continue;
      const inv = (await yahooApi(`/v7/finance/quote?symbols=${encodeURIComponent(`USD${c}=X`)}&${crumbQ}`, auth)) as {
        quoteResponse?: { result?: Record<string, unknown>[] };
      } | null;
      const p = pos(num(inv?.quoteResponse?.result?.[0]?.regularMarketPrice));
      if (p != null) fxRates.set(c, 1 / p);
    }
  }
  // Per-ticker quoteSummary: EV multiples, PEG, margins, growth,
  // revenue (the P/S denominator).
  const fetchOne = async (ticker: string): Promise<void> => {
    const q = quotes.get(ticker);
    const body = (await yahooApi(
      `/v10/finance/quoteSummary/${encodeURIComponent(ticker)}?modules=defaultKeyStatistics,financialData,earningsTrend,incomeStatementHistoryQuarterly&${crumbQ}`,
      auth,
    )) as {
      quoteSummary?: {
        result?: {
          defaultKeyStatistics?: Record<string, unknown>;
          financialData?: Record<string, unknown>;
          earningsTrend?: { trend?: unknown };
          incomeStatementHistoryQuarterly?: { incomeStatementHistory?: { endDate?: { fmt?: string }; totalRevenue?: { raw?: unknown } }[] };
        }[];
      };
    } | null;
    const r = body?.quoteSummary?.result?.[0];
    // Own-history average EV/S (SEC EDGAR + monthly closes) — an
    // independent source, attempted even when Yahoo missed, so a
    // Yahoo outage doesn't blank the history read. The full
    // point-in-time series rides along for the fair-value chart.
    const hist = await fetchEvHistSeries(ticker).catch(() => null);
    if (!q && !r && !hist) return; // all sources missed — caller keeps stored values
    const ks = r?.defaultKeyStatistics ?? {};
    const fd = r?.financialData ?? {};
    const pegRaw = pos(raw(ks.pegRatio));
    const pm = raw(ks.profitMargins);
    const rg = raw(fd.revenueGrowth);
    const peForward = q?.peForward ?? pos(raw(ks.forwardPE));
    const evEbitdaRaw = pos(raw(ks.enterpriseToEbitda));
    const basePrice = q?.basePrice ?? pos(raw(fd.currentPrice));
    const shares = q?.shares ?? pos(raw(ks.sharesOutstanding)) ?? (q?.marketCap != null && basePrice != null ? q.marketCap / basePrice : null);
    const mcapAnchor = q?.marketCap ?? (basePrice != null && shares != null ? basePrice * shares : null);
    // --- Validation gate (see the gate note above): convert to
    // USD first, validate every input second, compute multiples
    // last. Statement figures are in the name's financial
    // currency; market cap / EV are USD. toUsd nulls a figure when
    // its currency has no FX rate — quarantined, never mixed.
    const finCurrency = q?.finCurrency ?? "USD";
    const fx = finCurrency === "USD" ? 1 : (fxRates.get(finCurrency) ?? null);
    const toUsd = (v: number | null): number | null => (v == null ? null : fx == null ? null : v * fx);
    const quarantine = (reason: string): void => {
      const msg = `${ticker}: ${reason}`;
      if (quarantines && !quarantines.includes(msg)) quarantines.push(msg);
      console.warn(`[valuation-gate] quarantined ${msg}`);
    };
    if (finCurrency !== "USD" && fx == null) quarantine(`no FX rate for ${finCurrency} — currency-dependent fundamentals withheld`);
    const totalRevenue = toUsd(pos(raw(fd.totalRevenue)));
    // EV selection: Yahoo's enterpriseValue is used only when it
    // passes the integrity gate against market cap. A failing EV
    // is rebuilt from the balance-sheet lines (total debt − total
    // cash, FX-converted) and re-gated; when neither passes, every
    // EV multiple is quarantined (null) while the P/S family —
    // which needs only market cap and revenue — still publishes.
    // Fundamentals for the live recompute: net debt is EV − market
    // cap; TTM EBITDA is implied by EV ÷ EV/EBITDA, falling back
    // to the statements' own EBITDA; forward EPS is implied by
    // anchor ÷ forward P/E.
    const yahooEv = pos(raw(ks.enterpriseValue));
    const totalDebtUsd = toUsd(pos(raw(fd.totalDebt)));
    const totalCashRaw = raw(fd.totalCash);
    const totalCashUsd = toUsd(totalCashRaw != null && totalCashRaw >= 0 ? totalCashRaw : null);
    let enterpriseValue: number | null = null;
    let evRebuilt = false;
    if (evPassesIntegrity(yahooEv, mcapAnchor)) {
      enterpriseValue = yahooEv;
    } else if (mcapAnchor != null && totalDebtUsd != null && totalCashUsd != null) {
      const rebuilt = mcapAnchor + totalDebtUsd - totalCashUsd;
      if (evPassesIntegrity(rebuilt, mcapAnchor)) {
        enterpriseValue = rebuilt;
        evRebuilt = true;
      }
    }
    if (enterpriseValue == null && (yahooEv != null || totalDebtUsd != null || totalCashUsd != null))
      quarantine("enterprise value failed integrity vs market cap and could not be rebuilt from debt/cash — EV multiples withheld");
    const netDebt = enterpriseValue != null && mcapAnchor != null ? enterpriseValue - mcapAnchor : null;
    const ebitda = enterpriseValue != null && evEbitdaRaw != null && !evRebuilt ? enterpriseValue / evEbitdaRaw : toUsd(pos(raw(fd.ebitda)));
    const evSales =
      enterpriseValue == null
        ? null
        : evRebuilt
          ? r2(totalRevenue != null ? enterpriseValue / totalRevenue : null)
          : r2(pos(raw(ks.enterpriseToRevenue)));
    const evEbitda =
      enterpriseValue == null
        ? null
        : evRebuilt
          ? r2(ebitda != null && ebitda > 0 ? enterpriseValue / ebitda : null)
          : r2(evEbitdaRaw);
    // NTM consensus revenue (see ntmRevenueFromTrend): reported
    // quarters from the quarterly income statements + the earnings
    // trend's quarterly / fiscal-year revenue estimates — all in
    // the financial currency, converted here, then gated against
    // the name's reported TTM revenue.
    const qActuals = (r?.incomeStatementHistoryQuarterly?.incomeStatementHistory ?? [])
      .map((s) => {
        const endMs = s.endDate?.fmt ? Date.parse(`${s.endDate.fmt}T00:00:00Z`) : NaN;
        const rev = typeof s.totalRevenue?.raw === "number" ? s.totalRevenue.raw : null;
        return Number.isFinite(endMs) && rev != null && rev > 0 ? { endMs, rev } : null;
      })
      .filter((a): a is { endMs: number; rev: number } => a != null);
    let revenueForward = toUsd(ntmRevenueFromTrend(r?.earningsTrend?.trend, qActuals, Date.now()));
    if (revenueForward != null && totalRevenue != null) {
      const ratio = revenueForward / totalRevenue;
      if (ratio < NTM_TTM_MIN || ratio > NTM_TTM_MAX) {
        quarantine(
          `NTM consensus revenue is ${ratio.toFixed(2)}× TTM revenue — outside [${NTM_TTM_MIN}, ${NTM_TTM_MAX}] — forward multiples withheld`,
        );
        revenueForward = null;
      }
    }
    let evSalesForward = r2(enterpriseValue != null && revenueForward != null ? enterpriseValue / revenueForward : null);
    let priceSalesForward = r2(mcapAnchor != null && revenueForward != null ? mcapAnchor / revenueForward : null);
    if (evSalesForward != null && (evSalesForward < EV_FWD_MIN || evSalesForward > EV_FWD_MAX)) {
      quarantine(`EV / fwd sales ${evSalesForward}× outside [${EV_FWD_MIN}, ${EV_FWD_MAX}] — forward multiples withheld`);
      evSalesForward = null;
      priceSalesForward = null;
      revenueForward = null;
    }
    out.set(ticker, {
      peTrailing: r2(q?.peTrailing ?? null),
      peForward: r2(peForward),
      peg: r2(pegRaw != null && q?.epsTtm != null && q.epsTtm > 0 ? pegRaw : null),
      priceSales: r2(q?.marketCap != null && totalRevenue != null ? q.marketCap / totalRevenue : null),
      evSales,
      evEbitda,
      profitMargin: pm != null ? Math.round(pm * 1000) / 10 : null,
      revenueGrowth: rg != null ? Math.round(rg * 1000) / 10 : null,
      valuationBasePrice: basePrice,
      sharesOutstanding: shares,
      netDebt,
      totalRevenue,
      ebitda,
      epsTtm: q?.epsTtm ?? null,
      epsForward: basePrice != null && peForward != null && peForward > 0 ? basePrice / peForward : null,
      // Forward sales: NTM consensus revenue from the earnings
      // trend + reported quarters (null when no reliable consensus
      // closes the arithmetic or the validation gate quarantines
      // it — never invented), EV / fwd sales at the anchor (the
      // gated enterprise value over the NTM revenue; the live
      // recompute rebuilds it as live cap + stored net debt), the
      // minor P/S (fwd) figure, and the EDGAR own-history EV/S
      // average.
      evSalesForward,
      priceSalesForward,
      revenueForward,
      evHistAvg: hist?.avg ?? null,
      evHistQuarters: hist?.quarters ?? null,
      evHistSeries: hist?.points ?? [],
    });
  };
  for (let i = 0; i < tickers.length; i += 8) {
    await Promise.all(tickers.slice(i, i + 8).map(fetchOne));
  }
  return out;
}

// ---------------------------------------------------------------------------
// Live valuations (Ani's follow-up, 2026-11-13: "do these valuations
// also get updated in realtime"). The stored multiples are fetched
// at the 8am/8pm full refresh, but every price-driven multiple is a
// function of price over a fundamental that only changes at filings
// — so between refreshes the multiples are recomputed from the LIVE
// price and the stored fundamentals:
//   market cap (live) = shares × live price
//   EV (live)         = market cap (live) + net debt
//   P/E               = live price ÷ TTM EPS        (EPS > 0 only)
//   forward P/E       = live price ÷ forward EPS
//   P/S               = market cap (live) ÷ TTM revenue
//   EV/Sales          = EV (live) ÷ TTM revenue
//   EV/EBITDA         = EV (live) ÷ TTM EBITDA
//   PEG               = stored PEG × live ÷ anchor (scales with P/E)
// Where a fundamental is missing (older rows, partial Yahoo reads)
// the multiple falls back to proportional scaling off the anchor
// price — exact for the P/E family, a close approximation for the
// EV family (it ignores the fixed net-debt offset) until the next
// full refresh stores the real fundamentals. A row with NO anchor
// is returned unchanged: its multiples stay at the last refresh's
// values rather than being scaled off an unknown base. Profit
// margin and revenue growth are not price-driven and never move.
// The sector medians / gaps / verdicts need no separate handling:
// buildPeerGroups runs over these live-adjusted snapshots, so the
// whole peer table moves together on the same basis.
// ---------------------------------------------------------------------------
function r2v(v: number | null): number | null {
  return v == null || !Number.isFinite(v) || v <= 0 ? null : Math.round(v * 100) / 100;
}

function applyLiveValuation(rawSnap: Snapshot): Snapshot {
  // Validation gate, serve-time mirror: quarantined stored fields
  // (a pre-gate row like ASML's $31.28T net debt) are nulled BEFORE
  // any recompute, so neither the early returns nor the live
  // scaling below can resurrect a failed multiple.
  const gated = quarantineStoredValuation(rawSnap);
  // 52-week range guard (2026-11-14, serve-time mirror of the
  // fetch-time repair in refreshDashboard): a stored range the
  // price sits more than 5% outside of is not the listed
  // instrument's USD range (CLS stored a $276.06 low under a
  // $240.34 price; TSM's stored range was TWD) — quarantine it to
  // n/a so an impossible range never renders, until the next full
  // refresh repairs it from the USD source. A price a few percent
  // beyond the range is ordinary stale-range lag and renders.
  const snap =
    gated.price != null &&
    ((gated.week52Low != null && gated.price < gated.week52Low * 0.95) ||
      (gated.week52High != null && gated.price > gated.week52High * 1.05))
      ? { ...gated, week52High: null, week52Low: null }
      : gated;
  const live = snap.price;
  const base = snap.valuationBasePrice;
  if (live == null || live <= 0 || base == null || base <= 0) return snap;
  if (Math.abs(live - base) / base < 0.0005) {
    // Price has not moved off the anchor — multiples already live.
    return snap.valuationLiveAt != null ? snap : { ...snap, valuationLiveAt: snap.asOf };
  }
  const ratio = live / base;
  const shares = snap.sharesOutstanding ?? (snap.marketCap != null ? snap.marketCap / base : null);
  const mcapLive = shares != null ? shares * live : snap.marketCap != null ? snap.marketCap * ratio : null;
  const evLive = mcapLive != null && snap.netDebt != null ? mcapLive + snap.netDebt : null;
  return {
    ...snap,
    marketCap: mcapLive != null ? Math.round(mcapLive) : snap.marketCap,
    peTrailing: snap.epsTtm != null && snap.epsTtm > 0 ? r2v(live / snap.epsTtm) : r2v(snap.peTrailing != null ? snap.peTrailing * ratio : null),
    peForward: snap.epsForward != null && snap.epsForward > 0 ? r2v(live / snap.epsForward) : r2v(snap.peForward != null ? snap.peForward * ratio : null),
    peg: r2v(snap.peg != null ? snap.peg * ratio : null),
    priceSales:
      mcapLive != null && snap.totalRevenue != null && snap.totalRevenue > 0
        ? r2v(mcapLive / snap.totalRevenue)
        : r2v(snap.priceSales != null ? snap.priceSales * ratio : null),
    // Forward multiples ride the live price over the stored NTM
    // consensus revenue (the consensus itself moves only at the
    // full refresh, like every other fundamental): EV / fwd sales
    // from the live EV (live cap + stored net debt), P/S (fwd) from
    // the live cap alone.
    evSalesForward:
      evLive != null && snap.revenueForward != null && snap.revenueForward > 0
        ? r2v(evLive / snap.revenueForward)
        : r2v(snap.evSalesForward != null ? snap.evSalesForward * ratio : null),
    priceSalesForward:
      mcapLive != null && snap.revenueForward != null && snap.revenueForward > 0
        ? r2v(mcapLive / snap.revenueForward)
        : r2v(snap.priceSalesForward != null ? snap.priceSalesForward * ratio : null),
    evSales:
      evLive != null && snap.totalRevenue != null && snap.totalRevenue > 0
        ? r2v(evLive / snap.totalRevenue)
        : r2v(snap.evSales != null ? snap.evSales * ratio : null),
    evEbitda:
      evLive != null && snap.ebitda != null && snap.ebitda > 0
        ? r2v(evLive / snap.ebitda)
        : r2v(snap.evEbitda != null ? snap.evEbitda * ratio : null),
    valuationLiveAt: snap.asOf,
  };
}

// The same recompute for refreshPrices' raw stored payload (plain
// JSON, not a parsed snapshot): given the payload BEFORE the price
// overwrite and the fresh quote, returns the valuation fields to
// merge in. A payload with no anchor gets one established at its
// pre-poll price — its stored multiples were fetched against
// (approximately) that price, so future polls scale from a known
// base; the next full refresh replaces the anchor with the exact
// fetch price and real fundamentals.
function liveValuationPatch(payload: Record<string, unknown>, newPrice: number, liveAtIso: string): Record<string, unknown> {
  const numF = (k: string): number | null => (typeof payload[k] === "number" && Number.isFinite(payload[k] as number) ? (payload[k] as number) : null);
  let base = numF("valuationBasePrice");
  const patch: Record<string, unknown> = { valuationLiveAt: liveAtIso };
  if (base == null || base <= 0) {
    const oldPrice = numF("price");
    if (oldPrice != null && oldPrice > 0) patch.valuationBasePrice = oldPrice;
    return patch; // multiples stay at base this poll; they scale from the next one
  }
  if (newPrice <= 0 || Math.abs(newPrice - base) / base < 0.0005) return patch;
  // Validation gate, serve-time mirror (see quarantineStoredValuation):
  // the poll recomputes from the QUARANTINED stored fields, so a
  // pre-gate row's failed multiples are written back as null on the
  // first moving poll instead of being scaled forward forever.
  const clean = quarantineStoredValuation({
    netDebt: numF("netDebt"),
    totalRevenue: numF("totalRevenue"),
    revenueForward: numF("revenueForward"),
    evSales: numF("evSales"),
    evEbitda: numF("evEbitda"),
    evSalesForward: numF("evSalesForward"),
    priceSales: numF("priceSales"),
    priceSalesForward: numF("priceSalesForward"),
  });
  const ratio = newPrice / base;
  const shares = numF("sharesOutstanding") ?? (numF("marketCap") != null ? numF("marketCap")! / base : null);
  const mcapLive = shares != null ? shares * newPrice : numF("marketCap") != null ? numF("marketCap")! * ratio : null;
  const netDebt = clean.netDebt;
  const evLive = mcapLive != null && netDebt != null ? mcapLive + netDebt : null;
  const totalRevenue = clean.totalRevenue;
  const ebitda = numF("ebitda");
  const epsTtm = numF("epsTtm");
  const epsForward = numF("epsForward");
  if (mcapLive != null) patch.marketCap = Math.round(mcapLive);
  patch.peTrailing = epsTtm != null && epsTtm > 0 ? r2v(newPrice / epsTtm) : r2v(numF("peTrailing") != null ? numF("peTrailing")! * ratio : null);
  patch.peForward = epsForward != null && epsForward > 0 ? r2v(newPrice / epsForward) : r2v(numF("peForward") != null ? numF("peForward")! * ratio : null);
  patch.peg = r2v(numF("peg") != null ? numF("peg")! * ratio : null);
  patch.priceSales =
    mcapLive != null && totalRevenue != null && totalRevenue > 0 ? r2v(mcapLive / totalRevenue) : r2v(clean.priceSales != null ? clean.priceSales * ratio : null);
  const revenueForward = clean.revenueForward;
  patch.evSalesForward =
    evLive != null && revenueForward != null && revenueForward > 0 ? r2v(evLive / revenueForward) : r2v(clean.evSalesForward != null ? clean.evSalesForward * ratio : null);
  patch.priceSalesForward =
    mcapLive != null && revenueForward != null && revenueForward > 0 ? r2v(mcapLive / revenueForward) : r2v(clean.priceSalesForward != null ? clean.priceSalesForward * ratio : null);
  patch.evSales = evLive != null && totalRevenue != null && totalRevenue > 0 ? r2v(evLive / totalRevenue) : r2v(clean.evSales != null ? clean.evSales * ratio : null);
  patch.evEbitda = evLive != null && ebitda != null && ebitda > 0 ? r2v(evLive / ebitda) : r2v(clean.evEbitda != null ? clean.evEbitda * ratio : null);
  return patch;
}

// ---------------------------------------------------------------------------
// Sector (peer) groups for the valuation read. The group's MEDIAN
// multiple is the sector's going rate — the market's price for that
// kind of name — and each name's discount / premium is measured
// against it (the client renders "Sector 24.6× fwd P/E · this name
// 18.2× · 26% below sector — CHEAP"). Membership is by business, not
// by the #72 baskets, except Memory which is the same four names.
// `primary` is the metric the sector is priced on: EV/Sales for the
// loss-making builders (Ani's standing rule: no forward P/E for
// loss-making neoclouds — EV/Sales, EV/EBITDA), forward P/E elsewhere.
// ETFs (QQQ / SPY / XLE / SCHD / VIXY) belong to no group and carry no
// sector read.
// ---------------------------------------------------------------------------
const PEER_GROUPS: { id: string; label: string; primary: "peForward" | "evSales"; tickers: string[] }[] = [
  { id: "neoclouds", label: "Neoclouds", primary: "evSales", tickers: ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"] },
  { id: "memory", label: "Memory", primary: "peForward", tickers: ["MU", "WDC", "STX", "SNDK"] },
  {
    id: "semis",
    label: "Semis & equipment",
    primary: "peForward",
    tickers: ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC", "LRCX", "SNPS", "CDNS", "COHR", "CRDO"],
  },
  { id: "ai-hardware", label: "AI hardware & networking", primary: "peForward", tickers: ["ANET", "CLS", "ETN"] },
  { id: "big-tech", label: "Big tech & platforms", primary: "peForward", tickers: ["MSFT", "GOOGL", "META", "AAPL", "ORCL", "PLTR"] },
  { id: "energy", label: "Energy", primary: "peForward", tickers: ["XOM", "CVX", "COP", "EOG", "SLB"] },
  { id: "healthcare", label: "Healthcare", primary: "peForward", tickers: ["JNJ", "UNH", "LLY"] },
  { id: "consumer", label: "Consumer & retail", primary: "peForward", tickers: ["PG", "KO", "WMT", "COST", "HD"] },
  { id: "industrials", label: "Industrials & diversified", primary: "peForward", tickers: ["GE", "CAT", "NEE", "LIN", "JPM"] },
];

function medianOf(vals: number[]): number | null {
  if (vals.length === 0) return null;
  const s = [...vals].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 === 1 ? s[m]! : Math.round(((s[m - 1]! + s[m]!) / 2) * 100) / 100;
}

const peerGroupSchema = z.object({
  id: z.string(),
  label: z.string(),
  primary: z.enum(["peForward", "evSales"]),
  tickers: z.array(z.string()),
  medianPeForward: z.number().nullable(),
  medianPeTrailing: z.number().nullable(),
  medianEvSales: z.number().nullable(),
  medianEvEbitda: z.number().nullable(),
  medianPriceSales: z.number().nullable(),
  // Same-basis rule (2026-11-13): the group's comparison basis is
  // "forward" (EV / fwd sales, NTM) when ≥3 members carry a reliable
  // forward multiple, else the WHOLE group — headline and median
  // together — falls back to trailing EV/S. medianEvSalesForward is
  // computed ONLY from members that have a forward multiple; a peer
  // without one is excluded from the median (shown n/a in the
  // table), never substituted with its trailing figure.
  basis: z.enum(["forward", "trailing"]).default("trailing"),
  medianEvSalesForward: z.number().nullable().default(null),
  peers: z.array(
    z.object({
      ticker: z.string(),
      peForward: z.number().nullable(),
      peTrailing: z.number().nullable(),
      evSales: z.number().nullable(),
      evEbitda: z.number().nullable(),
      priceSales: z.number().nullable(),
      evSalesForward: z.number().nullable().default(null),
      evHistAvg: z.number().nullable().default(null),
    }),
  ),
});
type PeerGroup = z.infer<typeof peerGroupSchema>;

function buildPeerGroups(snaps: Snapshot[]): PeerGroup[] {
  const byTicker = new Map(snaps.map((s) => [s.ticker, s]));
  const out: PeerGroup[] = [];
  for (const g of PEER_GROUPS) {
    const members = g.tickers.map((t) => byTicker.get(t)).filter((s): s is Snapshot => s != null);
    if (members.length === 0) continue;
    const med = (f: (s: Snapshot) => number | null): number | null =>
      medianOf(members.map(f).filter((v): v is number => v != null));
    out.push({
      id: g.id,
      label: g.label,
      primary: g.primary,
      tickers: g.tickers,
      medianPeForward: med((s) => s.peForward),
      medianPeTrailing: med((s) => s.peTrailing),
      medianEvSales: med((s) => s.evSales),
      medianEvEbitda: med((s) => s.evEbitda),
      medianPriceSales: med((s) => s.priceSales),
      basis: members.filter((s) => s.evSalesForward != null).length >= 3 ? ("forward" as const) : ("trailing" as const),
      medianEvSalesForward: med((s) => s.evSalesForward),
      peers: members.map((s) => ({
        ticker: s.ticker,
        peForward: s.peForward,
        peTrailing: s.peTrailing,
        evSales: s.evSales,
        evEbitda: s.evEbitda,
        priceSales: s.priceSales,
        evSalesForward: s.evSalesForward,
        evHistAvg: s.evHistAvg,
      })),
    });
  }
  return out;
}

function peerGroupFor(ticker: string, groups: PeerGroup[]): PeerGroup | null {
  return groups.find((g) => g.tickers.includes(ticker)) ?? null;
}

// The levels drawn on a ticker's chart: the SAME level rows the NEXT
// box and the levels list use (user-saved zones/extremes merged with
// rolling calculated pivots for IREN/QQQ, calculated otherwise), so
// the chart and the text can never disagree. The
// calculated "21 EMA" reference row is dropped — the EMA is already a
// chart line, not a horizontal level. Near-duplicate prices collapse
// to one line; at most six lines keep the chart clean.
function buildChartLevels(levels: Level[]): Level[] {
  const out: Level[] = [];
  for (const l of levels) {
    if (l.kind === "reference" && l.label === "21 EMA") continue;
    if (!(l.price > 0)) continue;
    if (out.some((o) => Math.abs(o.price - l.price) / l.price < 0.0015)) continue;
    out.push(l);
    if (out.length >= 6) break;
  }
  return out;
}

// ---------------------------------------------------------------------------
// H3 grades snapshot — READ ONLY, BENCHMARK since 2026-11-09. The paper
// trade's own grading job writes grades.json (H2 equal-weight
// no-sentiment grading: fundamental / technical / value / rotation
// analysts, value weight 1, veto on) at ~07:39 and ~19:39 ET on
// weekdays; refreshDashboard reads it via the privileged file handler
// and stores the parsed payload here. This code NEVER computes a grade.
// Since a challenger hybrid became the live system of record (test
// #35 on 2026-11-09; test #33 plain, unscaled, since 2026-11-11), the
// reset block serves only the grade letters, conviction and the
// per-name predicted risk — the file's reset actions, sizes and
// paper-tracker state are not mapped (see gradeNameSchema below).
// Since Ani's 2026-11-11 Desk-only directive the snapshot is a
// SERVER-SIDE RECORD ONLY: no local grade is displayed anywhere on
// the board (the grades section shows the DeepMatter Desk grades).
// The payload is still served and still feeds the earnings guard
// (nameBlocks) and the sleeve markers' session enrichment.
// ---------------------------------------------------------------------------
const gradeActionSchema = z.enum(["Buy", "Hold", "Sell", "Wait"]);
// Predicted 20-session forward risk carried by the snapshot, per name
// (computed by the paper trade's snapshot builder — trailing 20-session
// realised vol for forward vol, the risk test's exact tune-trained
// logistic for the drawdown probability). Estimates, not guarantees;
// displayed under action + size as supporting detail and never used to
// change an action or a size. The dashboard never computes risk.
const gradeRiskSchema = z.object({
  asOf: z.string().nullable(),
  nextReset: z.string().nullable(),
  predFwdVolAnnPct: z.number().nullable(),
  pMddWorse15Pct: z.number().nullable(),
  atrFrac: z.number().nullable(),
});
const gradeRiskFileSchema = z.object({
  as_of: z.string().nullable().optional(),
  next_reset: z.string().nullable().optional(),
  pred_fwd_vol_ann_pct: z.number().nullable().optional(),
  p_mdd_worse_15_pct: z.number().nullable().optional(),
  atr_frac: z.number().nullable().optional(),
});
type GradeRiskFile = z.infer<typeof gradeRiskFileSchema>;
function mapGradeRisk(r: GradeRiskFile | null | undefined): z.infer<typeof gradeRiskSchema> | null {
  if (!r) return null;
  return {
    asOf: r.as_of ?? null,
    nextReset: r.next_reset ?? null,
    predFwdVolAnnPct: r.pred_fwd_vol_ann_pct ?? null,
    pMddWorse15Pct: r.p_mdd_worse_15_pct ?? null,
    atrFrac: r.atr_frac ?? null,
  };
}
// BENCHMARK grades only (2026-11-09 promotion): the H3 grades system was
// demoted to a benchmark when a challenger hybrid became the live
// system of record (test #35 on 2026-11-09; test #33 plain, unscaled,
// since 2026-11-11).
// The served RESET block therefore carries NO per-name actions, NO sizes
// and NO paper-tracker state — only the grade letters, conviction and
// the per-name predicted risk (strategy-agnostic decision support). The
// file still carries those fields; they are deliberately not mapped
// here. (The DAILY block is separate: its per-name transition actions
// are part of the daily grades themselves and are served verbatim.)
const gradeNameSchema = z.object({
  ticker: z.string(),
  grade: z.string(),
  conviction: z.number(),
  // Predicted forward risk as of the last reset. `.default(null)` keeps
  // snapshots stored before this field existed parseable.
  risk: gradeRiskSchema.nullable().default(null),
});
const nameBlockSchema = z.object({
  earningsDate: z.string(),
  windowStart: z.string(),
  windowEnd: z.string(),
  blockedNow: z.boolean(),
  clears: z.string().nullable(),
});
type NameBlock = z.infer<typeof nameBlockSchema>;
const nameBlockFileSchema = z.object({
  earnings_date: z.string(),
  window_start: z.string(),
  window_end: z.string(),
  blocked_now: z.boolean(),
  clears: z.string().nullable().optional(),
});
function ownEarningsGuardText(blocks: NameBlock[]): string {
  return blocks
    .map((b) => {
      const earnFull = fmtDateFull(b.earningsDate);
      const windowEndShort = fmtDateShort(b.windowEnd);
      const clearsShort = b.clears ? fmtDateShort(b.clears) : null;
      let s = `${earnFull} · no entries through ${windowEndShort}`;
      if (clearsShort) s += ` (clears ${clearsShort})`;
      return s;
    })
    .join(" · ");
}
// One daily_grades entry from grades.json (2026-12-09): the daily
// run's grade + conviction plus the analysts' stances and the
// soft-veto cap, emitted by build_grades_snapshot.py. Carried into
// the cached snapshot by refreshSources / refreshDashboard so the
// ticker detail's analyst strip reads the builder's own numbers —
// the dashboard never computes a stance. FOUR analysts since the
// 2026-12-10 test #101 adoption removed the technical analyst
// (stances are fund / value / rot / sent); the schema must not
// require the old `tech` key — requiring it made parseGradesFile
// throw on every new-rule grades.json and silently froze the
// stored snapshot at the stale 09:34 ET Dec 10 partial-bar one.
// Zod strips unknown keys, so old 5-key snapshots still parse.
const analystStancesSchema = z.object({
  fund: z.number(),
  value: z.number(),
  rot: z.number(),
  sent: z.number(),
});
const dailyGradeEntrySchema = z.object({
  ticker: z.string(),
  grade: z.string(),
  conviction: z.number(),
  stances: analystStancesSchema.nullable().default(null),
  vetoCap: z.string().nullable().default(null),
});
type DailyGradeEntry = z.infer<typeof dailyGradeEntrySchema>;

// ---------------------------------------------------------------------------
// Analyst REASONS (2026-12-09 audit fix — Ani: the old strip "is
// extremely bad… just some score that is jargon": "C · -0.55 · Fund
// +1 · Tech −1 · Val 0×3 · Rot 0 · Sent 0"). The strip no longer
// shows vote codes or the conviction number at all. Instead each
// analyst gets ONE plain-language reason sentence, composed here
// from facts the dashboard already serves — never from the stance
// number itself:
//   Fundamental — what the business is doing: the reported figures
//     of the last earnings release (revenue / gross margin / net
//     income, extracted by the tone reader from the EDGAR release),
//     falling back to the snapshot's revenue growth + net margin.
//   (No Technical leg: the technical analyst was removed from the
//     live grade by the 2026-12-10 test #101 adoption, so the
//     strip carries no technical reason either.)
//   Value — cheap or expensive versus peers: the name's EV / fwd
//     sales against the SAME peer average the detail view's peer
//     bars draw (the mean of the group's forward multiples).
//   Rotation — leading or lagging its basket: the name's trailing
//     1-month return against its peer basket's median 1-month
//     return (QQQ when the name sits in no basket).
//   Sentiment — what the last earnings release actually said: the
//     DeepSeek tone reader's own one-sentence summary of that
//     release, verbatim (length-capped), from the same tone files
//     the sentiment analyst reads.
// A leg with no data gets an honest no-data sentence — a reason is
// never invented. The grades and stances themselves are untouched:
// the dashboard still computes no grade; only the strip's wording
// changed.
// ---------------------------------------------------------------------------
const toneReleaseFileSchema = z.object({
  records: z
    .array(
      z.object({
        reaction_date: z.string(),
        summary: z.string().nullable().default(null),
        revenue_usd_m: z.number().nullable().default(null),
        net_income_usd_m: z.number().nullable().default(null),
        gross_margin_pct: z.number().nullable().default(null),
      }),
    )
    .default([]),
});
type ToneRecord = z.infer<typeof toneReleaseFileSchema>["records"][number];

// The tone record the current grades are based on: the latest
// release whose reaction date is on or before the daily run's
// close date — the sentiment analyst's own point-in-time rule.
function pickToneRecord(content: string, asOfDate: string | null): ToneRecord | null {
  let parsed: z.infer<typeof toneReleaseFileSchema>;
  try {
    parsed = toneReleaseFileSchema.parse(JSON.parse(content));
  } catch {
    return null;
  }
  const sorted = [...parsed.records].sort((a, b) => a.reaction_date.localeCompare(b.reaction_date));
  let pick: ToneRecord | null = null;
  for (const r of sorted) {
    if (asOfDate == null || r.reaction_date <= asOfDate) pick = r;
  }
  return pick;
}

function moneyM(millions: number): string {
  const abs = Math.abs(millions);
  if (abs >= 1000) return `$${fmt(millions / 1000, abs >= 10000 ? 0 : 1)}B`;
  return `$${fmt(millions, 0)}M`;
}

function signedPct(v: number, digits = 0): string {
  return `${v < 0 ? "−" : "+"}${fmt(Math.abs(v), digits)}%`;
}

function capSentence(s: string): string {
  const t = s.trim();
  if (!t) return t;
  const c = t.charAt(0).toUpperCase() + t.slice(1);
  return /[.!?…]$/.test(c) ? c : `${c}.`;
}

function fundReason(snap: Snapshot, rec: ToneRecord | null): string {
  if (rec && (rec.revenue_usd_m != null || rec.net_income_usd_m != null || rec.gross_margin_pct != null)) {
    const parts: string[] = [];
    if (rec.revenue_usd_m != null) parts.push(`${moneyM(rec.revenue_usd_m)} revenue`);
    if (rec.gross_margin_pct != null) parts.push(`${fmt(rec.gross_margin_pct, rec.gross_margin_pct % 1 === 0 ? 0 : 1)}% gross margin`);
    if (rec.net_income_usd_m != null)
      parts.push(rec.net_income_usd_m >= 0 ? `${moneyM(rec.net_income_usd_m)} net income` : `a ${moneyM(Math.abs(rec.net_income_usd_m))} net loss`);
    return capSentence(`last reported quarter: ${parts.join(", ")}`);
  }
  const parts: string[] = [];
  if (snap.revenueGrowth != null)
    parts.push(`revenue ${snap.revenueGrowth >= 0 ? "up" : "down"} ${fmt(Math.abs(snap.revenueGrowth), 0)}% year over year`);
  if (snap.profitMargin != null && snap.profitMargin !== 0)
    parts.push(snap.profitMargin > 0 ? `profitable, ${fmt(snap.profitMargin, 0)}% net margin` : `loss-making, ${fmt(snap.profitMargin, 0)}% net margin`);
  if (parts.length > 0) return capSentence(parts.join("; "));
  return "No recent filing figures on file.";
}

function multS(v: number): string {
  return `${fmt(v, 1)}×`;
}

function valueReason(snap: Snapshot, group: PeerGroup | null): string {
  if (snap.evSalesForward != null && group) {
    const vals = group.peers.map((p) => p.evSalesForward).filter((v): v is number => v != null);
    if (vals.length >= 2) {
      const avg = vals.reduce((a, b) => a + b, 0) / vals.length;
      const r = snap.evSalesForward / avg;
      const verdict =
        r <= 0.55 ? "far cheaper than its peers" : r <= 0.85 ? "cheaper than its peers" : r <= 1.15 ? "about in line with its peers" : r <= 1.6 ? "pricier than its peers" : "far pricier than its peers";
      return capSentence(`${multS(snap.evSalesForward)} forward sales vs a ${multS(avg)} peer average — ${verdict}`);
    }
  }
  if (snap.evSales != null && group?.medianEvSales != null) {
    const r = snap.evSales / group.medianEvSales;
    const verdict =
      r <= 0.55 ? "far cheaper than its peers" : r <= 0.85 ? "cheaper than its peers" : r <= 1.15 ? "about in line with its peers" : r <= 1.6 ? "pricier than its peers" : "far pricier than its peers";
    return capSentence(`${multS(snap.evSales)} trailing sales vs a ${multS(group.medianEvSales)} peer median — ${verdict}`);
  }
  return "No reliable sales multiple to compare with peers.";
}

function rotReason(ticker: string, snap: Snapshot, allSnaps: Snapshot[]): string {
  if (snap.ret1m == null) return "No recent relative-performance data on file.";
  const group = PEER_GROUPS.find((g) => g.tickers.includes(ticker)) ?? null;
  let refLabel: string | null = null;
  let refNoun = "its basket";
  let refMedian: number | null = null;
  if (group) {
    const rets = group.tickers
      .map((t) => allSnaps.find((s) => s.ticker === t)?.ret1m ?? null)
      .filter((v): v is number => v != null);
    if (rets.length >= 3) {
      refMedian = medianOf(rets);
      refLabel = `the ${group.label} basket`;
    }
  }
  if (refMedian == null) {
    // Market reference: QQQ for every other name; for QQQ itself,
    // SPY (a name is never compared against itself).
    const refTicker = ticker === "QQQ" ? "SPY" : "QQQ";
    const ref = allSnaps.find((s) => s.ticker === refTicker);
    if (ref && ref.ret1m != null) {
      refMedian = ref.ret1m;
      refLabel = refTicker;
      refNoun = "the market";
    }
  }
  if (refMedian == null || refLabel == null) return "No recent relative-performance data on file.";
  const diff = snap.ret1m - refMedian;
  const verdict = diff >= 3 ? `leading ${refNoun}` : diff <= -3 ? `lagging ${refNoun}` : `moving with ${refNoun}`;
  return capSentence(
    `${snap.ret1m >= 0 ? "up" : "down"} ${fmt(Math.abs(snap.ret1m), 0)}% over the past month vs ${signedPct(refMedian)} for ${refLabel} — ${verdict}`,
  );
}

function sentReason(rec: ToneRecord | null): { text: string; date: string | null } {
  if (!rec || !rec.summary || rec.summary.trim() === "")
    return { text: "No earnings release has been scored for this name yet.", date: null };
  let s = rec.summary.trim();
  if (s.length > 220) {
    const cut = s.slice(0, 220);
    const sp = cut.lastIndexOf(" ");
    s = `${(sp > 120 ? cut.slice(0, sp) : cut).trim()}…`;
  }
  return { text: s, date: rec.reaction_date };
}

const analystReasonsSchema = z.object({
  fund: z.string(),
  value: z.string(),
  rot: z.string(),
  sent: z.string(),
  // The sentiment sentence's release date (the tone record's
  // reaction date, YYYY-MM-DD) — the client dates the quote with
  // it. Null when no release has been scored.
  sentDate: z.string().nullable(),
});
type AnalystReasons = z.infer<typeof analystReasonsSchema>;

const gradesSnapshotSchema = z.object({
  generatedAt: z.string().nullable(),
  latestClose: z.string().nullable(),
  lastReset: z.string().nullable(),
  nextReset: z.string().nullable(),
  // The daily run's per-name entries (grade, conviction, stances,
  // veto_cap) — see dailyGradeEntrySchema. `.default([])` keeps
  // snapshots stored before this field existed parseable; the read
  // paths re-sync once when it is empty.
  dailyGrades: z.array(dailyGradeEntrySchema).default([]),
  // The C5-V3 local grades (grades.json's daily_grades /
  // live_grades_informational blocks and their notes) are NOT part
  // of this record and are never served (2026-11-14 removal — Ani's
  // 2026-11-11 grade-source decision: Desk grades are the only
  // grades the dashboard serves or displays). The snapshot is kept
  // server-side as the record behind the earnings guard's name
  // blocks, the tone freshness and the reset state.
  // The snapshot's predicted-risk labelling: the note is rendered
  // verbatim with the benchmark grades view; riskError is null when the
  // builder computed risk fine. `.default(null)` keeps older snapshots
  // parseable.
  riskNote: z.string().nullable().default(null),
  riskAsOf: z.string().nullable().default(null),
  riskNextReset: z.string().nullable().default(null),
  riskError: z.string().nullable().default(null),
  resetEverySessions: z.number().nullable(),
  namesAtLastReset: z.array(gradeNameSchema),
  limitations: z.string().nullable(),
  // Completed-grades provenance (test #47): the engine label and the
  // DeepSeek tone freshness. `.default(...)` keeps snapshots stored
  // before the completed-grades adoption parseable.
  gradesEngine: z.string().nullable().default(null),
  toneStale: z.boolean().default(false),
  toneUpdatedAt: z.string().nullable().default(null),
  toneStatus: z.string().nullable().default(null),
  nameBlocks: z.record(z.string(), z.array(nameBlockSchema)).default({}),
  alsoInWindow: z.array(z.string()).default([]),
});
type GradesSnapshot = z.infer<typeof gradesSnapshotSchema>;

// The raw grades.json shape (snake_case), exactly as the paper trade's
// grading job writes it. Parsed strictly at the boundary; anything else
// in the file is ignored, and a malformed file is dropped wholesale.
const gradesFileSchema = z.object({
  generated_at: z.string().nullable().optional(),
  grades_engine: z.string().nullable().optional(),
  tone_stale: z.boolean().nullable().optional(),
  tone_updated_at: z.string().nullable().optional(),
  tone_status: z.string().nullable().optional(),
  latest_close: z.string().nullable().optional(),
  last_reset: z.string().nullable().optional(),
  next_reset_projected: z.string().nullable().optional(),
  // daily_grades IS parsed since 2026-12-09 — but only its grade /
  // conviction / stances / veto_cap fields, carried as the record
  // behind the detail view's analyst strip (the strip is additive to
  // the Desk grade, never a second grade display; the Desk-only rule
  // for grades themselves stands). live_grades_informational /
  // live_grades_note remain unparsed. Zod strips the rest.
  daily_grades: z
    .array(
      z.object({
        ticker: z.string(),
        grade: z.string(),
        conviction: z.number(),
        stances: analystStancesSchema.nullable().optional(),
        veto_cap: z.string().nullable().optional(),
      }),
    )
    .optional(),
  signals_vs_paper: z.string().nullable().optional(),
  buy_sizes_note: z.string().nullable().optional(),
  risk_note: z.string().nullable().optional(),
  risk_as_of: z.string().nullable().optional(),
  risk_next_reset: z.string().nullable().optional(),
  risk_error: z.string().nullable().optional(),
  guard_state: z
    .object({
      active: z.boolean(),
      entry_blocked: z.boolean(),
      reasons: z.array(z.string()),
      clears: z.string().nullable().optional(),
      also_in_window: z.array(z.string()).optional(),
      name_blocks: z.record(z.string(), z.array(nameBlockFileSchema)).optional(),
      qqq_below_200d: z.boolean().nullable().optional(),
      note: z.string().nullable().optional(),
    })
    .nullable()
    .optional(),
  reset_every_sessions: z.number().nullable().optional(),
  names_at_last_reset: z.array(
    z.object({
      ticker: z.string(),
      grade: z.string(),
      conviction: z.number(),
      action: gradeActionSchema,
      size_shares: z.number().nullable().optional(),
      size_pct_account: z.number().nullable().optional(),
      paper_took_position: z.boolean().optional(),
      reason: z.string(),
      risk: gradeRiskFileSchema.nullable().optional(),
    }),
  ),
  a_list_at_last_reset: z.array(
    z.object({
      ticker: z.string(),
      grade: z.string(),
      conviction: z.number(),
      action: gradeActionSchema,
      paper_took_position: z.boolean().optional(),
      size_if_taken_pct_account: z.number().nullable().optional(),
      size_if_taken_shares: z.number().nullable().optional(),
      guard: z
        .object({
          entry_blocked: z.boolean(),
          reasons: z.array(z.string()),
          qqq_below_200d: z.boolean(),
          clears: z.string().nullable().optional(),
        })
        .nullable()
        .optional(),
      risk: gradeRiskFileSchema.nullable().optional(),
    }),
  ),
  limitations: z.string().nullable().optional(),
  paper: z
    .object({
      action_state: z.string(),
      next_action: z.string(),
      next_action_date: z.string().nullable().optional(),
      as_of: z.string().nullable().optional(),
      spy_leg: z.object({ shares: z.number(), pct_account: z.number() }),
      sleeve: z
        .object({
          ticker: z.string().nullable().optional(),
          shares: z.number().nullable().optional(),
          pct_account: z.number().nullable().optional(),
          entry_date: z.string().nullable().optional(),
          entry_px: z.number().nullable().optional(),
          current_px: z.number().nullable().optional(),
          unrealised_pct: z.number().nullable().optional(),
        })
        .nullable()
        .optional(),
      drawdown_pct: z.number().nullable().optional(),
      // The file's last_reset_action became an object ({date, action,
      // notes}) — a string-only schema silently failed the whole
      // grades parse and froze the cached snapshot (found 2026-12-09
      // verifying the analyst strip: snapshot stuck at the Nov 24
      // reset). Accept both shapes; the value is not displayed.
      last_reset_action: z
        .union([
          z.string(),
          z.object({
            date: z.string().nullish(),
            action: z.string().nullish(),
            notes: z.string().nullish(),
          }),
        ])
        .nullable()
        .optional(),
    })
    .nullable()
    .optional(),
});

function parseGradesFile(content: string): GradesSnapshot | null {
  try {
    const raw = gradesFileSchema.parse(JSON.parse(content));
    const nameBlocks: Record<string, NameBlock[]> = {};
    const rawBlocks = raw.guard_state?.name_blocks ?? {};
    for (const [ticker, blocks] of Object.entries(rawBlocks)) {
      nameBlocks[ticker.toUpperCase()] = blocks.map((b) => ({
        earningsDate: b.earnings_date,
        windowStart: b.window_start,
        windowEnd: b.window_end,
        blockedNow: b.blocked_now,
        clears: b.clears ?? null,
      }));
    }
    return {
      generatedAt: raw.generated_at ?? null,
      latestClose: raw.latest_close ?? null,
      lastReset: raw.last_reset ?? null,
      nextReset: raw.next_reset_projected ?? null,
      dailyGrades: (raw.daily_grades ?? []).map((n) => ({
        ticker: n.ticker.toUpperCase(),
        grade: n.grade,
        conviction: n.conviction,
        stances: n.stances ?? null,
        vetoCap: n.veto_cap ?? null,
      })),
      riskNote: raw.risk_note ?? null,
      riskAsOf: raw.risk_as_of ?? null,
      riskNextReset: raw.risk_next_reset ?? null,
      riskError: raw.risk_error ?? null,
      resetEverySessions: raw.reset_every_sessions ?? null,
      namesAtLastReset: raw.names_at_last_reset.map((n) => ({
        ticker: n.ticker,
        grade: n.grade,
        conviction: n.conviction,
        risk: mapGradeRisk(n.risk),
      })),
      limitations: raw.limitations ?? null,
      gradesEngine: raw.grades_engine ?? null,
      toneStale: raw.tone_stale ?? false,
      toneUpdatedAt: raw.tone_updated_at ?? null,
      toneStatus: raw.tone_status ?? null,
      nameBlocks,
      alsoInWindow: raw.guard_state?.also_in_window ?? [],
    };
  } catch {
    return null;
  }
}

// Read the fresh grades.json through the privileged handler and replace
// the stored snapshot. Any failure (file missing, malformed) keeps the
// previously stored snapshot untouched.
async function syncGradesSnapshot(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readGradesSnapshot, {});
    if (!res.found || !res.content) return false;
    const parsed = parseGradesFile(res.content);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.gradeSnapshots);
    await db.insert(schema.gradeSnapshots).values({
      payload: JSON.stringify(parsed),
      generatedAt: parsed.generatedAt,
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadGrades(ctx: Ctx): Promise<GradesSnapshot | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.gradeSnapshots).orderBy(asc(schema.gradeSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return gradesSnapshotSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Upcoming earnings dates — mirrored from the stock system's own
// earnings file (files/data/earnings_dates.json: per-ticker report
// dates via yfinance, maintained by fetch_earnings_dates.py). The
// earnings table previously held only its one-time CRWV seed, so
// once that date passed the board's Catalysts strip showed no
// earnings at all — even though the system's file carries a next
// date for nearly every watchlist name (gap audit 2026-11-13). The
// sync stores each watchlist name's NEXT date on or after today
// (ET). ETFs have no earnings and stay absent; a name whose next
// date the file does not yet carry (it just reported — AMAT, NBIS,
// CRWV in Nov 2026) stays absent too, never invented. A missing or
// malformed file keeps the stored rows untouched. Throttled to the
// source-sync cadence when called from the dashboard load path;
// the refresh actions force it.
// ---------------------------------------------------------------------------
let earningsSyncAtMs = 0;
async function syncEarningsDates(ctx: Ctx, force = false): Promise<boolean> {
  const nowMs = Date.now();
  if (!force && nowMs - earningsSyncAtMs < SOURCE_SYNC_MAX_AGE_MS) return false;
  try {
    const res = await ctx.executePrivileged(privileged.readEarningsDates, {});
    if (!res.found || !res.content) return false;
    const raw = JSON.parse(res.content) as Record<string, { dates?: unknown }>;
    const today = todayET();
    const rows: { ticker: string; eventDate: string; label: string }[] = [];
    for (const ticker of ALL_TICKERS) {
      const dates = raw[ticker]?.dates;
      if (!Array.isArray(dates)) continue;
      const upcoming = dates
        .filter((d): d is string => typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d) && d >= today)
        .sort();
      const next = upcoming[0];
      if (!next) continue;
      rows.push({ ticker, eventDate: next, label: fmtDateFull(next) });
    }
    const db = ctx.db<typeof schema>();
    await db.delete(schema.earnings);
    if (rows.length > 0) await db.insert(schema.earnings).values(rows);
    earningsSyncAtMs = nowMs;
    return true;
  } catch {
    return false;
  }
}

// ---------------------------------------------------------------------------
// The challenger paper track — the LIVE SYSTEM OF RECORD's forward
// track (of record since 2026-11-09; it ran test #35 vol-scaled, then
// test #33 plain hybrid from the Nov 12, 2026 session, and since Ani
// adopted test #72 subsector rotation on 2026-11-12 it runs #72 from
// the Nov 13, 2026 session — one continuous track across the switches;
// #33 itself continues in parallel on its own track, hybrid33 below).
// READ ONLY: the challenger paper track's own
// job writes status.json + ledger.csv in challenger-paper-trading/
// (weekdays ~16:05 ET) and the H3 benchmark's ledger.csv in
// h3-paper-trading/; refreshDashboard reads all three via the privileged
// handlers and stores the parsed payload here. This code NEVER computes
// the strategy — regime, weight w, values and returns are the track's
// own recorded numbers, served verbatim (fractions converted to %).
// ---------------------------------------------------------------------------
const strategySeriesRowSchema = z.object({
  date: z.string(),
  session: z.number(),
  regime: z.string().nullable(),
  w: z.number().nullable(),
  totalValue: z.number(),
  cumReturnPct: z.number(),
  drawdownPct: z.number(),
  spyCumReturnPct: z.number(),
  qqqCumReturnPct: z.number(),
  // The session's risk state and the basket the track actually held,
  // read from the ledger's own `riskon` column and its notes (the
  // rotation-performance chart's shading + switch markers). Risk-off
  // sessions hold QQQ by the system's own rule; a risk-on session
  // holds the leader its note names ("Rotation leader at prior
  // close: X"). Defaults keep payloads stored before this edit
  // parseable until the next sync replaces them.
  riskOn: z.boolean().default(false),
  basket: z.enum(["Builders", "Chips", "Memory", "QQQ"]).nullable().default(null),
});
const strategyTrackSchema = z.object({
  totalValue: z.number(),
  cash: z.number(),
  peakValue: z.number(),
  // Drawdown as a signed percent (0 = at peak), converted from the
  // track's recorded fraction.
  drawdownPct: z.number(),
  lastRegime: z.string().nullable(),
  lastW: z.number().nullable(),
  sessionsSinceStart: z.number(),
  firstSession: z.string().nullable(),
  inceptionDate: z.string().nullable(),
  judgementDate: z.string().nullable(),
  dataStatus: z.string().nullable(),
  lastProcessedDate: z.string().nullable(),
  // What the paper track actually holds right now (ticker → shares),
  // read verbatim from the track status file's `holdings` map — the
  // board's strategy stance line ("sitting in QQQ" / "holding the
  // leading group") is phrased from this, never inferred.
  holdings: z.array(z.object({ ticker: z.string(), shares: z.number() })).default([]),
  // The track's own next-session leader note (its status file carries
  // a `last_leader_asof_<date>_close` block naming the group that
  // would lead if the next session turns risk-on, by trailing-20d
  // strength). Read verbatim; null when the file carries no such
  // block. Defaults keep payloads stored before this edit parseable.
  nextLeader: z.object({ group: z.string(), forDate: z.string().nullable(), asOf: z.string() }).nullable().default(null),
  series: z.array(strategySeriesRowSchema),
  // H3 paper value series (benchmark line only), from its ledger.csv.
  h3Series: z.array(z.object({ date: z.string(), totalValue: z.number() })),
});
type StrategyTrack = z.infer<typeof strategyTrackSchema>;

const challengerStatusFileSchema = z.object({
  total_value: z.number(),
  cash: z.number(),
  peak_value: z.number(),
  drawdown: z.number(),
  last_regime: z.string().nullable().optional(),
  last_w: z.number().nullable().optional(),
  sessions_since_start: z.number(),
  first_session: z.string().nullable().optional(),
  inception_date: z.string().nullable().optional(),
  judgement_date: z.string().nullable().optional(),
  data_status: z.string().nullable().optional(),
  last_processed_date: z.string().nullable().optional(),
});

// Minimal CSV reader for the tracks' ledger files: header row + plain
// comma-separated values (the ledger writers emit no quoted fields with
// embedded commas in the columns read here; the notes column is never
// read). Returns one record per row keyed by header name.
function parseCsv(content: string): Array<Record<string, string>> {
  const lines = content.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length < 2) return [];
  const headers = (lines[0] ?? "").split(",").map((h) => h.trim());
  const out: Array<Record<string, string>> = [];
  for (const line of lines.slice(1)) {
    const cells = line.split(",");
    const rec: Record<string, string> = {};
    headers.forEach((h, i) => {
      rec[h] = (cells[i] ?? "").trim();
    });
    out.push(rec);
  }
  return out;
}
function csvNum(v: string | undefined): number | null {
  if (v == null || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function parseStrategyTrack(
  statusContent: string,
  ledgerContent: string,
  h3LedgerContent: string | null,
): StrategyTrack | null {
  try {
    const rawStatus = JSON.parse(statusContent) as Record<string, unknown>;
    const status = challengerStatusFileSchema.parse(rawStatus);
    // Holdings + next-leader live outside the strict status schema
    // (the leader block's key embeds its as-of date), so they are read
    // from the raw file JSON, verbatim.
    const holdings: StrategyTrack["holdings"] = [];
    const rawHoldings = rawStatus["holdings"];
    if (rawHoldings != null && typeof rawHoldings === "object" && !Array.isArray(rawHoldings)) {
      for (const [ticker, shares] of Object.entries(rawHoldings as Record<string, unknown>)) {
        if (typeof shares === "number" && Number.isFinite(shares)) holdings.push({ ticker, shares });
      }
    }
    let nextLeader: StrategyTrack["nextLeader"] = null;
    for (const key of Object.keys(rawStatus)) {
      const m = /^last_leader_asof_(\d{4}-\d{2}-\d{2})_close$/.exec(key);
      if (!m) continue;
      const block = rawStatus[key];
      if (block == null || typeof block !== "object") continue;
      for (const [k, v] of Object.entries(block as Record<string, unknown>)) {
        if (k.startsWith("leader_for_") && typeof v === "string" && v) {
          const forDate = /^leader_for_(\d{4}-\d{2}-\d{2})_/.exec(k)?.[1] ?? null;
          nextLeader = { group: v, forDate, asOf: m[1]! };
        }
      }
    }
    const series: StrategyTrack["series"] = [];
    for (const row of parseCsv(ledgerContent)) {
      const date = row["date"] ?? "";
      const totalValue = csvNum(row["total_value"]);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || totalValue == null) continue;
      // Risk state from the ledger's own `riskon` column; the held
      // basket follows the system's rule — risk-off holds QQQ, a
      // risk-on session holds the leader named in its own note.
      const riskOn = (row["riskon"] ?? "").trim().toLowerCase() === "true";
      const leader = /Rotation leader at prior close: (Builders|Chips|Memory)/.exec(row["notes"] ?? "")?.[1];
      const basket: StrategyTrack["series"][number]["basket"] = riskOn
        ? leader === "Builders" || leader === "Chips" || leader === "Memory"
          ? leader
          : null
        : "QQQ";
      series.push({
        date,
        session: csvNum(row["session"]) ?? series.length,
        regime: row["regime"] ? row["regime"] : null,
        w: csvNum(row["w"]),
        totalValue,
        cumReturnPct: (csvNum(row["cum_return"]) ?? 0) * 100,
        drawdownPct: (csvNum(row["drawdown"]) ?? 0) * 100,
        spyCumReturnPct: (csvNum(row["spy_cum_return"]) ?? 0) * 100,
        qqqCumReturnPct: (csvNum(row["qqq_cum_return"]) ?? 0) * 100,
        riskOn,
        basket,
      });
    }
    series.sort((a, b) => a.date.localeCompare(b.date));
    const h3Series: StrategyTrack["h3Series"] = [];
    if (h3LedgerContent) {
      for (const row of parseCsv(h3LedgerContent)) {
        const date = row["date"] ?? "";
        const totalValue = csvNum(row["total_value"]);
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || totalValue == null) continue;
        h3Series.push({ date, totalValue });
      }
      h3Series.sort((a, b) => a.date.localeCompare(b.date));
    }
    return {
      totalValue: status.total_value,
      cash: status.cash,
      peakValue: status.peak_value,
      drawdownPct: status.drawdown * 100,
      lastRegime: status.last_regime ?? null,
      lastW: status.last_w ?? null,
      sessionsSinceStart: status.sessions_since_start,
      firstSession: status.first_session ?? null,
      inceptionDate: status.inception_date ?? null,
      judgementDate: status.judgement_date ?? null,
      dataStatus: status.data_status ?? null,
      lastProcessedDate: status.last_processed_date ?? null,
      holdings,
      nextLeader,
      series,
      h3Series,
    };
  } catch {
    return null;
  }
}

// Read the fresh track files through the privileged handlers and replace
// the stored state. Any failure (files missing, malformed) keeps the
// previously stored state untouched.
async function syncStrategyTrack(ctx: Ctx): Promise<boolean> {
  try {
    const [track, h3] = await Promise.all([
      ctx.executePrivileged(privileged.readChallengerTrack, {}),
      ctx.executePrivileged(privileged.readH3Ledger, {}),
    ]);
    if (!track.statusFound || !track.statusContent || !track.ledgerFound || !track.ledgerContent) return false;
    const parsed = parseStrategyTrack(track.statusContent, track.ledgerContent, h3.found ? h3.content : null);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.strategyTrackSnapshots);
    await db.insert(schema.strategyTrackSnapshots).values({
      payload: JSON.stringify(parsed),
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadStrategyTrack(ctx: Ctx): Promise<StrategyTrack | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.strategyTrackSnapshots).orderBy(asc(schema.strategyTrackSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return strategyTrackSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// C5-V3 forward paper track — test #47 (adopted 2026-11-10): the
// COMPLETED grading system (DeepSeek tone) run forward as a paper
// track. READ ONLY: its job writes status.json + ledger.csv in
// c5v3-paper-trading/; refreshDashboard reads both via the privileged
// handler and stores the parsed payload here, exactly like the #33
// challenger track. This code NEVER computes the track — cash, value,
// started state and the open sleeve position are the track's own
// recorded numbers; the series is one point per ledger row (the
// INITIALISE row dated 2026-11-23 at $10,000 first), with the
// cumulative return derived from the recorded total_value against the
// $10,000 start, the same rebasing the tracker chart applies to H3.
// ---------------------------------------------------------------------------
const c5v3SeriesRowSchema = z.object({
  date: z.string(),
  totalValue: z.number(),
  cumReturnPct: z.number(),
});
const c5v3TrackSchema = z.object({
  cash: z.number(),
  totalValue: z.number(),
  started: z.boolean(),
  firstResetDate: z.string().nullable(),
  judgementDate: z.string().nullable(),
  sessionsSinceStart: z.number(),
  openPosition: z.string().nullable(),
  dataStatus: z.string().nullable(),
  series: z.array(c5v3SeriesRowSchema),
});
type C5v3Track = z.infer<typeof c5v3TrackSchema>;

const c5v3StatusFileSchema = z.object({
  cash: z.number(),
  total_value: z.number(),
  started: z.boolean(),
  first_reset_date: z.string().nullable().optional(),
  judgement_date: z.string().nullable().optional(),
  sessions_since_start: z.number(),
  open_position: z.string().nullable().optional(),
  holdings: z
    .object({ sleeve_ticker: z.string().nullable().optional() })
    .nullable()
    .optional(),
  data_status: z.string().nullable().optional(),
});

function parseC5v3Track(statusContent: string, ledgerContent: string): C5v3Track | null {
  try {
    const status = c5v3StatusFileSchema.parse(JSON.parse(statusContent));
    const series: C5v3Track["series"] = [];
    for (const row of parseCsv(ledgerContent)) {
      const date = row["date"] ?? "";
      const totalValue = csvNum(row["total_value"]);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || totalValue == null) continue;
      series.push({ date, totalValue, cumReturnPct: (totalValue / 10000 - 1) * 100 });
    }
    series.sort((a, b) => a.date.localeCompare(b.date));
    return {
      cash: status.cash,
      totalValue: status.total_value,
      started: status.started,
      firstResetDate: status.first_reset_date ?? null,
      judgementDate: status.judgement_date ?? null,
      sessionsSinceStart: status.sessions_since_start,
      openPosition: status.open_position ?? status.holdings?.sleeve_ticker ?? null,
      dataStatus: status.data_status ?? null,
      series,
    };
  } catch {
    return null;
  }
}

// Read the fresh C5-V3 track files through the privileged handler and
// replace the stored state. Any failure (files missing, malformed)
// keeps the previously stored state untouched.
async function syncC5v3Track(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readC5v3Track, {});
    if (!res.statusFound || !res.statusContent || !res.ledgerFound || !res.ledgerContent) return false;
    const parsed = parseC5v3Track(res.statusContent, res.ledgerContent);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.c5v3TrackSnapshots);
    await db.insert(schema.c5v3TrackSnapshots).values({
      payload: JSON.stringify(parsed),
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadC5v3Track(ctx: Ctx): Promise<C5v3Track | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.c5v3TrackSnapshots).orderBy(asc(schema.c5v3TrackSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return c5v3TrackSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// #33 plain hybrid — the PARALLEL live paper track (hybrid33-paper-
// trading). #33 did not stop when test #72 became the system of record:
// per Ani's direction (2026-11-12) it keeps running alongside from the
// Nov 13, 2026 session, branching from the same $10,224.58 the
// challenger track held at the switch, zero-cost from the branch.
// READ ONLY: its job writes status.json + ledger.csv in
// hybrid33-paper-trading/ — the same file shapes as the challenger
// track — and this code reads them via the privileged handler exactly
// like the challenger track, serving only the alongside line's fields
// (running value, cumulative return, drawdown, session count, regime).
// The dashboard NEVER computes the track.
// ---------------------------------------------------------------------------
const hybrid33TrackSchema = z.object({
  totalValue: z.number(),
  // Cumulative return since the track's $10,000 inception, as a signed
  // percent (from the ledger's last cum_return row).
  cumReturnPct: z.number(),
  // Drawdown as a signed percent (0 = at peak), converted from the
  // track's recorded fraction.
  drawdownPct: z.number(),
  sessionsSinceStart: z.number(),
  lastRegime: z.string().nullable(),
  lastProcessedDate: z.string().nullable(),
});
type Hybrid33Track = z.infer<typeof hybrid33TrackSchema>;

function parseHybrid33Track(statusContent: string, ledgerContent: string): Hybrid33Track | null {
  try {
    const status = challengerStatusFileSchema.parse(JSON.parse(statusContent));
    let cumReturnPct: number | null = null;
    for (const row of parseCsv(ledgerContent)) {
      const date = row["date"] ?? "";
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) continue;
      const cum = csvNum(row["cum_return"]);
      if (cum != null) cumReturnPct = cum * 100;
    }
    // Fallback when the ledger carries no cum_return rows: derive from
    // the recorded value against the track's $10,000 inception.
    if (cumReturnPct == null) cumReturnPct = (status.total_value / 10000 - 1) * 100;
    return {
      totalValue: status.total_value,
      cumReturnPct,
      drawdownPct: status.drawdown * 100,
      sessionsSinceStart: status.sessions_since_start,
      lastRegime: status.last_regime ?? null,
      lastProcessedDate: status.last_processed_date ?? null,
    };
  } catch {
    return null;
  }
}

// Read the fresh hybrid33 track files through the privileged handler
// and replace the stored state. Any failure (files missing, malformed)
// keeps the previously stored state untouched.
async function syncHybrid33Track(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readHybrid33Track, {});
    if (!res.statusFound || !res.statusContent || !res.ledgerFound || !res.ledgerContent) return false;
    const parsed = parseHybrid33Track(res.statusContent, res.ledgerContent);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.hybrid33TrackSnapshots);
    await db.insert(schema.hybrid33TrackSnapshots).values({
      payload: JSON.stringify(parsed),
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadHybrid33Track(ctx: Ctx): Promise<Hybrid33Track | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.hybrid33TrackSnapshots).orderBy(asc(schema.hybrid33TrackSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return hybrid33TrackSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Desk grades — READ ONLY. The tracker's snapshot files
// (latest.json + snapshots.jsonl history + the 2026-11-11 baseline,
// read verbatim via the privileged handler) carry the Desk's CURRENT
// grade for its 32 tracked names each weekday evening. Since
// 2026-11-24 the tracker is written from the local daily computation
// (grades.json daily_grades, the 16:10 close run) — the DeepMatter
// website is out of the loop entirely — and buildDeskDoc completes
// the doc from that same daily snapshot for the graded names the
// tracker's universe does not carry (see parseDailyGrades), so the
// board's grades are the daily run's grades for all 54 names from
// ONE source. And when the daily run's close date is NEWER than the
// tracker snapshot's — the run lands at 16:10, the tracker
// re-captures it in the evening — the run itself is the current
// snapshot for every name it carries (see buildDeskDoc's fresher-run
// rule, 2026-12-08). Forward snapshots only, never recalculated
// history.
// The stored doc serves: the current Desk grades + the Desk plan date
// (desk_as_of), each name's MOST RECENT Desk grade change anywhere in
// the snapshot history (diffing consecutive snapshots; the baseline
// counts as the first snapshot), the changes in the latest snapshot vs
// the previous one (for the Today panel), and EVERY recorded change
// per ticker (transitions — the chart's Desk grade markers are
// derived from these in getTickerDetail), plus each name's grade
// tenure start (gradeSince — the first snapshot date of the current
// grade's unbroken run, so the board can show how long a grade has
// held; a run reaching the first snapshot starts there, never
// earlier). A change is recorded only
// when the history actually contains it — nothing is fabricated, and
// there is NO Desk history before the 2026-11-11 baseline snapshot.
// If latest.json is missing or unreadable the sync keeps the
// previously stored doc; if none was ever stored, the board simply
// has no Desk data and renders exactly as before.
// ---------------------------------------------------------------------------
const deskChangeSchema = z.object({ from: z.string(), to: z.string(), date: z.string() });
const deskDocSchema = z.object({
  capturedAt: z.string().nullable(),
  deskAsOf: z.string().nullable(),
  deskDisplay: z.string().nullable(),
  grades: z.record(z.string(), z.string()),
  lastChanges: z.record(z.string(), deskChangeSchema),
  latestChanges: z.array(z.object({ ticker: z.string(), from: z.string(), to: z.string() })),
  // Every recorded Desk grade change per ticker across the snapshot
  // history, oldest first. Optional so docs stored before this field
  // existed still parse — the read paths re-sync once when it is
  // absent; buildDeskDoc always writes it.
  transitions: z.record(z.string(), z.array(deskChangeSchema)).optional(),
  // Grade tenure: per ticker, the ET date (YYYY-MM-DD) of the earliest
  // snapshot in the current grade's unbroken run — the date the
  // current Desk grade began, within tracked history. A grade already
  // in place at the first tracked snapshot gets that snapshot's date:
  // tenure never claims more than the tracked span (tracking begins
  // with the 2026-11-11 baseline). Optional for the same stored-doc
  // reason as transitions; buildDeskDoc always writes it.
  gradeSince: z.record(z.string(), z.string()).optional(),
});
type DeskDoc = z.infer<typeof deskDocSchema>;

const deskFileSchema = z.object({
  captured_at: z.string(),
  desk_as_of: z.string().nullable().optional(),
  desk_display: z.string().nullable().optional(),
  grades: z.record(z.string(), z.string()),
});
type DeskFileSnapshot = z.infer<typeof deskFileSchema>;

function parseDeskFileSnapshot(content: string): DeskFileSnapshot | null {
  try {
    return deskFileSchema.parse(JSON.parse(content));
  } catch {
    return null;
  }
}

// The Desk's daily computation (grades.json `daily_grades`, the 16:10
// close run) grades the full watchlist universe — 54 names. Since
// 2026-11-24 the tracker files above are themselves written FROM that
// snapshot (latest.json's own `source` field says so, and its grades
// match daily_grades exactly for every name it carries), but the
// tracker still only carries its legacy 32-name universe — so a name
// the daily run grades A/A+ outside those 32 (CLS, graded A+ on
// 2026-11-25) never reached the board at all: no grade chip, no Today
// change, no buy-candidate row. This parser reads ONLY the daily
// grade rows + the run's close date out of grades.json, server-side,
// so buildDeskDoc can complete the Desk doc from the same single
// source. The rows are never served as a separate grade set — the
// board still shows exactly one grade per name: the Desk's.
const dailyGradesFileSchema = z.object({
  latest_close: z.string().nullable().optional(),
  generated_at: z.string().nullable().optional(),
  daily_grades: z
    .array(
      z.object({
        ticker: z.string(),
        grade: z.string(),
        prior_grade: z.string().nullable().optional(),
      }),
    )
    .optional(),
});
type DailyGrades = { asOf: string; generatedAt: string | null; rows: { ticker: string; grade: string; prior: string | null }[] };

function parseDailyGrades(content: string): DailyGrades | null {
  try {
    const raw = dailyGradesFileSchema.parse(JSON.parse(content));
    if (!raw.latest_close || !raw.daily_grades) return null;
    return {
      asOf: raw.latest_close,
      generatedAt: raw.generated_at ?? null,
      rows: raw.daily_grades.map((r) => ({ ticker: r.ticker.toUpperCase(), grade: r.grade, prior: r.prior_grade ?? null })),
    };
  } catch {
    return null;
  }
}

// Assemble the ordered snapshot history (baseline first, then the
// appended jsonl lines, then latest.json), deduped by captured_at —
// latest.json IS the baseline until the tracker appends a newer
// snapshot, and a jsonl line may repeat the latest snapshot.
function buildDeskDoc(
  latestContent: string,
  historyContent: string | null,
  baselineContent: string | null,
  daily: DailyGrades | null = null,
): DeskDoc | null {
  const latest = parseDeskFileSnapshot(latestContent);
  if (!latest) return null;
  const byCaptured = new Map<string, DeskFileSnapshot>();
  const put = (s: DeskFileSnapshot | null) => {
    if (s) byCaptured.set(s.captured_at, s);
  };
  put(baselineContent ? parseDeskFileSnapshot(baselineContent) : null);
  if (historyContent) {
    for (const line of historyContent.split(/\r?\n/)) {
      const t = line.trim();
      if (t) put(parseDeskFileSnapshot(t));
    }
  }
  put(latest);
  const snaps = [...byCaptured.values()].sort((a, b) => a.captured_at.localeCompare(b.captured_at));
  // Current grades / plan date come from the NEWEST snapshot in the
  // assembled history — in practice latest.json itself, since the
  // tracker rewrites it every run.
  const current = snaps[snaps.length - 1] ?? latest;
  const norm = (g: Record<string, string>): Record<string, string> => {
    const out: Record<string, string> = {};
    for (const [t, v] of Object.entries(g)) out[t.toUpperCase()] = v;
    return out;
  };
  const lastChanges: DeskDoc["lastChanges"] = {};
  const transitions: NonNullable<DeskDoc["transitions"]> = {};
  for (let i = 1; i < snaps.length; i++) {
    const prev = norm(snaps[i - 1]!.grades);
    const cur = norm(snaps[i]!.grades);
    const date = snaps[i]!.captured_at.slice(0, 10);
    for (const ticker of Object.keys(cur)) {
      const from = prev[ticker];
      const to = cur[ticker];
      if (from != null && to != null && from !== to) {
        lastChanges[ticker] = { from, to, date };
        (transitions[ticker] ??= []).push({ from, to, date });
      }
    }
  }
  const latestChanges: DeskDoc["latestChanges"] = [];
  if (snaps.length >= 2) {
    const prev = norm(snaps[snaps.length - 2]!.grades);
    const cur = norm(snaps[snaps.length - 1]!.grades);
    for (const ticker of Object.keys(cur).sort()) {
      const from = prev[ticker];
      const to = cur[ticker];
      if (from != null && to != null && from !== to) latestChanges.push({ ticker, from, to });
    }
  }
  // Grade tenure: walk the snapshot history backwards from the newest
  // snapshot while the name's grade stays at its current value; the
  // run's first snapshot date is when the current grade began (within
  // tracked history — a run reaching the first snapshot starts there,
  // never earlier). A snapshot where the name is absent breaks the
  // run like a different grade does: continuity is only claimed where
  // the history actually shows it.
  const gradeSince: NonNullable<DeskDoc["gradeSince"]> = {};
  const normSnaps = snaps.map((s) => norm(s.grades));
  const currentGrades = norm(current.grades);
  for (const ticker of Object.keys(currentGrades)) {
    const g = currentGrades[ticker];
    let start = normSnaps.length - 1;
    while (start > 0 && normSnaps[start - 1]![ticker] === g) start--;
    gradeSince[ticker] = snaps[start]!.captured_at.slice(0, 10);
  }
  // Fresher daily run wins (2026-12-08 audit fix): the tracker files
  // are written FROM this same daily computation, but on their own
  // evening cadence — when the 16:10 close run has landed and the
  // tracker has not yet re-captured it, the doc must not keep
  // serving the older snapshot's grades under the older date (Dec 8:
  // the run downgraded SNDK A+ → B at the close while the board
  // still showed A+ under "Desk grades · Dec 7"). When the daily
  // run's close date is strictly newer than the tracker's, the run
  // IS the current snapshot: its grades become current for every
  // name it carries; a name whose run grade differs from the shown
  // grade — with the run's own prior_grade matching the shown grade
  // (or the name new to the doc) — records its transition on the
  // run's date and starts its tenure there; and the run's changes
  // become the latest change set. The tracker history still supplies
  // every earlier transition and the tenure of unchanged names. When
  // the dates tie or the tracker is newer, the tracker stands
  // exactly as before.
  let effectiveAsOf = current.desk_as_of ?? null;
  let effectiveCapturedAt = current.captured_at;
  let latestChangesFinal = latestChanges;
  if (daily && daily.asOf > (current.desk_as_of ?? current.captured_at.slice(0, 10))) {
    const dailyChanges: DeskDoc["latestChanges"] = [];
    for (const row of daily.rows) {
      const shown = currentGrades[row.ticker];
      if (shown === row.grade) continue;
      if (row.prior != null && row.prior !== row.grade && (shown == null || row.prior === shown)) {
        const change = { from: row.prior, to: row.grade, date: daily.asOf };
        lastChanges[row.ticker] = change;
        (transitions[row.ticker] ??= []).push(change);
        gradeSince[row.ticker] = daily.asOf;
        dailyChanges.push({ ticker: row.ticker, from: row.prior, to: row.grade });
      } else {
        // The grade moved (or is new) but the run's stated prior
        // cannot anchor a transition against what the board showed —
        // take the run's grade, and claim no tenure for it rather
        // than invent a start date.
        delete gradeSince[row.ticker];
      }
      currentGrades[row.ticker] = row.grade;
    }
    dailyChanges.sort((a, b) => a.ticker.localeCompare(b.ticker));
    latestChangesFinal = dailyChanges;
    effectiveAsOf = daily.asOf;
    if (daily.generatedAt) effectiveCapturedAt = daily.generatedAt;
  }
  // Complete the doc from the daily computation for names the
  // tracker's 32-name universe does not carry (see parseDailyGrades):
  // same source, same run — the tracker copies these very grades for
  // the names it does carry. A merged name whose daily row shows a
  // prior grade different from today's changed on the daily run's own
  // close date: that transition is recorded (chart marker + last
  // change), joins the Today changes when the run's date is the doc's
  // capture date, and starts its tenure that day. A merged name whose
  // grade did not change gets NO gradeSince — when its grade began is
  // not in either file, and tenure is never invented.
  if (daily) {
    const captureDate = current.captured_at.slice(0, 10);
    for (const row of daily.rows) {
      if (row.ticker in currentGrades) continue;
      currentGrades[row.ticker] = row.grade;
      if (row.prior != null && row.prior !== row.grade) {
        const change = { from: row.prior, to: row.grade, date: daily.asOf };
        lastChanges[row.ticker] = change;
        (transitions[row.ticker] ??= []).push(change);
        gradeSince[row.ticker] = daily.asOf;
        if (daily.asOf === captureDate && !latestChanges.some((c) => c.ticker === row.ticker)) {
          latestChanges.push({ ticker: row.ticker, from: row.prior, to: row.grade });
        }
      }
    }
    latestChanges.sort((a, b) => a.ticker.localeCompare(b.ticker));
  }
  return {
    capturedAt: effectiveCapturedAt,
    deskAsOf: effectiveAsOf,
    deskDisplay: current.desk_display ?? null,
    grades: currentGrades,
    lastChanges,
    latestChanges: latestChangesFinal,
    transitions,
    gradeSince,
  };
}

// Read the tracker files through the privileged handler and replace
// the stored Desk doc. Any failure (latest.json missing, malformed)
// keeps the previously stored doc untouched.
async function syncDeskSnapshot(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readDeskTracking, {});
    if (!res.latestFound || !res.latestContent) return false;
    // The daily computation the tracker itself is written from —
    // read alongside so buildDeskDoc can complete the doc for the
    // names outside the tracker's universe. A missing/unreadable
    // grades file just skips the completion, exactly like a missing
    // history file above.
    let daily: DailyGrades | null = null;
    try {
      const g = await ctx.executePrivileged(privileged.readGradesSnapshot, {});
      if (g.found && g.content) daily = parseDailyGrades(g.content);
    } catch {
      /* completion is best-effort; the tracker doc stands on its own */
    }
    const parsed = buildDeskDoc(res.latestContent, res.historyContent, res.baselineContent, daily);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.deskSnapshots);
    await db.insert(schema.deskSnapshots).values({ payload: JSON.stringify(parsed), fetchedAt: new Date() });
    return true;
  } catch {
    return false;
  }
}

async function loadDesk(ctx: Ctx): Promise<DeskDoc | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.deskSnapshots).orderBy(asc(schema.deskSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return deskDocSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Grade markers — READ ONLY. grade_markers_daily.json (written by the
// same grading job as grades.json, after the reset files) carries
// per-ticker Buy / Hold / Sell markers from the DAILY completed-grades
// (C5-V3, DeepSeek tone) sleeve simulated over every session from the
// 2022-10-03 anchor: Buy = position opened at a session (graded A/A+),
// Hold = still held while still graded A/A+ at a session where the
// held name's grade letter changes, Sell = FULL exit (grade below A,
// shares to 0). Trim = PARTIAL exit only — it never fires under the
// daily sleeve's flat sizing; the type stays supported so a future
// sizing change renders automatically. The reset-era grade_markers.json
// remains on disk as the record but is no longer served.
// The `price` in the file is the sleeve simulation's Adj Close — a
// REFERENCE value for tap detail only. Markers are positioned BY DATE at
// the chart bar's own close, never at the file price (the chart's price
// scale is unadjusted closes). A sleeve marker carries a grade letter
// only as the history-derived label: the new grade at a session where
// the grade changed (see the grade-action history section below).
// This code NEVER computes a marker.
// ---------------------------------------------------------------------------
const gradeMarkerSchema = z.object({
  date: z.string(),
  // Sleeve markers are Buy / Hold / Sell / Trim. "GradeChange" is the
  // neutral type for the Desk grade-transition markers derived from
  // the DeepMatter tracker snapshots — never a trade action (see
  // deriveDeskTransitions).
  type: z.enum(["Buy", "Hold", "Sell", "Trim", "GradeChange"]),
  // Trade-log / ledger Adj Close — reference only, never used to position.
  price: z.number(),
  sharesBefore: z.number().nullable(),
  sharesAfter: z.number().nullable(),
  pctBefore: z.number(),
  pctAfter: z.number(),
  reason: z.string(),
  source: z.string(),
});
type GradeMarker = z.infer<typeof gradeMarkerSchema>;

const gradeMarkersDocSchema = z.object({
  generatedAt: z.string().nullable(),
  lastReset: z.string().nullable(),
  markersByTicker: z.record(z.string(), z.array(gradeMarkerSchema)),
});
type GradeMarkersDoc = z.infer<typeof gradeMarkersDocSchema>;

const gradeMarkersFileSchema = z.object({
  generated_at: z.string().nullable().optional(),
  last_reset: z.string().nullable().optional(),
  markers: z.record(
    z.string(),
    z.array(
      z.object({
        date: z.string(),
        type: z.enum(["Buy", "Hold", "Sell", "Trim"]),
        price: z.number(),
        shares_before: z.number().nullable().optional(),
        shares_after: z.number().nullable().optional(),
        pct_account_before: z.number(),
        pct_account_after: z.number(),
        reason: z.string(),
        source: z.string(),
      }),
    ),
  ),
});

function parseGradeMarkersFile(content: string): GradeMarkersDoc | null {
  try {
    const raw = gradeMarkersFileSchema.parse(JSON.parse(content));
    const markersByTicker: Record<string, GradeMarker[]> = {};
    for (const [ticker, list] of Object.entries(raw.markers)) {
      markersByTicker[ticker.toUpperCase()] = list.map((m) => ({
        date: m.date,
        type: m.type,
        price: m.price,
        sharesBefore: m.shares_before ?? null,
        sharesAfter: m.shares_after ?? null,
        pctBefore: m.pct_account_before,
        pctAfter: m.pct_account_after,
        reason: m.reason,
        source: m.source,
      }));
    }
    return { generatedAt: raw.generated_at ?? null, lastReset: raw.last_reset ?? null, markersByTicker };
  } catch {
    return null;
  }
}

// Read the fresh grade_markers_daily.json through the privileged handler
// replace the stored doc. Any failure keeps the stored copy untouched.
async function syncGradeMarkers(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readGradeMarkers, {});
    if (!res.found || !res.content) return false;
    const parsed = parseGradeMarkersFile(res.content);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.gradeMarkerSnapshots);
    await db.insert(schema.gradeMarkerSnapshots).values({
      payload: JSON.stringify(parsed),
      generatedAt: parsed.generatedAt,
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadGradeMarkers(ctx: Ctx): Promise<GradeMarkersDoc | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return gradeMarkersDocSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Per-name grade-action history — READ ONLY. grade_actions_daily.json
// (same grading job) carries, for EVERY ticker, one row per SESSION
// from the 2022-10-03 anchor: the grade, conviction, transition
// `action`, `action_occupancy` and Adj Close, point-in-time — a
// session's grade uses only data available at that session. Same row
// semantics as the reset actions file, at daily cadence. Occupancy:
// Buy = graded A/A+ and NOT held by the daily sleeve entering the
// session; Hold = A/A+ and held; Sell = held and below A; Wait =
// otherwise. The dashboard never computes grades — it stores this
// history verbatim and uses it ONLY to enrich the sleeve markers with
// their session grade / conviction / grade-change label. Since Ani's
// 2026-11-11 Desk-only directive the history's own grades are never
// turned into chart markers or displayed anywhere: the chart's grade
// markers are the DeepMatter Desk transitions (see
// deriveDeskTransitions), and the occupancy / transition actions were
// never markers either.
//
// The parser still normalises any bare `NaN` token (a name with no
// price at a session — pre-IPO periods, all Wait rows, never markers)
// to null before JSON.parse, as the reset file required.
// ---------------------------------------------------------------------------
const historyEntrySchema = z.object({
  resetDate: z.string(),
  grade: z.string(),
  conviction: z.number(),
  action: gradeActionSchema,
  actionOccupancy: gradeActionSchema,
  resetCloseAdj: z.number().nullable(),
});
type HistoryEntry = z.infer<typeof historyEntrySchema>;

const gradeActionsHistoryDocSchema = z.object({
  generatedAt: z.string().nullable(),
  actionsByTicker: z.record(z.string(), z.array(historyEntrySchema)),
});
type GradeActionsHistoryDoc = z.infer<typeof gradeActionsHistoryDocSchema>;

const gradeActionsHistoryFileSchema = z.object({
  generated_at: z.string().nullable().optional(),
  actions: z.record(
    z.string(),
    z.array(
      z.object({
        date: z.string(),
        grade: z.string(),
        conviction: z.number(),
        action: gradeActionSchema,
        action_occupancy: gradeActionSchema,
        close_adj: z.number().nullable().optional(),
      }),
    ),
  ),
});

function parseGradeActionsHistoryFile(content: string): GradeActionsHistoryDoc | null {
  try {
    // Bare NaN tokens (pre-IPO session closes) are not valid JSON — map
    // them to null. The token appears only as a value in this file.
    const raw = gradeActionsHistoryFileSchema.parse(JSON.parse(content.replace(/\bNaN\b/g, "null")));
    const actionsByTicker: Record<string, HistoryEntry[]> = {};
    for (const [ticker, list] of Object.entries(raw.actions)) {
      actionsByTicker[ticker.toUpperCase()] = list.map((a) => ({
        resetDate: a.date,
        grade: a.grade,
        conviction: a.conviction,
        action: a.action,
        actionOccupancy: a.action_occupancy,
        resetCloseAdj: a.close_adj ?? null,
      }));
    }
    return { generatedAt: raw.generated_at ?? null, actionsByTicker };
  } catch {
    return null;
  }
}

async function syncGradeActionsHistory(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readGradeActionsHistory, {});
    if (!res.found || !res.content) return false;
    const parsed = parseGradeActionsHistoryFile(res.content);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.gradeActionHistorySnapshots);
    await db.insert(schema.gradeActionHistorySnapshots).values({
      payload: JSON.stringify(parsed),
      generatedAt: parsed.generatedAt,
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadGradeActionsHistory(ctx: Ctx): Promise<GradeActionsHistoryDoc | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return gradeActionsHistoryDocSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Source freshness — Ani's standing rule (2026-11-12): "it has to work
// real time — nothing should be stale at any time." The file-backed
// panels (Desk grades, the completed-grades snapshot, the #33 strategy
// track, the C5-V3 track, the sleeve markers + grade history) were
// previously re-read ONLY by refreshDashboard (8am/8pm schedule +
// manual Refresh), so an evening source update — the Desk tracker
// capture, the desk nightly record (~19:51 ET), the C5-V3 track update
// (20:05 ET) — could sit unread until the next morning while the board
// kept serving the old capture. Now every stored source doc carries
// its fetchedAt, and any read path that finds its copy older than
// SOURCE_SYNC_MAX_AGE_MS re-reads the source files before serving.
// The syncs are plain local file reads through the privileged
// handlers — cheap, no quote fetches, no web search — so this runs on
// ordinary dashboard loads and on the client's refreshSources poll.
// ---------------------------------------------------------------------------
const SOURCE_SYNC_MAX_AGE_MS = 3 * 60 * 1000;

async function syncFileSourcesIfStale(ctx: Ctx, includeMarkers: boolean): Promise<string | null> {
  const db = ctx.db<typeof schema>();
  const now = Date.now();
  let checkedAt: number | null = null;
  const check = async (
    rows: { fetchedAt: Date }[],
    sync: () => Promise<boolean>,
    reload: () => Promise<{ fetchedAt: Date }[]>,
  ): Promise<void> => {
    let current = rows;
    const last = current[current.length - 1];
    if (!last || now - last.fetchedAt.getTime() > SOURCE_SYNC_MAX_AGE_MS) {
      await sync();
      current = await reload();
    }
    const after = current[current.length - 1];
    if (after) checkedAt = Math.max(checkedAt ?? 0, after.fetchedAt.getTime());
  };
  await check(
    await db.select().from(schema.deskSnapshots).orderBy(asc(schema.deskSnapshots.id)),
    () => syncDeskSnapshot(ctx),
    async () => db.select().from(schema.deskSnapshots).orderBy(asc(schema.deskSnapshots.id)),
  );
  await check(
    await db.select().from(schema.gradeSnapshots).orderBy(asc(schema.gradeSnapshots.id)),
    () => syncGradesSnapshot(ctx),
    async () => db.select().from(schema.gradeSnapshots).orderBy(asc(schema.gradeSnapshots.id)),
  );
  await check(
    await db.select().from(schema.strategyTrackSnapshots).orderBy(asc(schema.strategyTrackSnapshots.id)),
    () => syncStrategyTrack(ctx),
    async () => db.select().from(schema.strategyTrackSnapshots).orderBy(asc(schema.strategyTrackSnapshots.id)),
  );
  await check(
    await db.select().from(schema.c5v3TrackSnapshots).orderBy(asc(schema.c5v3TrackSnapshots.id)),
    () => syncC5v3Track(ctx),
    async () => db.select().from(schema.c5v3TrackSnapshots).orderBy(asc(schema.c5v3TrackSnapshots.id)),
  );
  await check(
    await db.select().from(schema.hybrid33TrackSnapshots).orderBy(asc(schema.hybrid33TrackSnapshots.id)),
    () => syncHybrid33Track(ctx),
    async () => db.select().from(schema.hybrid33TrackSnapshots).orderBy(asc(schema.hybrid33TrackSnapshots.id)),
  );
  if (includeMarkers) {
    await check(
      await db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id)),
      () => syncGradeMarkers(ctx),
      async () => db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id)),
    );
    await check(
      await db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id)),
      () => syncGradeActionsHistory(ctx),
      async () => db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id)),
    );
  }
  // Earnings dates ride the same freshness lane (throttled inside
  // syncEarningsDates to this same cadence; the table has no
  // fetchedAt of its own to check against).
  await syncEarningsDates(ctx);
  return checkedAt != null ? new Date(checkedAt).toISOString() : null;
}

// A chart marker as served to the client: the sleeve marker shape plus
// its origin, the session's grade / conviction (sleeve markers only,
// from the history file), and the grade label to draw (the NEW grade,
// only when the grade changed at that session — null otherwise; no
// grade letters anywhere else).
type ChartMarker = GradeMarker & {
  origin: "sleeve" | "desk";
  grade: string | null;
  conviction: number | null;
  gradeLabel: string | null;
};

// Derive the DESK grade-transition markers for one ticker from the
// Desk tracker's snapshot history (Ani's directive 2026-11-11:
// the Desk's grades are the only grades on the board — no local
// grades, no comparison). One neutral letter-chip marker per recorded
// Desk grade change for the name:
// - Dated by the captured_at DATE of the first snapshot carrying the
//   new grade; there is NO Desk history before the 2026-11-11
//   baseline, so until the tracker records a change a chart carries
//   no grade markers at all — nothing is ever backfilled from the
//   local grading files.
// - Type "GradeChange" — never Buy / Sell / Trim / Hold — carrying
//   the NEW Desk grade letter as both `grade` and `gradeLabel`, no
//   conviction (the Desk publishes none), and the neutral reason
//   "Desk grade changed to <letter> — Desk snapshot <date>".
// - Priced at that session's close from the ticker's own daily bar
//   series (the bar on the snapshot date; the last bar on or before
//   it when the snapshot date is not itself a bar date). Placement is
//   by date at the bar's own close, exactly like the sleeve markers.
// The derivation runs on every getTickerDetail call over the stored
// Desk doc, so a new tracker snapshot re-derives markers for
// whichever ticker is opened — nothing is cached per ticker.
function deriveDeskTransitions(
  changes: { from: string; to: string; date: string }[],
  bars: { date: string; close: number | null }[],
): ChartMarker[] {
  const out: ChartMarker[] = [];
  for (const c of changes) {
    let price = 0;
    for (const b of bars) {
      if (b.date > c.date) break;
      if (b.close != null) price = b.close;
      if (b.date === c.date) break;
    }
    out.push({
      date: c.date,
      type: "GradeChange",
      price,
      sharesBefore: null,
      sharesAfter: null,
      pctBefore: 0,
      pctAfter: 0,
      reason: `Desk grade changed to ${c.to} — Desk snapshot ${c.date}`,
      source: "Desk tracker snapshots",
      origin: "desk",
      grade: c.to,
      conviction: null,
      gradeLabel: c.to,
    });
  }
  return out;
}

// Sleeve markers enriched with the history's grade / conviction at
// their session and the grade-change label (new grade when the grade
// changed at that session, else null). A sleeve date missing from the
// history keeps null grade fields — the marker itself is untouched.
function enrichSleeveMarkers(sleeve: GradeMarker[], entries: HistoryEntry[]): ChartMarker[] {
  const idxByDate = new Map(entries.map((e, k) => [e.resetDate, k]));
  return sleeve.map((m) => {
    const k = idxByDate.get(m.date);
    if (k == null) return { ...m, origin: "sleeve" as const, grade: null, conviction: null, gradeLabel: null };
    const cur = entries[k]!;
    const prev = k > 0 ? entries[k - 1]! : null;
    return {
      ...m,
      origin: "sleeve" as const,
      grade: cur.grade,
      conviction: cur.conviction,
      gradeLabel: prev == null || prev.grade !== cur.grade ? cur.grade : null,
    };
  });
}

// ---------------------------------------------------------------------------
// Seeding of user-owned settings (once; never overwritten by refresh)
// ---------------------------------------------------------------------------
// The corrected zone levels from the 2026-11-18 level audit — shared
// by the first-run seed and the one-time live-row correction in
// ensureSeeds so the two can never drift apart. Provenance is stated
// in each label (Ani's rule: a level is a zone with its basis, or it
// is not a level).
const IREN_SUPPORT_ZONE: Level = { label: "Support zone · full-history cluster · 6 touches", price: 14.95, priceHi: 16.09, kind: "support" };
// 647.05 is a single dated extreme (the Nov 5, 2026 low, 1 touch), NOT
// a zone — a zone carries two distinct edges. It is labelled and stored
// as the single it is (corrected 2026-11-25: it previously shipped as a
// "zone" whose high edge equalled its low edge).
const QQQ_SUPPORT_ZONE: Level = { label: "Support — Nov 5, 2026 low · 1 touch (weak)", price: 647.05, kind: "support" };
const QQQ_BEAR_ZONE: Level = { label: "Bear support zone · 6 touches", price: 591.33, priceHi: 610.15, kind: "support" };

async function ensureSeeds(ctx: Ctx) {
  const db = ctx.db<typeof schema>();
  const existing = await db.select().from(schema.tickerSettings);
  if (existing.length === 0) {
    await db.insert(schema.tickerSettings).values([
      {
        ticker: "IREN",
        shares: 8514,
        entryPrice: 22.46,
        // Corrected 2026-11-18 per the level audit (§5): the old seed
        // carried Break-even 24.28 (a retired, exited position's
        // basis), Pivot 23.34 and Resistance 24.50 (no basis in any
        // bar, pivot calc or zone) and a bare Support 2 at 15.23.
        // What remains carries its provenance in its label: 22.46 is
        // Ani's current cost basis — a position fact, never a level;
        // 17.16 is the 2026-11-05 low, 1 touch (weak); the support
        // zone is the full-history cluster [14.95–16.09], 6 touches,
        // with the trigger on its low edge. Pivots are NOT seeded —
        // they roll in fresh at serve time (see mergeRollingLevels).
        levels: JSON.stringify([
          { label: "Break-even — his cost basis", price: 22.46, kind: "breakeven" },
          { label: "Support — Nov 5, 2026 low · 1 touch (weak)", price: 17.16, kind: "support" },
          IREN_SUPPORT_ZONE,
        ] satisfies Level[]),
      },
      {
        ticker: "QQQ",
        shares: 400,
        entryPrice: null,
        // Corrected 2026-11-18 per the level audit (§§4–5): the old
        // seed froze one-day Nov 6 computations as constants (Pivot
        // 658.21, Resistance 662.41, 200-day 680.89) and carried a
        // bare Bear level 608 with no basis. Pivots and the 200-day
        // now roll in fresh at serve time (mergeRollingLevels + the
        // snapshot's SMA200); the saved rows are the two grounded
        // zones: 647.05 (Nov 5, 2026 low, 1 touch — the zone engine's
        // own support zone) and the 6-touch bear support zone
        // [591.33–610.15] that replaces the bare 608 single.
        levels: JSON.stringify([QQQ_SUPPORT_ZONE, QQQ_BEAR_ZONE] satisfies Level[]),
      },
      {
        ticker: "VIX",
        shares: null,
        entryPrice: null,
        levels: JSON.stringify([{ label: "VIX ref (Nov 6 close)", price: 25.64, kind: "reference" }] satisfies Level[]),
      },
    ]);
  }
  const earn = await db.select().from(schema.earnings);
  if (earn.length === 0) {
    await db.insert(schema.earnings).values([{ ticker: "CRWV", eventDate: "2026-11-10", label: "CoreWeave earnings — Tue Nov 10, after close" }]);
  }
  const majors = await db.select().from(schema.majorEvents);
  if (majors.length === 0) {
    await db.insert(schema.majorEvents).values([
      { eventDate: "2026-11-03", endDate: "2026-11-05", label: "Midterm elections — results Nov 4; Texas data-center policy risk", scope: "all" },
    ]);
  }
  // FOMC under Chair Warsh is a standing high-uncertainty catalyst with
  // NO assumed direction — Warsh gives no forward guidance, so the
  // morning's gaps/futures decide. It was a guard event until the
  // 2026-12-02 test #89 verdict (Warsh-regime event study, n=4): the
  // FOMC window showed no edge, so the FOMC leg was REMOVED from the
  // catalyst guard the same day — FOMC is context only now. The
  // meetings stay on the Catalysts calendar scoped "context", which
  // the guard never arms on (isGuardEvent). Next meeting Dec 8–9,
  // 2026, decision Wed Dec 9 (Federal Reserve calendar, cross-checked
  // Nov 7, 2026). Added independently of the first-run seed above so
  // existing installs get it too; never duplicated.
  const hasFomcDec = majors.some((m) => m.eventDate === "2026-12-09");
  if (!hasFomcDec) {
    await db.insert(schema.majorEvents).values([
      {
        eventDate: "2026-12-09",
        endDate: null,
        label: "FOMC rate decision — Dec 8–9 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction",
        scope: "context",
      },
    ]);
  }
  // The 2027 FOMC decision days (gap audit 2026-11-13): the stock
  // system's catalyst calendar was extended through Oct 2027 on
  // 2026-11-13, but the dashboard's guard calendar still stopped at
  // Dec 2026, so no 2027 guard window could ever arm here. Dates are
  // the Federal Reserve FOMC meeting calendar's 2027 rate-setting
  // decision days (federalreserve.gov/monetarypolicy/
  // fomccalendars.htm, page last updated 2026-11-12), copied from
  // the system's catalyst_calendar.json which records the same
  // extension and its verification. The Nov 16–17, 2027 meeting is
  // a Monetary Policy Strategy Meeting, not rate-setting, and is
  // deliberately NOT a guard event. Inserted per date, like the
  // Dec 2026 meeting above, so existing installs pick the calendar
  // up on their next load; never duplicated. Since the 2026-12-02
  // test #89 verdict the rate-setting meetings are context too
  // (scope "context" — see the Dec 2026 block above), not guards.
  const FOMC_2027: { eventDate: string; label: string }[] = [
    { eventDate: "2027-01-27", label: "FOMC rate decision — Jan 26–27 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction" },
    { eventDate: "2027-03-17", label: "FOMC rate decision — Mar 16–17 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction" },
    { eventDate: "2027-04-28", label: "FOMC rate decision — Apr 27–28 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction" },
    { eventDate: "2027-06-09", label: "FOMC rate decision — Jun 8–9 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction" },
    { eventDate: "2027-07-28", label: "FOMC rate decision — Jul 27–28 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction" },
    { eventDate: "2027-09-15", label: "FOMC rate decision — Sep 14–15 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction" },
    { eventDate: "2027-10-27", label: "FOMC rate decision — Oct 26–27 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction" },
  ];
  for (const f of FOMC_2027) {
    if (!majors.some((m) => m.eventDate === f.eventDate)) {
      await db.insert(schema.majorEvents).values([{ eventDate: f.eventDate, endDate: null, label: f.label, scope: "context" }]);
    }
  }
  // Correction (2026-12-02, test #89): FOMC rows seeded as guard
  // events (scope "all") before the FOMC leg was removed are
  // re-scoped to "context" in the live table too — matched by their
  // label, only while still scoped "all", so the correction lands
  // exactly once and never touches a row whose scope was set any
  // other way.
  const fomcRows = await db.select().from(schema.majorEvents);
  for (const m of fomcRows) {
    if (m.scope === "all" && m.label.startsWith("FOMC rate decision")) {
      await db.update(schema.majorEvents).set({ scope: "context" }).where(eq(schema.majorEvents.id, m.id));
    }
  }
  // IREN position note for the Today panel: on 2026-11-11 Ani sold all
  // her IREN shares and sold 100 IREN $20 puts expiring Fri Nov 13,
  // 2026 (confirmed by her in chat; dashboard IREN settings were set to
  // 0 shares the same day). Seeded ONCE as a settings entry — only
  // while the note column is still null (never set); from then on it is
  // hers to edit or clear through updateSettings like any other
  // setting. The note drops off the Today panel automatically after
  // its note_until date (the Friday close it describes).
  const irenRows = await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "IREN"));
  const irenRow = irenRows[0];
  if (irenRow && irenRow.note == null) {
    await db
      .update(schema.tickerSettings)
      .set({
        note: "short 100 × $20 puts exp Fri Nov 13 — assignment below $20 at Fri close",
        noteUntil: "2026-11-13",
      })
      .where(eq(schema.tickerSettings.ticker, "IREN"));
  }

  // Level-audit corrections (2026-11-18, audit §5) applied to the LIVE
  // settings rows. The seed above only governs a fresh install; rows
  // already in the DB still carried the audited-bad levels, so they
  // are corrected here — surgically, and only while the row still
  // matches the audited fingerprint (the no-basis values present).
  // Shares, entry price, note-until and any other level the user has
  // saved are preserved exactly; once corrected, the fingerprint is
  // gone and this block never touches the row again.
  const near = (a: number, b: number) => Math.abs(a - b) < 0.005;
  const parseLevels = (raw: string): Level[] => {
    try {
      const parsed = JSON.parse(raw) as Level[];
      return Array.isArray(parsed) ? parsed.filter((l) => typeof l?.price === "number") : [];
    } catch {
      return [];
    }
  };
  const freshIren = irenRows[0];
  if (freshIren) {
    const levels = parseLevels(freshIren.levels);
    const badSingles = [23.34, 24.5, 24.28, 18.51];
    const hasBad = levels.some((l) => badSingles.some((v) => near(l.price, v))) || levels.some((l) => near(l.price, 15.23) && l.priceHi == null);
    let nextNote = freshIren.note;
    if (hasBad) {
      const out: Level[] = [];
      for (const l of levels) {
        if (badSingles.some((v) => near(l.price, v))) continue; // 23.34 / 24.50 / 24.28 / frozen 18.51 — out
        if (near(l.price, 15.23) && l.priceHi == null) {
          out.push(IREN_SUPPORT_ZONE); // the bare single becomes the zone it sat inside
          continue;
        }
        if (near(l.price, 17.16) && l.kind === "support") {
          out.push({ ...l, label: "Support — Nov 5, 2026 low · 1 touch (weak)" });
          continue;
        }
        if (l.kind === "breakeven") {
          out.push({ ...l, label: "Break-even — his cost basis" });
          continue;
        }
        out.push(l);
      }
      if (!out.some((l) => l.kind === "support" && l.priceHi != null)) out.push(IREN_SUPPORT_ZONE);
      if (!out.some((l) => l.kind === "breakeven")) out.unshift({ label: "Break-even — his cost basis", price: 22.46, kind: "breakeven" });
      await db
        .update(schema.tickerSettings)
        .set({ levels: JSON.stringify(out) })
        .where(eq(schema.tickerSettings.ticker, "IREN"));
    }
    // The settings note carried the trim rule keyed to the frozen
    // $18.51 — restate it on the zone: the trigger is a close below
    // the zone's low edge; a close inside the zone is tested, not
    // broken. The 15% share count is recomputed from the row's own
    // shares, and the rest of the note is preserved verbatim.
    if (nextNote != null && nextNote.includes("18.51")) {
      const trim = freshIren.shares != null ? ` ≈ ${Math.round(freshIren.shares * 0.15).toLocaleString("en-US")} sh` : "";
      let fixed = nextNote.replace(
        /close < \$18\.51[^·]*$/,
        `support zone $14.95–$16.09 (full-history cluster, 6 touches) — close below $14.95 w/ vol → trim 15%${trim} · a close inside the zone = tested, not broken`,
      );
      if (fixed === nextNote) fixed = nextNote.replaceAll("$18.51", "$14.95 (zone low)");
      nextNote = fixed;
    }
    if (nextNote !== freshIren.note) {
      await db.update(schema.tickerSettings).set({ note: nextNote }).where(eq(schema.tickerSettings.ticker, "IREN"));
    }
  }
  const qqqRows = await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "QQQ"));
  const freshQqq = qqqRows[0];
  if (freshQqq) {
    const levels = parseLevels(freshQqq.levels);
    const frozen = [658.21, 662.41, 680.89];
    const hasFrozen = levels.some((l) => frozen.some((v) => near(l.price, v))) || levels.some((l) => near(l.price, 608));
    if (hasFrozen) {
      const out: Level[] = [];
      for (const l of levels) {
        if (frozen.some((v) => near(l.price, v))) continue; // frozen Nov 6 pivot / R1 / SMA200 — they roll in fresh now
        if (near(l.price, 608)) {
          out.push(QQQ_BEAR_ZONE); // the bare single becomes the 6-touch zone it sat inside
          continue;
        }
        if (near(l.price, 647.05) && l.kind === "support") {
          out.push(QQQ_SUPPORT_ZONE);
          continue;
        }
        out.push(l);
      }
      if (!out.some((l) => l.priceHi === 610.15)) out.push(QQQ_BEAR_ZONE);
      if (!out.some((l) => near(l.price, 647.05))) out.unshift(QQQ_SUPPORT_ZONE);
      await db
        .update(schema.tickerSettings)
        .set({ levels: JSON.stringify(out) })
        .where(eq(schema.tickerSettings.ticker, "QQQ"));
    }
  }

  // Nov 25, 2026 position corrections — Ani confirmed these counts in
  // chat after the full-dashboard audit found the rows stale (IREN
  // still showed the pre-sale 10,109, QQQ showed 0, SNDK had no row).
  // IREN 8,514 sh (8,405 Individual + 109 HSA; the Nov 24 sale of
  // 1,095 sh @ $12.795 posted), QQQ 400 sh (Rollover), SNDK 755 sh
  // (355 Rollover + 400 Individual, rotation staging). Every write is
  // fingerprint-guarded so it lands exactly once and never overwrites
  // a later user edit: IREN only while the row still carries the
  // stale 10,109 count / note, QQQ only while it still reads 0,
  // SNDK only while no row exists.
  const irenPos = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "IREN")))[0];
  if (irenPos) {
    const patch: { shares?: number; note?: string; noteUntil?: string; levels?: string } = {};
    if (irenPos.shares === 10109) patch.shares = 8514;
    if (irenPos.note != null && irenPos.note.includes("10,109")) {
      // Same note, restated on the Nov 25 Plaid pull: counts and the
      // account split updated, IRE restated at 45,600, the trim share
      // count recomputed at 15% of 8,514; the unverified Nov 13 cash
      // figure is dropped rather than carried forward stale.
      patch.note =
        "Plaid verified Nov 25: 8,514 common — 8,405 Individual @ $22.46 + 109 HSA @ $19.97 · IRAs hold 45,600 IRE (2× ETF), no common · support zone $14.95–$16.09 (full-history cluster, 6 touches) — close below $14.95 w/ vol → trim 15% ≈ 1,277 sh · a close inside the zone = tested, not broken";
      patch.noteUntil = "2026-12-31";
    }
    // Pronoun correction (Ani is he/him, corrected 2026-11-21): the
    // break-even label still read "her cost basis".
    const lv = parseLevels(irenPos.levels);
    if (lv.some((l) => l.label.includes("her cost basis"))) {
      patch.levels = JSON.stringify(
        lv.map((l) => (l.label.includes("her cost basis") ? { ...l, label: l.label.replace("her cost basis", "his cost basis") } : l)),
      );
    }
    if (Object.keys(patch).length > 0) {
      await db.update(schema.tickerSettings).set(patch).where(eq(schema.tickerSettings.ticker, "IREN"));
    }
  }
  const qqqPos = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "QQQ")))[0];
  if (qqqPos) {
    const patch: { shares?: number; levels?: string } = {};
    if (qqqPos.shares === 0) patch.shares = 400;
    // The 647.05 "zone" whose high edge equalled its low edge becomes
    // the dated single it actually is (see QQQ_SUPPORT_ZONE).
    const lv = parseLevels(qqqPos.levels);
    if (lv.some((l) => near(l.price, 647.05) && l.priceHi != null && near(l.priceHi, 647.05))) {
      patch.levels = JSON.stringify(
        lv.map((l) => (near(l.price, 647.05) && l.priceHi != null && near(l.priceHi, 647.05) ? QQQ_SUPPORT_ZONE : l)),
      );
    }
    if (Object.keys(patch).length > 0) {
      await db.update(schema.tickerSettings).set(patch).where(eq(schema.tickerSettings.ticker, "QQQ"));
    }
  }
  const sndkRow = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "SNDK")))[0];
  if (!sndkRow) {
    await db.insert(schema.tickerSettings).values({ ticker: "SNDK", shares: 600, entryPrice: null, levels: "[]" });
  } else if (sndkRow.shares === 755) {
    // Dec 8, 2026 position correction: the Nov 25 seed carried the
    // statement's 755 sh (355 Rollover + 400 Individual); the
    // positions file of record (current-holdings.json, reconciled
    // from Schwab eConfirms) carries 600 sh, all Individual — the
    // count the Rotation donut already used while this row still
    // read 755 and the detail view's position line priced 755.
    // Fingerprint-guarded like the Nov 25 corrections above: lands
    // only while the row still reads exactly 755, never overwrites
    // a later user edit.
    await db.update(schema.tickerSettings).set({ shares: 600 }).where(eq(schema.tickerSettings.ticker, "SNDK"));
  }
}

async function loadSettings(ctx: Ctx): Promise<z.infer<typeof settingsSchema>[]> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.tickerSettings);
  return rows.map((r) => {
    let levels: Level[] = [];
    try {
      levels = (JSON.parse(r.levels) as Level[]).filter((l) => typeof l?.price === "number");
    } catch {
      levels = [];
    }
    return { ticker: r.ticker, shares: r.shares, entryPrice: r.entryPrice, levels, note: r.note ?? null, noteUntil: r.noteUntil ?? null };
  });
}

async function loadSnapshots(ctx: Ctx): Promise<Snapshot[]> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.snapshots);
  const out: Snapshot[] = [];
  for (const r of rows) {
    try {
      // Live valuations: the stored price is the last polled price,
      // so every serve recomputes the price-driven multiples from
      // it + the stored fundamentals (see applyLiveValuation). The
      // board, the watchlist snippets and the sector medians are
      // therefore always on the live basis, even between polls.
      out.push(applyLiveValuation(snapshotSchema.parse(JSON.parse(r.payload))));
    } catch {
      /* skip corrupt row */
    }
  }
  return out;
}

// Full OHLC points are stored inside the snapshot row's payload JSON under
// `points` — loadSnapshots' schema strips them for the list view; detail
// reads the raw row. `wkBars` holds real weekly OHLCV bars (260 weeks
// back to Nov 2021), stored ONLY for tickers that have grade markers:
// the provider caps DAILY history at the most recent ~260 bars, so the
// weekly series is the only chart history that reaches the earliest
// grade markers (KLAC back to 2022-10-03). Display-only.
// `moBars` holds real monthly OHLCV bars (back to Jan 2021, provider
// `interval: "1mo"` — probed 2026-11-08: 71 bars for MU), stored for
// marker tickers at refresh and lazily backfilled for any ticker on
// detail open: the Monthly chart is the one view where EVERY grade
// marker (2022–2025 included) resolves to its own bar by date. Also
// display-only — nothing else reads these bars.
async function loadRawPayload(ctx: Ctx, ticker: string): Promise<{ snap: Snapshot; points: Bar[]; wkPoints: { date: string; close: number }[]; wkBars: Bar[]; moBars: Bar[] } | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
  const row = rows[0];
  if (!row) return null;
  try {
    const raw = JSON.parse(row.payload) as { points?: Bar[]; wkPoints?: { date: string; close: number }[]; wkBars?: Bar[]; moBars?: Bar[] };
    return {
      snap: applyLiveValuation(snapshotSchema.parse(raw)),
      points: Array.isArray(raw.points) ? raw.points : [],
      wkPoints: Array.isArray(raw.wkPoints) ? raw.wkPoints.filter((w) => typeof w?.date === "string" && typeof w?.close === "number") : [],
      wkBars: Array.isArray(raw.wkBars) ? raw.wkBars.filter((b) => typeof b?.date === "string") : [],
      moBars: Array.isArray(raw.moBars) ? raw.moBars.filter((b) => typeof b?.date === "string") : [],
    };
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Calculated levels for any ticker (from its own recent price data)
// ---------------------------------------------------------------------------
function calculatedLevels(snap: Snapshot, points: Bar[]): Level[] {
  const last = points[points.length - 1];
  const levels: Level[] = [];
  if (last && last.high != null && last.low != null && last.close != null) {
    const pivot = (last.high + last.low + last.close) / 3;
    levels.push({ label: "Pivot (calc)", price: Math.round(pivot * 100) / 100, kind: "pivot" });
    levels.push({ label: "Resistance R1 (calc)", price: Math.round((2 * pivot - last.low) * 100) / 100, kind: "resistance" });
    levels.push({ label: "Support S1 (calc)", price: Math.round((2 * pivot - last.high) * 100) / 100, kind: "support" });
  }
  if (snap.swingHigh20 != null) levels.push({ label: "20-day high", price: snap.swingHigh20, kind: "resistance" });
  if (snap.swingLow20 != null) levels.push({ label: "20-day low", price: snap.swingLow20, kind: "support" });
  if (snap.ema21 != null) levels.push({ label: "21 EMA", price: Math.round(snap.ema21 * 100) / 100, kind: "reference" });
  return levels;
}

// For a ticker WITH saved levels, the saved rows used to replace the
// calculated ones wholesale — which is how frozen one-day pivots
// (QQQ's Nov 6 P 658.21 / R1 662.41, IREN's "S1" 18.51 from the Nov 12
// bar) stayed on the board for days as constants (level audit,
// 2026-11-18). Now the rolling members are merged in fresh on every
// serve: the classic pivot family (P / R1 / S1) computed from the
// latest stored bar — the same computation zones_trendlines.json
// carries — plus the rolling 200-day SMA from the snapshot. Saved
// levels keep their slots; a rolling level within 0.5% of a saved one
// is dropped so the two never double-draw. The saved rows themselves
// hold only what must not roll: zones with provenance, dated
// extremes, her cost basis.
function mergeRollingLevels(saved: Level[], snap: Snapshot, points: Bar[]): Level[] {
  const rolling = calculatedLevels(snap, points).filter((l) => l.label.includes("(calc)"));
  if (snap.sma200 != null) rolling.push({ label: "200-day SMA (rolling)", price: Math.round(snap.sma200 * 100) / 100, kind: "reference" });
  const out = [...saved];
  for (const r of rolling) {
    if (out.some((l) => Math.abs(l.price - r.price) / r.price < 0.005)) continue;
    out.push(r);
  }
  return out;
}

function buildActionable(
  snap: Snapshot,
  levels: Level[],
  qqq: Snapshot | null,
  isHolding: boolean,
  guardLabel?: string | null,
  downgradeLabel?: string | null,
): z.infer<typeof actionableSchema> {
  const price = snap.price;
  // The pivot is a real pivot level or nothing — never the 9 EMA
  // wearing the pivot's name (Ani's doctrine: EMAs are context, never
  // decision levels; the mislabel was flagged in the 2026-11-25
  // audit). With no pivot on file the headline says so plainly.
  const pivot = levels.find((l) => l.kind === "pivot")?.price ?? null;
  // Trader's read (2026-11-13 pass): a level the price has already
  // cleared is not "next" anything. Resistance = the nearest rung
  // strictly ABOVE price; when none exists the plan says "above all
  // levels" instead of naming a cleared level as the target (QQQ at
  // $688 was being told "next resistance 662.41 · close >662.41 →
  // confirmed" — both already true, so the plan read as stale). The
  // lose-ladder likewise uses only rungs strictly BELOW price, and a
  // saved 200-day reference (kind "reference", label names it) counts
  // as a rung — it is the gate level a trader watches (QQQ's ladder
  // quoted 647.05 while the 200-day at 680.89 sat 1% under price).
  // The calculated 21 EMA reference row is NOT a rung (a moving line,
  // excluded from the chart lines for the same reason).
  const resistance = price != null
    ? levels.filter((l) => l.kind === "resistance").map((l) => l.price).filter((p) => p > price).sort((a, b) => a - b)[0] ?? null
    : levels.filter((l) => l.kind === "resistance").map((l) => l.price).sort((a, b) => a - b)[0] ?? null;
  const ladderBelow = price != null
    ? [...new Set(
        levels
          .filter((l) => l.price < price && (l.kind === "support" || (l.kind === "reference" && /200/.test(l.label))))
          .map((l) => l.price),
      )].sort((a, b) => b - a)
    : [];
  const support = ladderBelow[0] ?? null;
  const support2 = ladderBelow[1] ?? (snap.swingLow20 != null && (support == null || snap.swingLow20 < support) ? snap.swingLow20 : null);
  // The lowest DECISION support: calculated pivot-family levels
  // (labels carry "(calc)") are rolling references, not decision
  // levels — IREN's calc S1 at 11.76 sat under its $14.95 support
  // zone and silently became the "lowest support", which is why the
  // below-support read never fired there. The 20-day swing low (a
  // grounded extreme, no "(calc)" tag) still counts for names whose
  // levels are all calculated.
  const lowestSupport = levels.filter((l) => l.kind === "support" && !l.label.includes("(calc)")).map((l) => l.price).sort((a, b) => a - b)[0] ?? null;
  const breakeven = levels.find((l) => l.kind === "breakeven")?.price ?? null;
  const qqqUp = qqq != null && (qqq.changePercent ?? 0) > 0;
  let signals = 0;
  if (price != null && snap.ema9 != null && price > snap.ema9) signals++;
  if (price != null && snap.ema21 != null && price > snap.ema21) signals++;
  if (snap.ema9 != null && snap.ema21 != null && snap.ema9 > snap.ema21) signals++;
  if ((snap.ret5d ?? 0) > 0) signals++;
  if ((snap.volRatio ?? 0) > 1.2) signals++;
  let strength = signals >= 2 ? `STRONG — ${signals} signals agree` : signals === 1 ? "WEAK — single signal" : "WEAK — no confirming signals";
  if (guardLabel) strength = `WEAK — guard on (${guardLabel}) · STRONG → WAIT`;
  else if (downgradeLabel) strength = `WEAK — downgraded (${downgradeLabel}) · STRONG → WAIT`;

  // Verdict-first lines (Ani, 2026-11-13: clear, concise, confident —
  // one decisive verb, the levels, the trigger; uncertainty lives in
  // the WAIT state + its named level, never in hedged wording; no
  // per-card disclaimer — that lives once in the board footer).
  let headline: string;
  if (price == null) headline = "No price yet — tap Refresh.";
  else if (breakeven != null && price >= breakeven) headline = `TRIM — above break-even ${fmt(breakeven)}`;
  // Below EVERY saved support outranks the pivot branches: the pivot
  // here can be the rolling calculated one (a reference recomputed
  // from the latest bar), and a headline of "HOLD — above pivot
  // 12.43" for a name sitting under its decision support zone
  // contradicted the board's own "Below support — risk-off" status
  // word on the same row (IREN at $12.85 vs the $14.95 zone low,
  // 2026-11-26). The zone state is the decision fact; it leads.
  else if (lowestSupport != null && price < lowestSupport)
    headline = `${isHolding ? "HOLD" : "WAIT"} — below support ${fmt(lowestSupport)} · under all support`;
  else if (pivot != null && price >= pivot)
    headline = `HOLD — above pivot ${fmt(pivot)} · ${breakeven != null ? `next break-even ${fmt(breakeven)}` : resistance != null ? `next resistance ${fmt(resistance)}` : "above all levels"}`;
  // A held name below its pivot is a HOLD with an exit trigger, not a
  // WAIT — WAIT is the non-holder's verb, and the action panel's chip
  // for the same position already says HOLD; the two must never
  // contradict (2026-11-13 trader's pass).
  else if (pivot != null) headline = `${isHolding ? "HOLD" : "WAIT"} — below pivot ${fmt(pivot)}`;
  else headline = `${isHolding ? "HOLD" : "WAIT"} — no pivot on file${support != null ? ` · nearest support ${fmt(support)}` : ""}`;

  const lines: string[] = [headline];
  if (pivot != null && resistance != null)
    lines.push(`Holds ${fmt(pivot)} (15–30m) + QQQ ${qqqUp ? "up" : "firm"} → ${fmt(resistance)}`);
  if (breakeven != null && resistance != null && resistance > breakeven)
    lines.push(`Close >${fmt(breakeven)} + QQQ up → trim ${fmt(breakeven)}–${fmt(resistance)}`);
  else if (resistance != null)
    lines.push(`Close >${fmt(resistance)} → confirmed (${isHolding ? "trim zone above" : "hold, not touch"})`);
  else if (breakeven != null)
    lines.push(`Close >${fmt(breakeven)} → trim zone`);
  if (support != null)
    lines.push(`Loses ${fmt(support)} → weak${support2 != null ? ` · next ${fmt(support2)}` : ""}`);
  if (lowestSupport != null && price != null && price < lowestSupport)
    lines.push(`Below ${fmt(lowestSupport)} — under all support`);
  if (guardLabel)
    lines.push(`Guard on (${guardLabel}) — no new entries until clear, even on a reclaim`);
  else if (downgradeLabel)
    lines.push(`Downgraded (${downgradeLabel}) — STRONG reads WEAK / Wait until it clears`);
  return { headline, strength, lines };
}

// week. Gives every ticker a weekly 9/21 EMA (the refresh used to fetch
// real weekly bars only for IREN/QQQ) for the detail view's weekly EMA
// stats, computed the same way for the whole watchlist.
function weeklyCloses(points: Bar[]): number[] {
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
function aggregateWeekly(points: Bar[]): Bar[] {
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
function repairPeriodTail(bars: Bar[], points: Bar[], keyOf: (date: string) => string): Bar[] {
  if (bars.length === 0 || points.length === 0) return bars;
  const lastDaily = points[points.length - 1]!;
  if (lastDaily.close == null) return bars;
  const currentKey = keyOf(lastDaily.date);
  const lastBar = bars[bars.length - 1]!;
  if (lastBar.date > currentKey) return bars;
  const inPeriod = points.filter((p) => p.close != null && keyOf(p.date) === currentKey);
  if (inPeriod.length === 0) return bars;
  const first = inPeriod[0]!;
  const last = inPeriod[inPeriod.length - 1]!;
  const highs = inPeriod.map((b) => b.high).filter((v): v is number => v != null);
  const lows = inPeriod.map((b) => b.low).filter((v): v is number => v != null);
  const vols = inPeriod.map((b) => b.volume).filter((v): v is number => v != null);
  const agg: Bar = {
    date: currentKey,
    open: first.open,
    high: highs.length ? Math.max(...highs) : null,
    low: lows.length ? Math.min(...lows) : null,
    close: last.close,
    volume: vols.length ? vols.reduce((a, b) => a + b, 0) : null,
  };
  if (lastBar.date === currentKey) {
    if (lastBar.close === lastDaily.close) return bars;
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
// ---------------------------------------------------------------------------
type ZoneBand = { lo: number; hi: number; touches: number; lastTouch: string };
type Trendline = { p1: [string, number]; p2: [string, number]; slopePerDay: number; valueAsof: number; asof: string; broken: boolean; breakDate: string | null };

// A trendline's value on a date, evaluated exactly as the chart draws
// it (first-anchor price + per-calendar-day slope × days).
function trendlineValueAtDate(tl: Trendline, date: string): number {
  const days = Math.round((Date.parse(`${date}T12:00:00Z`) - Date.parse(`${tl.p1[0]}T12:00:00Z`)) / 86400000);
  return tl.p1[1] + tl.slopePerDay * days;
}

function computeZonesTrendlines(points: Bar[]): {
  asOf: string;
  lastClose: number;
  atr14: number;
  supportZone: ZoneBand | null;
  resistanceZone: ZoneBand | null;
  insideZone: (ZoneBand & { kind: "support" | "resistance" }) | null;
  trendlines: { descending: Trendline | null; ascending: Trendline | null };
} | null {
  const bars = points.filter((p) => p.close != null && p.high != null && p.low != null);
  if (bars.length < 60) return null;
  const atrVal = atr(bars);
  if (atrVal == null) return null;
  const last = bars[bars.length - 1]!.close!;
  const r2 = (n: number) => Math.round(n * 100) / 100;

  // Fractal swing points: (index, price, date) per side.
  const W = 5;
  const highs: { i: number; price: number; date: string }[] = [];
  const lows: { i: number; price: number; date: string }[] = [];
  for (let i = W; i < bars.length - W; i++) {
    const h = bars[i]!.high!;
    const l = bars[i]!.low!;
    let isHigh = true;
    let isLow = true;
    for (let j = i - W; j <= i + W; j++) {
      if (bars[j]!.high! > h) isHigh = false;
      if (bars[j]!.low! < l) isLow = false;
    }
    if (isHigh) highs.push({ i, price: h, date: bars[i]!.date });
    if (isLow) lows.push({ i, price: l, date: bars[i]!.date });
  }

  // Cluster swing extremes into bands: an extreme joins the first cluster
  // whose seed is within `width`; the band is [min, max] of its members.
  const cluster = (pts: { i: number; price: number; date: string }[], width: number): ZoneBand[] => {
    const clusters: { seed: number; lo: number; hi: number; members: { price: number; date: string }[] }[] = [];
    for (const p of pts) {
      let placed = false;
      for (const c of clusters) {
        if (Math.abs(p.price - c.seed) <= width) {
          c.members.push({ price: p.price, date: p.date });
          c.lo = Math.min(c.lo, p.price);
          c.hi = Math.max(c.hi, p.price);
          placed = true;
          break;
        }
      }
      if (!placed) clusters.push({ seed: p.price, lo: p.price, hi: p.price, members: [{ price: p.price, date: p.date }] });
    }
    return clusters.map((c) => ({
      lo: r2(c.lo),
      hi: r2(c.hi),
      touches: c.members.length,
      lastTouch: c.members.reduce((mx, m) => (m.date > mx ? m.date : mx), c.members[0]!.date),
    }));
  };
  const width = 0.5 * atrVal;
  const supClusters = cluster(lows, width);
  const resClusters = cluster(highs, width);
  const supportZone = supClusters
    .filter((z) => z.hi < last)
    .sort((a, b) => b.hi - a.hi)[0] ?? null;
  const resistanceZone = resClusters
    .filter((z) => z.lo > last)
    .sort((a, b) => a.lo - b.lo)[0] ?? null;
  let insideZone: (ZoneBand & { kind: "support" | "resistance" }) | null = null;
  for (const z of supClusters) if (z.lo <= last && last <= z.hi) { insideZone = { ...z, kind: "support" }; break; }
  if (!insideZone) for (const z of resClusters) if (z.lo <= last && last <= z.hi) { insideZone = { ...z, kind: "resistance" }; break; }

  // Major swing points: greedy from the newest, >= 20 sessions apart.
  const major = (pts: { i: number; price: number; date: string }[]) => {
    const kept: { i: number; price: number; date: string }[] = [];
    for (let k = pts.length - 1; k >= 0; k--) {
      const p = pts[k]!;
      if (kept.length === 0 || kept[kept.length - 1]!.i - p.i >= 20) kept.push(p);
    }
    return kept.reverse();
  };
  const mkLine = (a: { price: number; date: string }, b: { price: number; date: string }, kind: "desc" | "asc"): Trendline => {
    const days = Math.max(1, Math.round((Date.parse(`${b.date}T12:00:00Z`) - Date.parse(`${a.date}T12:00:00Z`)) / 86400000));
    const slopePerDay = Math.round(((b.price - a.price) / days) * 10000) / 10000;
    const p1: [string, number] = [a.date, r2(a.price)];
    const p2: [string, number] = [b.date, r2(b.price)];
    // Broken classification: a descending line is broken once a daily
    // close above it occurs after its second anchor; an ascending line
    // is broken once a daily close below it occurs after its second
    // anchor. Uses the same daily bars and the same line evaluation
    // (p1 + slope × calendar days) the chart's endpoints and labels
    // use; the chart renders the line as straight segments through
    // its two anchor points (see the client TrendlinesLayer note).
    let broken = false;
    let breakDate: string | null = null;
    for (const bar of bars) {
      if (bar.date <= p2[0] || bar.close == null) continue;
      const d = Math.round((Date.parse(`${bar.date}T12:00:00Z`) - Date.parse(`${p1[0]}T12:00:00Z`)) / 86400000);
      const lineVal = p1[1] + slopePerDay * d;
      if (kind === "desc" && bar.close > lineVal) {
        broken = true;
        breakDate = bar.date;
        break;
      }
      if (kind === "asc" && bar.close < lineVal) {
        broken = true;
        breakDate = bar.date;
        break;
      }
    }
    return {
      p1,
      p2,
      slopePerDay,
      valueAsof: r2(b.price),
      asof: b.date,
      broken,
      breakDate,
    };
  };
  const mh = major(highs);
  const ml = major(lows);
  const descending = mh.length >= 2 && mh[mh.length - 1]!.price < mh[mh.length - 2]!.price ? mkLine(mh[mh.length - 2]!, mh[mh.length - 1]!, "desc") : null;
  const ascending = ml.length >= 2 && ml[ml.length - 1]!.price > ml[ml.length - 2]!.price ? mkLine(ml[ml.length - 2]!, ml[ml.length - 1]!, "asc") : null;

  return {
    asOf: bars[bars.length - 1]!.date,
    lastClose: r2(last),
    atr14: r2(atrVal),
    supportZone,
    resistanceZone,
    insideZone,
    trendlines: { descending, ascending },
  };
}

// ---------------------------------------------------------------------------
// Actions
// ---------------------------------------------------------------------------
const detailBarSchema = z.object({
  date: z.string(),
  open: z.number().nullable(),
  high: z.number().nullable(),
  low: z.number().nullable(),
  close: z.number().nullable(),
  volume: z.number().nullable(),
  ema9: z.number().nullable(),
  ema21: z.number().nullable(),
  ema50: z.number().nullable(),
  // Weekly bars only: the 200-period EMA of the weekly closes (Ani
  // watches the weekly 200 on her own charting platform — for IREN it
  // sits ~$23.50, matching an EMA200, not an SMA200). Null on daily /
  // monthly bars, and null on every weekly bar when the ticker has
  // fewer than 200 weekly bars of history — no partial line is ever
  // served. Chart-line only: never surfaced as a text value anywhere.
  ema200: z.number().nullable(),
});

const zoneBandSchema = z.object({ lo: z.number(), hi: z.number(), touches: z.number(), lastTouch: z.string() });
const trendlineSchema = z.object({
  p1: z.tuple([z.string(), z.number()]),
  p2: z.tuple([z.string(), z.number()]),
  slopePerDay: z.number(),
  valueAsof: z.number(),
  asof: z.string(),
  broken: z.boolean(),
  breakDate: z.string().nullable(),
});
// The chart's zones + trendlines payload (2026-12-06 chart rebuild).
// Zones are read VERBATIM from the live system's zones_trendlines.json
// (see parseZonesFile / buildZonesTrendlinesPayload): the file's daily
// zones are built from FULL history and its weekly/monthly zones from
// those timeframes' own bars, so the drawn ranges and touch counts are
// the system's own — the dashboard's ~260 stored bars could never
// reproduce them. The payload carries the file's full zone lists per
// timeframe (nearest first); the client draws only the nearest two
// supports + two resistances around the close, per the rebuilt nightly
// chart standard. A ticker the file does not carry falls back to the
// locally computed nearest zones (source "computed") so it still
// charts — and the payload says so, so the fallback is never mistaken
// for the file's zones.
const zoneSetSchema = z.object({
  supportZones: z.array(zoneBandSchema),
  resistanceZones: z.array(zoneBandSchema),
  insideZone: zoneBandSchema.extend({ kind: z.enum(["support", "resistance", "inside"]) }).nullable(),
});
const zonesTrendlinesSchema = z.object({
  asOf: z.string(),
  lastClose: z.number(),
  atr14: z.number(),
  // Ani's recorded sell targets for this name, read verbatim from the
  // zones file's per-ticker `targets` list (2026-12-06: the file now
  // carries the field for every ticker — IREN [21.0], empty elsewhere).
  // Recorded by Ani only — never derived from market data; the
  // computed fallback always carries an empty list.
  targets: z.array(z.number()),
  source: z.enum(["file", "computed"]),
  fileGeneratedAt: z.string().nullable(),
  supportZones: z.array(zoneBandSchema),
  resistanceZones: z.array(zoneBandSchema),
  insideZone: zoneBandSchema.extend({ kind: z.enum(["support", "resistance", "inside"]) }).nullable(),
  weeklyZones: zoneSetSchema.nullable(),
  monthlyZones: zoneSetSchema.nullable(),
  // The file's weekly-trend read (direction / weekly 21 EMA / 4-week
  // slope) — Ani's entry discipline checks the weekly trend, so the
  // weekly view states it at a glance. Null for computed fallbacks.
  weeklyTrend: z.object({ direction: z.string(), ema21: z.number().nullable(), slope4wPct: z.number().nullable() }).nullable(),
  trendlines: z.object({ descending: trendlineSchema.nullable(), ascending: trendlineSchema.nullable() }),
});
type ZonesTrendlinesPayload = z.infer<typeof zonesTrendlinesSchema>;

// zones_trendlines.json, parsed tolerantly (the file is regenerated by
// the zones build job; a malformed entry degrades to "not carried"
// rather than breaking the chart).
const zonesFileBandSchema = z.object({
  lo: z.number(),
  hi: z.number(),
  touches: z.number(),
  last_touch: z.string().optional(),
});
const zonesFileTrendlineSchema = z
  .object({
    p1: z.tuple([z.string(), z.number()]),
    p2: z.tuple([z.string(), z.number()]),
    slope_per_day: z.number(),
    value_asof: z.number(),
    asof: z.string(),
    status: z.string().optional(),
    break_date: z.string().nullable().optional(),
  })
  .nullable();
const zonesFileTfSchema = z.object({
  support: z.array(zonesFileBandSchema).default([]),
  resistance: z.array(zonesFileBandSchema).default([]),
  inside: z.array(zonesFileBandSchema).default([]),
});
const zonesFileEntrySchema = z.object({
  as_of: z.string(),
  targets: z.array(z.number()).default([]),
  last_close: z.number(),
  atr14: z.number().optional(),
  support_zones: z.array(zonesFileBandSchema).default([]),
  resistance_zones: z.array(zonesFileBandSchema).default([]),
  inside_zone: z.array(zonesFileBandSchema).default([]),
  zones_weekly: zonesFileTfSchema.optional(),
  zones_monthly: zonesFileTfSchema.optional(),
  trendlines: z.object({ descending: zonesFileTrendlineSchema.optional(), ascending: zonesFileTrendlineSchema.optional() }).optional(),
  weekly: z
    .object({ direction: z.string(), weekly_ema21: z.number().nullable().optional(), slope_4w_pct: z.number().nullable().optional() })
    .optional(),
});
const zonesFileSchema = z.object({
  generated_at: z.string().optional(),
  tickers: z.record(z.string(), zonesFileEntrySchema),
});
type ZonesFileEntry = z.infer<typeof zonesFileEntrySchema>;

function parseZonesFile(content: string): { generatedAt: string | null; tickers: Map<string, ZonesFileEntry> } | null {
  try {
    const raw = zonesFileSchema.parse(JSON.parse(content));
    const tickers = new Map<string, ZonesFileEntry>();
    for (const [t, e] of Object.entries(raw.tickers)) tickers.set(t.toUpperCase(), e);
    return { generatedAt: raw.generated_at ?? null, tickers };
  } catch {
    return null;
  }
}

function fileBand(b: z.infer<typeof zonesFileBandSchema>): z.infer<typeof zoneBandSchema> {
  return { lo: b.lo, hi: b.hi, touches: b.touches, lastTouch: b.last_touch ?? "" };
}
function fileZoneSet(
  support: z.infer<typeof zonesFileBandSchema>[],
  resistance: z.infer<typeof zonesFileBandSchema>[],
  inside: z.infer<typeof zonesFileBandSchema>[],
): z.infer<typeof zoneSetSchema> {
  const firstInside = inside[0];
  return {
    supportZones: support.map(fileBand),
    resistanceZones: resistance.map(fileBand),
    insideZone: firstInside ? { ...fileBand(firstInside), kind: "inside" as const } : null,
  };
}
function fileTrendline(tl: z.infer<typeof zonesFileTrendlineSchema>): z.infer<typeof trendlineSchema> | null {
  if (!tl) return null;
  return {
    p1: tl.p1,
    p2: tl.p2,
    slopePerDay: tl.slope_per_day,
    valueAsof: tl.value_asof,
    asof: tl.asof,
    broken: tl.status === "broken",
    breakDate: tl.break_date ?? null,
  };
}

// The zones payload for one ticker's chart: the file's entry verbatim
// when the file carries the name (ranges, touch counts, per-timeframe
// zones, trendline status, weekly trend — nothing recomputed), else
// the locally computed nearest zones adapted to the same shape
// (weekly/monthly views reuse the daily set, as they did before).
function buildZonesTrendlinesPayload(
  ticker: string,
  points: Bar[],
  zonesFile: { generatedAt: string | null; tickers: Map<string, ZonesFileEntry> } | null,
): ZonesTrendlinesPayload | null {
  const entry = zonesFile?.tickers.get(ticker);
  if (entry) {
    const daily = fileZoneSet(entry.support_zones, entry.resistance_zones, entry.inside_zone);
    // The selection pivot / distance close: the chart bars' own last
    // COMPLETED bar close when that bar is at least as current as
    // the file. The file is generated minutes after the bell and its
    // last_close can carry a pre-final print (verified 2026-12-06:
    // ANET file 195.79 vs the official Dec 4 close 196.05; ORCL
    // 97.43 vs 97.52) — the zones themselves are unaffected, but
    // which zones are "nearest above/below" and every stated
    // distance must run off the true close, like every other
    // decision on the board. The bar must be a COMPLETED session
    // bar (lastCompletedDailyBar): during the regular session the
    // stored series' last bar is today's in-progress bar whose
    // "close" is the live price, and pivoting on it made the
    // decision strip read an intraday print as a confirmed close
    // (the 2026-12-08 false TRIM — see lastCompletedDailyBar).
    const completedBar = lastCompletedDailyBar(points, new Date());
    const barClose = completedBar && completedBar.date >= entry.as_of ? completedBar.close : null;
    return {
      asOf: entry.as_of,
      lastClose: barClose ?? entry.last_close,
      atr14: entry.atr14 ?? 0,
      targets: entry.targets,
      source: "file",
      fileGeneratedAt: zonesFile?.generatedAt ?? null,
      supportZones: daily.supportZones,
      resistanceZones: daily.resistanceZones,
      insideZone: daily.insideZone,
      weeklyZones: entry.zones_weekly ? fileZoneSet(entry.zones_weekly.support, entry.zones_weekly.resistance, entry.zones_weekly.inside) : null,
      monthlyZones: entry.zones_monthly ? fileZoneSet(entry.zones_monthly.support, entry.zones_monthly.resistance, entry.zones_monthly.inside) : null,
      weeklyTrend: entry.weekly
        ? { direction: entry.weekly.direction, ema21: entry.weekly.weekly_ema21 ?? null, slope4wPct: entry.weekly.slope_4w_pct ?? null }
        : null,
      trendlines: {
        descending: fileTrendline(entry.trendlines?.descending ?? null),
        ascending: fileTrendline(entry.trendlines?.ascending ?? null),
      },
    };
  }
  const computed = computeZonesTrendlines(points);
  if (!computed) return null;
  const daily: z.infer<typeof zoneSetSchema> = {
    supportZones: computed.supportZone ? [computed.supportZone] : [],
    resistanceZones: computed.resistanceZone ? [computed.resistanceZone] : [],
    insideZone: computed.insideZone,
  };
  return {
    asOf: computed.asOf,
    lastClose: computed.lastClose,
    atr14: computed.atr14,
    targets: [],
    source: "computed",
    fileGeneratedAt: null,
    supportZones: daily.supportZones,
    resistanceZones: daily.resistanceZones,
    insideZone: daily.insideZone,
    weeklyZones: daily,
    monthlyZones: daily,
    weeklyTrend: null,
    trendlines: computed.trendlines,
  };
}

// ---------------------------------------------------------------------------
// Live decision strip (Ani, 2026-12-06: "ensure the dashboard works
// like live decisions can be made on it"). For every HELD name (the
// ticker keys of hidden_files/current-holdings.json — the positions
// file of record), the detail payload carries a decision layer
// computed on EVERY serve from the SAME live price the chart's live
// line shows — the live regular price in the regular session, the
// extended session's trade (pre-market / after-hours / overnight)
// while one is live, the last regular close otherwise — and the
// name's zones + ATR14 read fresh from zones_trendlines.json (the
// payload above; a name the file does not carry gets NO strip —
// the layer is never computed from fallback zones).
//
// The rules are files/trim_context.py's, exactly (the ATR context
// gate Ani directed 2026-12-06):
//   * operative levels: the nearest support zone below the price
//     (the zone the price sits inside counts — tested-not-broken)
//     and the nearest strength (resistance) zone above;
//   * distance to that support in $ / % / ATR units (ATR14);
//   * level quality from touch counts: 1 = fragile, 2 = developing,
//     3+ = established;
//   * classification: WAIT (inside a zone = tested-not-broken, or
//     within PROXIMITY_ATR of an unbroken support, or simply no
//     sanctioned execution in play), TRIM_INTO_STRENGTH (the price
//     has actually ENTERED the overhead strength zone — inside it
//     or beyond it; proximity alone NEVER fires it, not even
//     within PROXIMITY_ATR of its near edge, and a falling price
//     below the zone is no strength — Ani's decision-label
//     discipline, 2026-12-08, which deliberately overrides
//     trim_context.py's resistance-proximity branch for every
//     displayed label; where the strength zone and the support
//     proximity band overlap, the support gate wins unless the
//     price has actually reached the strength zone — see the
//     precedence note in buildDecisionStrip),
//     TRIM_ON_CONFIRMED_CLOSE (the last regular-session
//     CLOSE below the operative support zone — computed ONLY from
//     that close, never from the live price: an intraday or
//     extended-hours print below the zone classifies WAIT with
//     the support state "below", because closes decide);
//   * the ATR-scaled 1-day expected range around the live price.
// The strip is recomputed per serve and the detail query is
// invalidated by the same 90-second refreshPrices poll that moves
// the chart's live line, so chip and distances move with the price;
// the payload carries the price's own session + timestamp so a
// stale price is always labelled, never passed off as live.
// ---------------------------------------------------------------------------

// Ani's proximity rule (trim_context.py PROXIMITY_ATR): price within
// this many ATRs above an unbroken support = selling into support.
const DECISION_PROXIMITY_ATR = 0.5;

type DecisionZone = { lo: number; hi: number; touches: number };
function decisionQuality(touches: number): "fragile" | "developing" | "established" {
  // trim_context.quality_label: <=1 fragile, <3 developing, else established.
  return touches <= 1 ? "fragile" : touches < 3 ? "developing" : "established";
}

const decisionStripSchema = z.object({
  classification: z.enum(["WAIT", "TRIM_INTO_STRENGTH", "TRIM_ON_CONFIRMED_CLOSE"]),
  // The price every number below was computed from, with the session
  // it belongs to and that print's own time (null in the regular
  // session, where the board's Live stamp carries the poll time, and
  // for the Close fallback, where the zones as-of date names the
  // close). "Close" = no live session print: the last regular close.
  price: z.number(),
  priceSession: z.enum(["Live", "Pre-market", "After-hours", "Overnight", "Close"]),
  priceAt: z.string().nullable(),
  atr14: z.number(),
  // Operative support relative to the live price: the zone the price
  // sits inside ("inside"), the nearest zone below it ("above"), or —
  // price under every support zone — the nearest zone overhead
  // ("below": the price is below the zone). Distance is to the
  // zone's near edge, and 0 when inside (trim_context semantics).
  support: z
    .object({
      lo: z.number(),
      hi: z.number(),
      touches: z.number(),
      quality: z.enum(["fragile", "developing", "established"]),
      state: z.enum(["inside", "above", "below"]),
    })
    .nullable(),
  distUsd: z.number().nullable(),
  distPct: z.number().nullable(),
  distAtr: z.number().nullable(),
  // Nearest strength (resistance) zone: "below" = overhead, not yet
  // reached; "inside" / "above" = at or beyond it.
  strength: z
    .object({
      lo: z.number(),
      hi: z.number(),
      touches: z.number(),
      quality: z.enum(["fragile", "developing", "established"]),
      state: z.enum(["inside", "above", "below"]),
    })
    .nullable(),
  // ATR-scaled 1-day expected range around the live price.
  rangeLow: z.number(),
  rangeHigh: z.number(),
  // Set only when the classification is TRIM_ON_CONFIRMED_CLOSE: the
  // regular close that broke the zone and the zone it closed below.
  brokenClose: z.object({ close: z.number(), lo: z.number(), hi: z.number() }).nullable(),
  // The risk-transfer mechanism's armed step for this name (Ani,
  // 2026-12-06): read verbatim from risk-transfer-state.json on the
  // same per-serve path as the holdings/zones reads — never computed
  // here. dest is the destination ticker, or "CASH" for a
  // trim_to_cash step; pct is step_pct as a whole percent. Null when
  // no transfer entry names this ticker (the normal state), when the
  // state file is missing/unreadable, and on the detail view's strip
  // (the suffix is a board-chip surface only).
  transfer: z.object({ dest: z.string(), pct: z.number() }).nullable(),
});
type DecisionStrip = z.infer<typeof decisionStripSchema>;

// The held set: the ticker keys of current-holdings.json, parsed
// tolerantly — a malformed file yields an empty set (no strips),
// never a guessed position.
function parseHeldTickers(content: string): Set<string> {
  try {
    const raw = JSON.parse(content) as { tickers?: Record<string, unknown> };
    const out = new Set<string>();
    for (const k of Object.keys(raw.tickers ?? {})) out.add(k.toUpperCase());
    return out;
  } catch {
    return new Set<string>();
  }
}

function buildDecisionStrip(zt: ZonesTrendlinesPayload | null, snap: Snapshot): DecisionStrip | null {
  if (!zt || zt.source !== "file" || !(zt.atr14 > 0)) return null;
  const atr = zt.atr14;
  // The live price — resolved exactly as the chart's live line
  // resolves it (DetailView / ExtLine): regular session → the live
  // regular price; an extended session → its stored trade, only
  // when the stored session IS the live one; otherwise the last
  // regular close, labelled "Close".
  const session = extSessionOf(new Date());
  let price: number | null = null;
  let priceSession: DecisionStrip["priceSession"] = "Close";
  let priceAt: string | null = null;
  if (session === "regular") {
    price = snap.price;
    priceSession = "Live";
  } else if (session === "pre" || session === "post" || session === "overnight") {
    const label = session === "pre" ? "Pre-market" : session === "post" ? "After-hours" : "Overnight";
    if (snap.extPrice != null && snap.extSession === label) {
      price = snap.extPrice;
      priceSession = label;
      priceAt = snap.extAsOf;
    } else {
      price = snap.price;
    }
  } else {
    price = snap.price;
  }
  if (price == null || !(price > 0)) return null;
  const p = price;
  const r2 = (n: number) => Math.round(n * 100) / 100;

  // Support-side zones: the file's support list plus the zone the
  // file's close sits inside (trim_context treats inside_zone as
  // support-side context — while price holds in/above it, it is the
  // operative support). Resistance-side: the resistance list.
  const supZones: DecisionZone[] = [
    ...zt.supportZones.map((z) => ({ lo: z.lo, hi: z.hi, touches: z.touches })),
    ...(zt.insideZone ? [{ lo: zt.insideZone.lo, hi: zt.insideZone.hi, touches: zt.insideZone.touches }] : []),
  ];
  const resZones: DecisionZone[] = zt.resistanceZones.map((z) => ({ lo: z.lo, hi: z.hi, touches: z.touches }));
  const inZone = (z: DecisionZone) => p >= z.lo && p <= z.hi;

  const supInside = supZones.find(inZone) ?? null;
  const supBelow = supZones.filter((z) => z.hi < p).sort((a, b) => b.hi - a.hi)[0] ?? null;
  const supAbove = supZones.filter((z) => z.lo > p).sort((a, b) => a.lo - b.lo)[0] ?? null;
  const supportZone = supInside ?? supBelow ?? supAbove;
  const supportState: "inside" | "above" | "below" | null = !supportZone
    ? null
    : supInside
      ? "inside"
      : supBelow
        ? "above"
        : "below";
  // Distance to the support's near edge (trim_context: above a zone
  // the near edge is its high edge and the distance is price − hi;
  // below it, lo − price; INSIDE the zone the distance is 0 — the
  // price is at the level, tested-not-broken).
  let distUsd: number | null = null;
  if (supportZone && supportState) {
    distUsd = supportState === "inside" ? 0 : supportState === "above" ? p - supportZone.hi : supportZone.lo - p;
  }

  const resInside = resZones.find(inZone) ?? null;
  const resAbove = resZones.filter((z) => z.lo > p).sort((a, b) => a.lo - b.lo)[0] ?? null;
  const resBelow = resZones.filter((z) => z.hi < p).sort((a, b) => b.hi - a.hi)[0] ?? null;
  const strengthZone = resInside ?? resAbove ?? resBelow;
  const strengthState: "inside" | "above" | "below" | null = !strengthZone
    ? null
    : resInside
      ? "inside"
      : resAbove
        ? "below"
        : "above";

  // TRIM_ON_CONFIRMED_CLOSE — off the last regular CLOSE only
  // (zt.lastClose, the zones payload's verified close — a completed
  // session's close by construction, never an in-progress bar: see
  // buildZonesTrendlinesPayload / lastCompletedDailyBar): the close
  // below the nearest support-side zone overhead of it. The live
  // price plays no part in this branch — closes decide.
  const close = zt.lastClose;
  const brokenZone = supZones.filter((z) => z.lo > close).sort((a, b) => a.lo - b.lo)[0] ?? null;
  const brokenClose = brokenZone ? { close, lo: brokenZone.lo, hi: brokenZone.hi } : null;

  // Classification precedence. trim_context judges ONE level per
  // call; the strip judges both operative levels at once, so when
  // the two proximity bands overlap the SUPPORT gate wins — that is
  // the gate's whole purpose (no trim language within 0.5 ATR above
  // an unbroken support), and it is what reproduces the verified
  // cases: IREN at $14.48 sits 0.45 ATR above the $13.56 support
  // AND 0.23 ATR below the $14.95–16.09 strength zone, and the
  // verified read is WAIT (selling into support), not a strength
  // trim. A price that has actually REACHED the strength zone
  // (inside / beyond it) is a different state — the sanctioned
  // execution — and outranks the proximity gate.
  let classification: DecisionStrip["classification"];
  if (brokenClose) {
    classification = "TRIM_ON_CONFIRMED_CLOSE";
  } else if (strengthZone && (strengthState === "inside" || strengthState === "above")) {
    classification = "TRIM_INTO_STRENGTH";
  } else {
    // Everything else is WAIT: inside a support zone
    // (tested-not-broken); within the proximity band above an
    // unbroken support (the ATR gate — selling there is selling
    // into support); below a support on a live print the close has
    // not confirmed; or merely NEAR the strength zone without
    // entering it — proximity to strength is a watch, never an
    // entry, even within PROXIMITY_ATR of its near edge (Ani's
    // decision-label discipline, 2026-12-08: the pre-fix strip
    // printed TRIM_INTO_STRENGTH off that band, e.g. SNDK falling
    // ~0.4 ATR under its strength zone on 2026-12-08).
    classification = "WAIT";
  }

  const pub = (z: DecisionZone, state: "inside" | "above" | "below") => ({
    lo: z.lo,
    hi: z.hi,
    touches: z.touches,
    quality: decisionQuality(z.touches),
    state,
  });
  return {
    classification,
    price: p,
    priceSession,
    priceAt,
    atr14: atr,
    support: supportZone && supportState ? pub(supportZone, supportState) : null,
    distUsd: distUsd != null ? r2(distUsd) : null,
    distPct: distUsd != null ? r2((distUsd / p) * 100) : null,
    distAtr: distUsd != null ? r2(distUsd / atr) : null,
    strength: strengthZone && strengthState ? pub(strengthZone, strengthState) : null,
    rangeLow: r2(p - atr),
    rangeHigh: r2(p + atr),
    brokenClose: classification === "TRIM_ON_CONFIRMED_CLOSE" ? brokenClose : null,
    // Attached by getDashboard from the risk-transfer state file;
    // the strip computation itself never knows about transfers.
    transfer: null,
  };
}

// Parse risk-transfer-state.json into per-source armed steps, keyed
// by the SOURCE ticker (uppercased). Tolerant by design: a malformed
// doc, a missing transfers array, or an entry without a usable
// source / step_pct / action simply contributes nothing — the chip
// then renders exactly as it did before the mechanism existed.
// "transfer" needs a non-empty destination ticker; "trim_to_cash"
// (destination null) reads as CASH. pct is step_pct rounded to the
// nearest whole percent (a halved 7.5% step reads 8%).
function parseRiskTransfers(content: string): Map<string, { dest: string; pct: number }> {
  const out = new Map<string, { dest: string; pct: number }>();
  let doc: unknown;
  try {
    doc = JSON.parse(content);
  } catch {
    return out;
  }
  if (!doc || typeof doc !== "object") return out;
  const transfers = (doc as Record<string, unknown>).transfers;
  if (!Array.isArray(transfers)) return out;
  for (const raw of transfers) {
    if (!raw || typeof raw !== "object") continue;
    const e = raw as Record<string, unknown>;
    const source = typeof e.source === "string" ? e.source.trim().toUpperCase() : "";
    const stepPct = typeof e.step_pct === "number" && Number.isFinite(e.step_pct) ? e.step_pct : null;
    if (!source || stepPct == null) continue;
    const pct = Math.round(stepPct * 100);
    if (e.action === "transfer") {
      const dest = typeof e.destination === "string" ? e.destination.trim().toUpperCase() : "";
      if (!dest) continue;
      out.set(source, { dest, pct });
    } else if (e.action === "trim_to_cash") {
      out.set(source, { dest: "CASH", pct });
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Rotation donut (Ani, 2026-12-06: "make the rotation like a pie chart
// or some sort of easy visual on the main screen") — where Ani's equity
// actually sits right now, one segment per held SHARES position, sized
// by share of total held equity. ACCOUNT SCOPE (Ani, 2026-12-07:
// "just consider the individual account for the chart. Because there
// are no leveraged products in it"): the donut counts ONLY the
// Individual account — share counts are the per-account Individual
// splits from current-holdings.json's `position_details[].accounts`
// (IREN 8,405 of 8,514; the 109 HSA shares are out), so IRE — held
// only in the Roth / Rollover accounts — is excluded outright rather
// than folded, and the total is Individual-account equity only. The
// 2026-12-06 IRE fold in buildRotation remains only as the guard for
// an entry with no `accounts` split. Sources, all read fresh on the
// same per-serve path as the decision chips: share counts from
// current-holdings.json's structured `position_details` (the holdings
// file of record — kind "shares" only; short puts and "none" entries
// are not equity segments), prices from the board's own snapshots
// resolved exactly as the decision strip resolves them (the live
// session's price while a session is live, the regular close
// otherwise) with the zones file's verified last_close as the
// fallback for held names the board carries no snapshot for —
// never the overnight writer file, whose IRE entry merely
// repeats IREN's price. Cash is a segment only when the holdings file
// carries a structured cash figure (a top-level cash / cash_usd
// number or a position_details entry of kind "cash"); the file
// carries none today, so no cash segment renders — cash is never
// parsed out of the free-text position notes. NEVER SHOWN (Ani,
// restated 2026-12-07): AVAV and any position of one share or fewer
// are excluded outright — never a segment, never folded into
// "Other", never in the total, and skipped before pricing so they
// can never hide the donut. Remaining micro positions (under
// $1,000 — Ani's own small-position line) fold into one "Other"
// slice. If ANY in-scope shares position has no usable price
// the whole payload is null: the visual hides rather than show wrong
// weights. The flow overlay is the risk-transfer state file verbatim
// (brake + armed transfers); the basket label is the #72 track's own
// stance (strategyTrack), falling back to the state file's regime
// block — never invented.
// ---------------------------------------------------------------------------
const rotationSegmentSchema = z.object({
  // Ticker, or "CASH" / "OTHER" for the folded slices.
  ticker: z.string(),
  value: z.number(),
  // Share of total held equity, percent (0–100, 2dp).
  pct: z.number(),
});
const rotationSchema = z.object({
  // The chart's account scope (Ani, 2026-12-07): the Individual
  // account only — it holds no leveraged products, so the leveraged
  // IRE (Roth / Rollover only) never enters the chart at all, and
  // IREN counts at its Individual shares (8,405 of 8,514; 109 sit in
  // the HSA). Segments and total are Individual-account equity only.
  scope: z.literal("individual"),
  segments: z.array(rotationSegmentSchema),
  total: z.number(),
  brakeOn: z.boolean(),
  transfers: z.array(z.object({ source: z.string(), dest: z.string(), pct: z.number() })),
  // The #72 rotation's active basket, e.g. "QQQ (risk-off)"; null
  // when neither the track nor the state file names one.
  basketLabel: z.string().nullable(),
  // The risk-transfer state file's own as-of date (YYYY-MM-DD).
  asOf: z.string().nullable(),
});
type Rotation = z.infer<typeof rotationSchema>;

// ---------------------------------------------------------------------------
// Status pill (Ani, 2026-12-06: "will you be having a status indicator
// that matches the alerts?") — ONE state at the very top of the main
// board, composed from the SAME state files the alert system itself
// runs on, never from a separate computation, so the board can never
// disagree with an alert Ani received:
//   1. armed transfer — risk-transfer-state.json's transfers list
//      (the file the arm alerts read): "→ ORCL 15%".
//   2. VWAP extension fired — the iren-vwap-fade-alerts hook's own
//      state file, which records the ET times it actually sent an
//      extension alert; shown only when its date IS today's ET session
//      ("VWAP ext · fired 10:31"). An unreadable state file removes
//      this state silently — no VWAP is ever computed here.
//   3. brake on — the same state file's brake flag: "Brake on".
//   4. otherwise the calm default: "Wait".
// Staleness: a risk-transfer state whose as_of is before today's ET
// date is not the live state — the pill carries stale=true with the
// as_of date and renders muted + dated, never as live. The one
// exception is the brake leg when a newer completed close makes it
// decisive — see buildStatusPill's brake-override note.
// ---------------------------------------------------------------------------
const statusPillSchema = z.object({
  kind: z.enum(["transfer", "vwap", "brake", "wait"]),
  // The pill's whole text (≤4 words plus the essential number).
  label: z.string(),
  stale: z.boolean(),
  // The risk-transfer state file's as_of (YYYY-MM-DD) when the shown
  // state derives from it; the client renders it next to a stale pill.
  asOf: z.string().nullable(),
});
type StatusPill = z.infer<typeof statusPillSchema>;

// The VWAP hook state file: { "date": "YYYY-MM-DD", "sent": ["HH:MM"] }
// — the fire times the hook recorded for that session. Tolerant of the
// older { "fired": ... } shape (a map of fire records or a list); any
// entry that is not an "HH:MM" string is ignored. Returns null when
// the content is not a parseable state doc at all.
function parseVwapHookState(content: string): { date: string; fireTimes: string[] } | null {
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return null;
    const date = typeof raw.date === "string" ? raw.date : null;
    if (!date) return null;
    const isTime = (v: unknown): v is string => typeof v === "string" && /^\d{1,2}:\d{2}$/.test(v);
    const times: string[] = [];
    const collect = (v: unknown) => {
      if (Array.isArray(v)) {
        for (const item of v) {
          if (isTime(item)) times.push(item);
          else if (item && typeof item === "object") {
            const e = item as Record<string, unknown>;
            if (isTime(e.fire_time_et)) times.push(e.fire_time_et);
            else if (isTime(e.time)) times.push(e.time);
          }
        }
      } else if (v && typeof v === "object") {
        for (const item of Object.values(v as Record<string, unknown>)) collect(item);
      }
    };
    collect(raw.sent);
    if (times.length === 0) collect(raw.fired);
    times.sort();
    return { date, fireTimes: times };
  } catch {
    return null;
  }
}

// Compose the one pill state from the alert system's own state docs.
// Priority: armed transfer > VWAP extension fired today > brake on >
// wait. The risk-transfer doc's staleness (as_of before today ET)
// marks transfer / brake / wait states derived from it.
//
// One narrow exception, the brake leg (2026-12-08 audit fix): the
// mechanism evaluates the brake off COMPLETED closes and writes its
// state in the evening run, so after a newer close exists the file
// lags the very inputs it records in its own detail block
// (qqq_close vs its 200-day). When the doc is older than the newest
// completed session, no transfer is armed in it, and that session's
// verified QQQ close (zones_trendlines.json's last_close — the
// file's own completed close) sits below QQQ's 200-day, the brake is
// ON at that close by the mechanism's own rule (QQQ below its
// 200-day OR VIX ≥ 30 — the QQQ leg alone decides it, whatever VIX
// did), and the pill serves "Brake on" as of that session instead of
// parading the older file date. The override can only ever turn the
// brake ON: with the QQQ leg not decisive, VIX decides and this
// dashboard has no VIX close to judge from, so the dated file state
// stands. Transfers are never overridden — arming is the mechanism's
// own state, not a function of one close.
function buildStatusPill(
  riskDoc: RiskTransferDoc | null,
  vwap: { date: string; fireTimes: string[] } | null,
  brakeOverride: { asOf: string } | null = null,
): StatusPill {
  const today = todayET();
  const stale = riskDoc != null && (riskDoc.asOf == null || riskDoc.asOf < today);
  const first = riskDoc?.transfers[0] ?? null;
  if (riskDoc && first) {
    return { kind: "transfer", label: `→ ${first.dest} ${first.pct}%`, stale, asOf: riskDoc.asOf };
  }
  if (vwap && vwap.date === today && vwap.fireTimes.length > 0) {
    return { kind: "vwap", label: `VWAP ext · fired ${vwap.fireTimes[0]}`, stale: false, asOf: null };
  }
  if (brakeOverride) {
    return { kind: "brake", label: "Brake on", stale: false, asOf: brakeOverride.asOf };
  }
  if (riskDoc?.brakeOn) {
    return { kind: "brake", label: "Brake on", stale, asOf: riskDoc.asOf };
  }
  return { kind: "wait", label: "Wait", stale, asOf: riskDoc?.asOf ?? null };
}

// ---------------------------------------------------------------------------
// Action queue (Ani, 2026-12-06: the "Now" panel becomes an action
// queue that renders ONLY when something is actionable — its absence
// is the signal). Rows come exclusively from live action states the
// board already reads on this same per-serve path — no new
// computations, no invented states:
//   1. confirmed-close trim — a held name whose decision strip (the
//      strip computed above, verbatim) classifies
//      TRIM_ON_CONFIRMED_CLOSE: "TRIM <T> 15%".
//   2. armed transfer — risk-transfer-state.json's transfers list:
//      "TRIM <SRC> → <DEST> <pct>%" ("→ CASH" for a trim-to-cash arm).
//      A name with an armed transfer shows ONLY this row, never a
//      duplicate strip-trim row for the same name.
//   3. strength trim — a held name whose strip classifies
//      TRIM_INTO_STRENGTH: "TRIM <T> 15%" (the standing 15% step).
//   4. destination at support — the risk-transfer-destination-alerts
//      hook's own state records fired=true for the CURRENT arming
//      (key "<SRC>|<DEST>|<state as_of>"): "ENTER <DEST> · at
//      support". An unreadable hook state removes this row type
//      silently.
//   5. VWAP extension — the iren-vwap-fade-alerts hook fired today
//      (the same state the status pill reads): "TAKE PROFIT IREN ·
//      VWAP ext", only on the session day it fired.
//   6. earnings eve — a held, non-excluded name whose COMPANY-
//      VERIFIED earnings date (earnings_verified.json — the only
//      dates the earnings-eve checker may use) is the next trading
//      day: "DECIDE <T> · earnings <weekday>". Exclusions are the
//      checker's own (files/earnings_eve_check.py): kind "none"
//      holdings, share positions worth under $1,000 at the zones
//      file's last close, and sold puts expiring more than 12 months
//      out never queue.
// Priority: confirmed-close trim > armed transfer > strength trim >
// destination at support > VWAP extension > earnings eve. Capped at
// 5 rows. Any source file missing/unreadable removes only its row
// type — the queue is simply shorter, or empty (and then the client
// renders no "Now" section at all).
// ---------------------------------------------------------------------------
const actionQueueRowSchema = z.object({
  kind: z.enum(["confirmed_trim", "transfer", "strength_trim", "destination", "vwap", "earnings"]),
  // The verb chip text ("TRIM", "TAKE PROFIT", "ENTER", "DECIDE").
  verb: z.string(),
  ticker: z.string(),
  // The one essential number/label after the ticker ("→ ORCL 15%",
  // "15%", "· VWAP ext", "· at support", "· earnings Mon").
  detail: z.string(),
});
type ActionQueueRow = z.infer<typeof actionQueueRowSchema>;

// The standing trim step (Ani, 2026-11-10: TRIM 15% at a confirmed
// decision point) — the pct a strip-classified trim row carries when
// no armed transfer names its own step for the name.
const TRIM_STEP_PCT = 15;

// Next trading day (Mon–Fri) after dateStr (YYYY-MM-DD). The
// earnings-eve checker's holiday table lives in market-calendar.sh,
// which the server cannot run; weekday stepping is the checker's
// own first gate and a holiday falling on the candidate day only
// ever delays a print's eve, never invents one.
function nextTradingDayStr(dateStr: string): string {
  let cur = shiftDateStr(dateStr, 1);
  for (let i = 0; i < 7; i++) {
    const dow = new Date(`${cur}T12:00:00Z`).getUTCDay();
    if (dow !== 0 && dow !== 6) return cur;
    cur = shiftDateStr(cur, 1);
  }
  return cur;
}

// dateStr + N calendar months, day clamped to the target month's
// length (the earnings-eve checker's add_months, for its 12-month
// long-put exclusion horizon).
function addMonthsStr(dateStr: string, months: number): string {
  const [y = 1970, m = 1, d = 1] = dateStr.split("-").map(Number);
  const total = y * 12 + (m - 1) + months;
  const ny = Math.floor(total / 12);
  const nm = (total % 12) + 1;
  const lastDay = new Date(Date.UTC(ny, nm, 0)).getUTCDate();
  const nd = Math.min(d, lastDay);
  return `${ny}-${String(nm).padStart(2, "0")}-${String(nd).padStart(2, "0")}`;
}

function weekdayShort(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  return weekdays[d.getUTCDay()] ?? "";
}

// Structured position details from current-holdings.json, for the
// earnings-eve exclusions: per-ticker kind plus the fields the
// checker gates on (shares, put expiry). Tolerant — a malformed
// file yields an empty map (no exclusions applied, exactly as the
// checker treats a name with no structured details).
function parsePositionDetails(content: string): Map<string, { kind: string | null; shares: number | null; expiry: string | null }> {
  const out = new Map<string, { kind: string | null; shares: number | null; expiry: string | null }>();
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    const details = raw.position_details;
    if (details && typeof details === "object" && !Array.isArray(details)) {
      for (const [k, v] of Object.entries(details as Record<string, unknown>)) {
        if (!v || typeof v !== "object") continue;
        const e = v as Record<string, unknown>;
        out.set(k.toUpperCase(), {
          kind: typeof e.kind === "string" ? e.kind : null,
          shares: typeof e.shares === "number" && Number.isFinite(e.shares) ? e.shares : null,
          expiry: typeof e.expiry === "string" ? e.expiry : null,
        });
      }
    }
  } catch {
    /* malformed holdings file → no structured details */
  }
  return out;
}

// Company-verified earnings dates from earnings_verified.json:
// ticker → its recorded report dates (YYYY-MM-DD). The "_note" key
// and any malformed entry contribute nothing.
function parseVerifiedEarnings(content: string): Map<string, string[]> {
  const out = new Map<string, string[]>();
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return out;
    for (const [k, v] of Object.entries(raw)) {
      if (k.startsWith("_") || !Array.isArray(v)) continue;
      const dates: string[] = [];
      for (const item of v) {
        if (item && typeof item === "object" && typeof (item as Record<string, unknown>).date === "string") {
          dates.push((item as Record<string, unknown>).date as string);
        }
      }
      if (dates.length > 0) out.set(k.toUpperCase(), dates);
    }
  } catch {
    /* malformed file → no verified dates */
  }
  return out;
}

// Company-verified earnings, full form (date + timing + the
// verification source text) for the Catalysts timeline. Same file
// and tolerance as parseVerifiedEarnings; the "_note" key and any
// malformed entry contribute nothing.
type VerifiedEarning = { ticker: string; date: string; timing: string | null; source: string | null };
function parseVerifiedEarningsFull(content: string): VerifiedEarning[] {
  const out: VerifiedEarning[] = [];
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return out;
    for (const [k, v] of Object.entries(raw)) {
      if (k.startsWith("_") || !Array.isArray(v)) continue;
      for (const item of v) {
        if (!item || typeof item !== "object") continue;
        const e = item as Record<string, unknown>;
        if (typeof e.date !== "string") continue;
        out.push({
          ticker: k.toUpperCase(),
          date: e.date,
          timing: typeof e.timing === "string" ? e.timing : null,
          source: typeof e.source === "string" ? e.source : null,
        });
      }
    }
  } catch {
    /* malformed file → no verified earnings */
  }
  return out;
}

// The macro catalyst calendar (catalyst_calendar.json): plain date
// lists per series. Only the four context series the timeline shows
// are read; anything else in the file is ignored.
function parseCatalystCalendar(content: string): { fomc: string[]; cpi: string[]; jobs: string[]; ppi: string[] } {
  const empty = { fomc: [] as string[], cpi: [] as string[], jobs: [] as string[], ppi: [] as string[] };
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return empty;
    const dates = (v: unknown): string[] =>
      Array.isArray(v) ? v.filter((d): d is string => typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d)) : [];
    return { fomc: dates(raw.fomc), cpi: dates(raw.cpi), jobs: dates(raw.jobs), ppi: dates(raw.ppi) };
  } catch {
    return empty;
  }
}

// One Catalysts-timeline entry (2026-12-09 audit): a FUTURE date
// only, from exactly two verified sources — company-verified
// earnings (earnings_verified.json) and the macro calendar
// (catalyst_calendar.json, Fed/BLS schedules). Yahoo-sourced
// earnings_dates.json entries are NEVER timeline entries. Sorted
// soonest-first by date, then by release time (BMO / 08:30 prints
// before the 14:00 FOMC decision before AMC prints).
const catalystEntrySchema = z.object({
  date: z.string(),
  time: z.string().nullable(),
  label: z.string(),
  kind: z.enum(["earnings", "macro"]),
  source: z.string(),
});
type CatalystEntry = z.infer<typeof catalystEntrySchema>;

function buildCatalystTimeline(verified: VerifiedEarning[], cal: { fomc: string[]; cpi: string[]; jobs: string[]; ppi: string[] }): CatalystEntry[] {
  const today = todayET();
  const timeRank = (time: string | null): number => {
    if (time == null) return 999;
    if (time === "BMO") return 420;
    if (time === "08:30") return 510;
    if (time === "14:00") return 840;
    if (time === "AMC") return 1000;
    return 700;
  };
  const out: CatalystEntry[] = [];
  for (const e of verified) {
    // Strictly future: a date that has already reported (AVGO Dec 9
    // AMC, read the same evening) is dropped, never shown as coming.
    if (e.date <= today) continue;
    out.push({ date: e.date, time: e.timing, label: `${e.ticker} earnings`, kind: "earnings", source: e.source ?? "earnings_verified.json" });
  }
  const macro: { dates: string[]; label: string; time: string }[] = [
    { dates: cal.cpi, label: "CPI", time: "08:30" },
    { dates: cal.jobs, label: "Jobs", time: "08:30" },
    { dates: cal.ppi, label: "PPI", time: "08:30" },
    { dates: cal.fomc, label: "FOMC", time: "14:00" },
  ];
  for (const m of macro) {
    for (const d of m.dates) {
      if (d <= today) continue;
      out.push({ date: d, time: m.time, label: m.label, kind: "macro", source: "catalyst_calendar.json — Fed/BLS schedules" });
    }
  }
  out.sort((a, b) => a.date.localeCompare(b.date) || timeRank(a.time) - timeRank(b.time) || a.label.localeCompare(b.label));
  return out.slice(0, 8);
}

// The logged scenario calls (scenario-calls-log.md): the tickers
// with a logged call (from the "### #N — TICKER" headings) and call
// #2's tokens, extracted from the file's own correction record —
// the dovish-FOMC override prices ("relief toward $14.72/$15.75")
// and the checkpoint level ("Mon close vs $13.56"; the second
// checkpoint, Wed post-FOMC close, is a token with no number).
// Nothing is extracted that the file does not state. asOf is the
// date the token-carrying record was stated — the correction
// line's own date ("CORRECTION (Dec 6, 19:52, ...)"), falling back
// to the latest "(stated <Mon> <D>" date in a call heading, with
// the year from the file's first 20xx year (its dated headings);
// the detail serve uses it to expire the tokens once the FOMC
// they were written for has passed (see getTickerDetail).
type ScenarioCallInfo = { tickers: Set<string>; overridePrices: [number, number] | null; checkpointLevel: number | null; asOf: string | null };
function parseScenarioLog(content: string): ScenarioCallInfo {
  const tickers = new Set<string>();
  for (const m of content.matchAll(/^###\s+#\d+\s+—\s+([A-Z]{1,6})\b/gm)) tickers.add(m[1]!);
  const ov = content.match(/relief toward \$([0-9]+(?:\.[0-9]+)?)\/\$([0-9]+(?:\.[0-9]+)?)/);
  const cp = content.match(/Mon close vs \$([0-9]+(?:\.[0-9]+)?)/);
  const months: Record<string, string> = { Jan: "01", Feb: "02", Mar: "03", Apr: "04", May: "05", Jun: "06", Jul: "07", Aug: "08", Sep: "09", Oct: "10", Nov: "11", Dec: "12" };
  const year = content.match(/\b(20\d{2})\b/)?.[1] ?? null;
  let asOf: string | null = null;
  if (year) {
    const corr = content.match(/CORRECTION \(([A-Z][a-z]{2}) (\d{1,2})/);
    const stated = [...content.matchAll(/\(stated [A-Z][a-z]{2} ([A-Z][a-z]{2}) (\d{1,2})/g)];
    const pick = corr ?? stated[stated.length - 1] ?? null;
    if (pick) {
      const mm = months[pick[1]!] ?? null;
      if (mm) asOf = `${year}-${mm}-${pick[2]!.padStart(2, "0")}`;
    }
  }
  return {
    tickers,
    overridePrices: ov ? [Number(ov[1]), Number(ov[2])] as [number, number] : null,
    checkpointLevel: cp ? Number(cp[1]) : null,
    asOf,
  };
}

// The ticker detail's scenario simulation (2026-12-09, holdings-
// gated per the follow-up): beta paths for a CURRENT Individual-
// account share holding only. The gate is computed per serve from a
// LIVE read of hidden_files/current-holdings.json (the same read
// refreshSources / refreshDashboard trigger on their polls — the
// holdings file is re-read on every getTickerDetail serve, so a
// sold name loses its simulation on the next refresh and a bought
// name gains one; nothing is hard-coded). Scope: kind "shares" in
// the Individual account, more than 1 share (AVAV's single share is
// never shown), never IRE (no Individual shares — it is a tag on
// IREN), never a short_put (ASTS — no price-path simulation for a
// short put). A holding with no snapshot beta gets no simulation.
const scenarioSimSchema = z.object({
  beta: z.number(),
  // The regular close the name last closed at (zones file's verified
  // lastClose, else the snapshot price) — kept as the record of the
  // close even when the paths anchor elsewhere.
  close: z.number(),
  // The displayed price the paths are computed FROM (2026-12-10
  // re-anchor): the decision strip's own price — the overnight
  // trade while the strip is showing the overnight price, the
  // regular close when the strip shows the close, and likewise the
  // live / pre-market / after-hours print when the strip shows one
  // of those. Paths = anchor × (1 + beta × QQQ move).
  anchor: z.number(),
  // The anchor's basis, stamped on the simulation so it never
  // looks live when it is stale: "overnight" (the strip's overnight
  // print), "close" (the last regular close), or the live session
  // the strip is showing. basisLabel is the exact stamp text the
  // client renders — "as of overnight" / "as of close Dec 9" /
  // "as of live price" / "as of pre-market" / "as of after-hours".
  // basisDate is the close's own date (YYYY-MM-DD, the zones
  // payload's asOf) when basis is "close", else null.
  basis: z.enum(["overnight", "close", "live", "pre-market", "after-hours"]),
  basisLabel: z.string(),
  basisDate: z.string().nullable(),
  paths: z.array(z.object({ qqqMove: z.number(), price: z.number() })),
  // Call tokens from the logged scenario call — present only when
  // the log carries a call for this name (today: IREN only).
  driver: z.string().nullable(),
  overridePrices: z.array(z.number()).nullable(),
  checkpointLevel: z.number().nullable(),
});
type ScenarioSim = z.infer<typeof scenarioSimSchema>;

// The destination hook's fired destinations under a given arming:
// state keys "<SRC>|<DEST>|<as_of>" with fired=true whose as_of IS
// the risk-transfer state's current as_of. Returns the destination
// tickers (deduplicated, in state order). An unparseable state
// yields none — the row type is skipped silently.
function parseDestinationFires(content: string, asOf: string | null): string[] {
  const out: string[] = [];
  if (!asOf) return out;
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    const tracked = raw.tracked;
    if (!tracked || typeof tracked !== "object" || Array.isArray(tracked)) return out;
    for (const [key, v] of Object.entries(tracked as Record<string, unknown>)) {
      if (!v || typeof v !== "object" || (v as Record<string, unknown>).fired !== true) continue;
      const parts = key.split("|");
      const dest = parts[1]?.trim().toUpperCase() ?? "";
      const keyAsOf = parts[2] ?? "";
      if (dest && keyAsOf === asOf && !out.includes(dest)) out.push(dest);
    }
  } catch {
    /* malformed state → no destination rows */
  }
  return out;
}

function buildActionQueue(args: {
  decisionStrips: Record<string, DecisionStrip>;
  riskDoc: RiskTransferDoc | null;
  vwap: { date: string; fireTimes: string[] } | null;
  destinationFires: string[];
  verifiedEarnings: Map<string, string[]>;
  held: Set<string>;
  positionDetails: Map<string, { kind: string | null; shares: number | null; expiry: string | null }>;
  zonesFile: { tickers: Map<string, ZonesFileEntry> } | null;
}): ActionQueueRow[] {
  const today = todayET();
  const prio: Record<ActionQueueRow["kind"], number> = {
    confirmed_trim: 0,
    transfer: 1,
    strength_trim: 2,
    destination: 3,
    vwap: 4,
    earnings: 5,
  };
  const rows: ActionQueueRow[] = [];
  const transferredSources = new Set((args.riskDoc?.transfers ?? []).map((t) => t.source));

  // Strip-classified trims — the strip's own classification, verbatim.
  for (const [ticker, strip] of Object.entries(args.decisionStrips)) {
    if (transferredSources.has(ticker)) continue;
    if (strip.classification === "TRIM_ON_CONFIRMED_CLOSE") {
      rows.push({ kind: "confirmed_trim", verb: "TRIM", ticker, detail: `${TRIM_STEP_PCT}%` });
    } else if (strip.classification === "TRIM_INTO_STRENGTH") {
      rows.push({ kind: "strength_trim", verb: "TRIM", ticker, detail: `${TRIM_STEP_PCT}%` });
    }
  }
  // Armed transfers.
  for (const t of args.riskDoc?.transfers ?? []) {
    rows.push({ kind: "transfer", verb: "TRIM", ticker: t.source, detail: `→ ${t.dest} ${t.pct}%` });
  }
  // Destination at support (fired under the current arming).
  for (const dest of args.destinationFires) {
    rows.push({ kind: "destination", verb: "ENTER", ticker: dest, detail: "· at support" });
  }
  // VWAP extension fired today — the hook's ticker is IREN by
  // construction (iren-vwap-fade-alerts).
  if (args.vwap && args.vwap.date === today && args.vwap.fireTimes.length > 0) {
    rows.push({ kind: "vwap", verb: "TAKE PROFIT", ticker: "IREN", detail: "· VWAP ext" });
  }
  // Earnings eve: verified date IS the next trading day, held, and
  // not excluded under the checker's own rules.
  if (args.verifiedEarnings.size > 0) {
    const eve = nextTradingDayStr(today);
    const longPutHorizon = addMonthsStr(today, 12);
    for (const ticker of args.held) {
      const dates = args.verifiedEarnings.get(ticker);
      if (!dates || !dates.includes(eve)) continue;
      const details = args.positionDetails.get(ticker);
      if (details?.kind === "none") continue;
      if (details?.kind === "short_put" && details.expiry && details.expiry > longPutHorizon) continue;
      if (details?.kind === "shares" && details.shares != null) {
        const lastClose = args.zonesFile?.tickers.get(ticker)?.last_close ?? null;
        if (lastClose != null && details.shares * lastClose < 1000) continue;
      }
      rows.push({ kind: "earnings", verb: "DECIDE", ticker, detail: `· earnings ${weekdayShort(eve)}` });
    }
  }
  rows.sort((a, b) => prio[a.kind] - prio[b.kind] || a.ticker.localeCompare(b.ticker));
  return rows.slice(0, 5);
}

// Structured positions from current-holdings.json: share counts per
// ticker (kind "shares" only) plus a structured cash figure when the
// file carries one. Also returns `individual`: the per-ticker share
// count held in the Individual account, from the entry's `accounts`
// split (Schwab live reads of Dec 1-2, 2026; the file's
// position_details note records the splits). An entry whose
// `accounts` split names no Individual shares contributes nothing to
// `individual` (IRE lives only in Roth / Rollover, so it is absent);
// an entry with NO `accounts` split at all falls back to its total
// share count (pre-split file shape — the position's account is then
// unstated, never guessed per-account). Tolerant — a malformed file
// yields no positions (the donut then hides), never guessed ones.
function parseHoldingsPositions(content: string): {
  shares: Map<string, number>;
  individual: Map<string, number>;
  cash: number | null;
} {
  const shares = new Map<string, number>();
  const individual = new Map<string, number>();
  let cash: number | null = null;
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    const topCash = raw.cash_usd ?? raw.cash;
    if (typeof topCash === "number" && Number.isFinite(topCash) && topCash > 0) cash = topCash;
    const details = raw.position_details;
    if (details && typeof details === "object" && !Array.isArray(details)) {
      for (const [k, v] of Object.entries(details as Record<string, unknown>)) {
        if (!v || typeof v !== "object") continue;
        const e = v as Record<string, unknown>;
        if (e.kind === "shares" && typeof e.shares === "number" && Number.isFinite(e.shares) && e.shares > 0) {
          const ticker = k.toUpperCase();
          shares.set(ticker, e.shares);
          const accounts = e.accounts;
          if (accounts && typeof accounts === "object" && !Array.isArray(accounts)) {
            const ind = (accounts as Record<string, unknown>).individual;
            if (typeof ind === "number" && Number.isFinite(ind) && ind > 0) individual.set(ticker, ind);
          } else {
            individual.set(ticker, e.shares);
          }
        } else if (e.kind === "cash") {
          const amt = typeof e.value === "number" ? e.value : typeof e.amount === "number" ? e.amount : null;
          if (amt != null && Number.isFinite(amt) && amt > 0) cash = amt;
        }
      }
    }
  } catch {
    /* malformed holdings file → no positions, donut hidden */
  }
  return { shares, individual, cash };
}

type RiskTransferDoc = {
  brakeOn: boolean;
  transfers: { source: string; dest: string; pct: number }[];
  asOf: string | null;
  leader: string | null;
  gateOn: boolean | null;
};

// The risk-transfer state file as a whole doc (brake, armed transfers
// as a LIST, regime) — the donut's flow overlay. Same tolerant rules
// as parseRiskTransfers; a malformed doc contributes nothing.
function parseRiskTransferDoc(content: string): RiskTransferDoc | null {
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return null;
    const brake = raw.brake as Record<string, unknown> | null;
    const brakeOn = brake != null && typeof brake === "object" ? brake.on === true : false;
    const regime = raw.regime as Record<string, unknown> | null;
    const leader =
      regime != null && typeof regime === "object" && typeof regime.leader === "string" && regime.leader ? regime.leader : null;
    const gateOn = regime != null && typeof regime === "object" && typeof regime.gate_on === "boolean" ? regime.gate_on : null;
    const asOf = typeof raw.as_of === "string" ? raw.as_of : null;
    const transfers: RiskTransferDoc["transfers"] = [];
    if (Array.isArray(raw.transfers)) {
      for (const item of raw.transfers) {
        if (!item || typeof item !== "object") continue;
        const e = item as Record<string, unknown>;
        const source = typeof e.source === "string" ? e.source.trim().toUpperCase() : "";
        const stepPct = typeof e.step_pct === "number" && Number.isFinite(e.step_pct) ? e.step_pct : null;
        if (!source || stepPct == null) continue;
        const pct = Math.round(stepPct * 100);
        if (e.action === "transfer") {
          const dest = typeof e.destination === "string" ? e.destination.trim().toUpperCase() : "";
          if (!dest) continue;
          transfers.push({ source, dest, pct });
        } else if (e.action === "trim_to_cash") {
          transfers.push({ source, dest: "CASH", pct });
        }
      }
    }
    return { brakeOn, transfers, asOf, leader, gateOn };
  } catch {
    return null;
  }
}

// The price the board itself would show for a name right now — the
// decision strip's resolution, verbatim: regular session → the live
// regular price; an extended session → its stored trade only when
// the stored session IS the live one; otherwise the regular close.
function livePriceOf(snap: Snapshot): number | null {
  const session = extSessionOf(new Date());
  if (session === "pre" || session === "post" || session === "overnight") {
    const label = session === "pre" ? "Pre-market" : session === "post" ? "After-hours" : "Overnight";
    if (snap.extPrice != null && snap.extSession === label) return snap.extPrice;
  }
  return snap.price;
}

function buildRotation(args: {
  positions: Map<string, number>;
  cash: number | null;
  byTicker: Map<string, Snapshot>;
  zonesFile: { tickers: Map<string, ZonesFileEntry> } | null;
  riskDoc: RiskTransferDoc | null;
  track: StrategyTrack | null;
}): Rotation | null {
  if (args.positions.size === 0) return null;
  const r2 = (n: number) => Math.round(n * 100) / 100;
  const valued: { ticker: string; value: number }[] = [];
  for (const [ticker, shares] of args.positions) {
    // Never shown (Ani, restated 2026-12-07: "I told you not to show
    // AVAV or things that are literally just one share"): AVAV is
    // excluded outright, and any position of one share or fewer is
    // excluded outright — skipped BEFORE pricing, so it is never a
    // segment, never folded into "Other", never counted in the
    // total, and an unpriceable one can never hide the whole donut.
    if (ticker === "AVAV" || shares <= 1) continue;
    const snap = args.byTicker.get(ticker);
    let price: number | null = snap ? livePriceOf(snap) : null;
    if (price == null || !(price > 0)) {
      const entry = args.zonesFile?.tickers.get(ticker);
      price = entry && entry.last_close > 0 ? entry.last_close : null;
    }
    // One unpriceable position would falsify every weight — hide.
    if (price == null || !(price > 0)) return null;
    valued.push({ ticker, value: r2(shares * price) });
  }
  // IRE fold (Ani, 2026-12-06; mostly superseded by the
  // Individual-account scope, 2026-12-07): positions here are
  // Individual-account shares only, and IRE is held solely in the
  // Roth / Rollover accounts, so IRE normally never reaches this
  // loop. The fold stays as the guard for a position_details entry
  // with no `accounts` split (the parse fallback counts its total
  // shares): IRE is a leveraged product derived from IREN — the
  // board keys off the non-leveraged reference name, so it never
  // renders as its own segment; its value (priced at IRE's own
  // last close above) merges into the IREN segment.
  const ireIdx = valued.findIndex((v) => v.ticker === "IRE");
  if (ireIdx >= 0) {
    const ire = valued[ireIdx]!;
    valued.splice(ireIdx, 1);
    const iren = valued.find((v) => v.ticker === "IREN");
    if (iren) iren.value = r2(iren.value + ire.value);
    else valued.push({ ticker: "IREN", value: ire.value });
  }
  valued.sort((a, b) => b.value - a.value);
  // Remaining micro positions (Ani's <$1,000 small-position line;
  // one-share positions never reach here — they are excluded
  // outright in the loop above) fold into "Other".
  const MICRO_USD = 1000;
  const main = valued.filter((v) => v.value >= MICRO_USD);
  const microTotal = valued.filter((v) => v.value < MICRO_USD).reduce((s, v) => s + v.value, 0);
  const slices: { ticker: string; value: number }[] = [...main];
  if (args.cash != null && args.cash > 0) slices.push({ ticker: "CASH", value: r2(args.cash) });
  slices.sort((a, b) => b.value - a.value);
  if (microTotal > 0) slices.push({ ticker: "OTHER", value: r2(microTotal) });
  const total = slices.reduce((s, v) => s + v.value, 0);
  if (!(total > 0) || slices.length === 0) return null;
  const segments = slices.map((s) => ({ ticker: s.ticker, value: s.value, pct: Math.round((s.value / total) * 10000) / 100 }));
  // The #72 active basket: the track's own stance first (INDEX /
  // RISK-OFF holds QQQ; RISK-ON leads with its named next leader),
  // the risk-transfer state file's regime block as the fallback.
  let basketLabel: string | null = null;
  const track = args.track;
  if (track && track.lastRegime != null) {
    if (track.lastRegime === "INDEX" || track.lastRegime === "RISK-OFF") basketLabel = "QQQ (risk-off)";
    else if (track.lastRegime === "RISK-ON") basketLabel = track.nextLeader ? `${track.nextLeader.group} (risk-on)` : null;
  }
  if (basketLabel == null && args.riskDoc) {
    if (args.riskDoc.gateOn === false) basketLabel = "QQQ (risk-off)";
    else if (args.riskDoc.leader) basketLabel = `${args.riskDoc.leader} (risk-on)`;
  }
  return {
    scope: "individual" as const,
    segments,
    total: r2(total),
    brakeOn: args.riskDoc?.brakeOn ?? false,
    transfers: args.riskDoc?.transfers ?? [],
    basketLabel,
    asOf: args.riskDoc?.asOf ?? null,
  };
}

// The board's "Today" strip: only what changed / matters today, each
// line omitted when its data does not exist. Composed server-side from
// payloads the board already serves (Desk tracker, #33 track state,
// IREN settings) — no new computation of any strategy. Desk grades
// only (Ani, 2026-11-11): there is deliberately no local-changes line.
// Rule-change annotations (2026-12-09 audit fix): grade moves that
// came from a grading-RULE change, not from the market. On
// 2026-12-09 Ani adopted the SOFT veto (one bearish analyst caps at
// A, two or more cap at B — tests #92/#93; completed_grades.py) and
// the evening snapshot was rebuilt under it: SNDK, MU and CRWV moved
// B → A on the rule change alone. The rebuild also re-baselined the
// tracker, overwriting those names' prior grades to A in
// grades.json — so the ordinary change detection (which anchors on
// prior_grade / the previous snapshot) can no longer be relied on
// to show or label the crossings, and where the tracker diff does
// still surface them they read as market upgrades. The crossings
// are therefore carried as an explicit annotation, keyed to the
// Desk snapshot date they belong to: while the board's Desk doc is
// the 2026-12-09 snapshot, the Today strip serves these moves
// labelled as rule changes alongside (and merged with) the genuine
// changes. A second block was added 2026-12-10 for the test #101
// adoption (technical analyst removed) — ten more crossings on the
// same Dec 9 close. Frozen history is never rewritten — this is an
// added annotation on the serve, nothing in the tracker files or
// grades.json changes.
const RULE_CHANGE_ANNOTATIONS: { date: string; note: string; changes: { ticker: string; from: string; to: string }[] }[] = [
  {
    date: "2026-12-09",
    note: "soft veto adopted",
    changes: [
      { ticker: "SNDK", from: "B", to: "A" },
      { ticker: "MU", from: "B", to: "A" },
      { ticker: "CRWV", from: "B", to: "A" },
    ],
  },
  {
    // Second rule change on the SAME Dec 9 close (adopted
    // 2026-12-10): the technical analyst was removed from the live
    // grade (test #101, Ani's direction). Ten names moved on the
    // rule alone. CRWV / MU / SNDK appear in both blocks — two
    // separate rule changes hit them on the same close (soft veto
    // B → A, then technical removal A → A+).
    date: "2026-12-09",
    note: "technical analyst removed (test #101 adopted)",
    changes: [
      { ticker: "APLD", from: "C", to: "B" },
      { ticker: "COHR", from: "C", to: "B" },
      { ticker: "CORZ", from: "C", to: "B" },
      { ticker: "GOOGL", from: "B", to: "A" },
      { ticker: "IREN", from: "C", to: "B" },
      { ticker: "STX", from: "B", to: "A" },
      { ticker: "WDC", from: "B", to: "A" },
      { ticker: "CRWV", from: "A", to: "A+" },
      { ticker: "MU", from: "A", to: "A+" },
      { ticker: "SNDK", from: "A", to: "A+" },
    ],
  },
];

const todaySchema = z.object({
  deskChanges: z.array(z.object({ ticker: z.string(), from: z.string(), to: z.string() })),
  // Grade crossings caused by a grading-rule change on the current
  // Desk snapshot's date (see RULE_CHANGE_ANNOTATIONS) — served so
  // the Today strip can show them labelled as rule changes even
  // where the re-baselined tracker no longer surfaces them as
  // changes at all. Empty on every other date.
  ruleChanges: z
    .array(z.object({ ticker: z.string(), from: z.string(), to: z.string(), note: z.string() }))
    .default([]),
  regimeLine: z.string().nullable(),
  // The full position line (shares + the settings note) — kept in the
  // payload as the record; since the 2026-12-06 wording purge the
  // main board renders only positionShares below.
  positionLine: z.string().nullable(),
  // The shares fragment alone ("IREN 8,514 sh") — the only part of
  // the position line the glance board renders.
  positionShares: z.string().nullable(),
});

// Buy candidates for the board's action list (Ani's rule, 2026-11-13):
// ONLY Desk A / A+ names may be presented as buy candidates — names
// graded below A never appear here (they stay watch/avoid context in
// the grades section). Each candidate carries its price-structure
// trigger — the name's descending trendline (the live system's entry
// method) or, when no trendline is active, its calculated pivot —
// evaluated from the name's own stored daily bars with the same
// zones/trendlines computation the chart uses. `confirmed` means the
// trigger has confirmed ON A CLOSE (a daily close above the line /
// pivot). A candidate reads state "buy" only when its trigger is
// confirmed, the #72 regime is RISK-ON and the catalyst guard is
// off; otherwise it is "waiting" and `blockers` names exactly what
// it is waiting on, terse. Blockers are ONLY those three — an
// unconfirmed trigger, regime off, guard on. Earnings are context
// only and NEVER block or fail a Buy (Ani's rule, 2026-11-11): a
// candidate's own earnings date appears in the earnings strip and
// the detail view, never in this list.
// Ranked: buys first, then confirmed-but-blocked, then by distance to
// the trigger (closest first). IREN / QQQ are excluded: they get
// their own dedicated rows in the action panel. Other held names
// (SNDK) stay listed — the row is the "add more?" surface for them.
// The dashboard grades nothing and invents no
// trigger: a name with no snapshot or no computable trigger is
// simply not listed.
const buyCandidateSchema = z.object({
  ticker: z.string(),
  grade: z.string(),
  price: z.number(),
  changePercent: z.number().nullable(),
  triggerLabel: z.string(),
  triggerPrice: z.number(),
  distPct: z.number(),
  confirmed: z.boolean(),
  // Confirmed on a past close but the LIVE price has since fallen
  // back under the trigger (SNDK: Thu close confirmed over its pivot,
  // Fri pre-market price 3.4% under it). The confirmation stands —
  // closes decide — but a trader needs the tension on the row, not a
  // bare "confirmed ✓" over a price that is under the level.
  belowTrigger: z.boolean(),
  state: z.enum(["buy", "waiting"]),
  blockers: z.array(z.string()),
});

const refreshSourcesResponse = z.object({
  ok: z.literal(true),
  refreshedAt: z.string(),
  deskCapturedAt: z.string().nullable(),
});

const dashboardResponse = z.object({
  snapshots: z.array(snapshotSchema),
  catalysts: z.array(z.object({ topic: z.string(), title: z.string(), source: z.string().nullable(), url: z.string().nullable(), publishedAt: z.string().nullable() })),
  settings: z.array(settingsSchema),
  earnings: z.array(z.object({ ticker: z.string(), eventDate: z.string(), label: z.string().nullable(), daysAway: z.number() })),
  // The Catalysts timeline (2026-12-09 audit): future entries only,
  // from company-verified earnings + the macro calendar, sorted
  // soonest-first by date then release time. The old mood line, the
  // main-board IREN scenarios and the VIX timing payload are GONE
  // from this response (2026-12-09 removals): the mood duplicated
  // the status pill + guard, the scenarios live in IREN's detail
  // view now, and no alert ever fired from the VIX timing layer.
  catalystTimeline: z.array(catalystEntrySchema),
  refreshedAt: z.string().nullable(),
  guard: z.object({ active: z.boolean(), eventActive: z.boolean(), reasons: z.array(z.string()) }),
  majorEvents: z.array(z.object({ eventDate: z.string(), endDate: z.string().nullable(), label: z.string(), daysAway: z.number(), guardEvent: z.boolean() })),
  grades: gradesSnapshotSchema.nullable(),
  strategyTrack: strategyTrackSchema.nullable(),
  hybrid33Track: hybrid33TrackSchema.nullable(),
  c5v3Track: c5v3TrackSchema.nullable(),
  desk: deskDocSchema.nullable(),
  today: todaySchema,
  buyCandidates: z.array(buyCandidateSchema),
  // Per-held-name live decision strips for the board's decision
  // chips — the SAME buildDecisionStrip computation the detail
  // view's strip serves (same values, same session tagging), keyed
  // by ticker, held names only (the ticker keys of
  // current-holdings.json). A held name the zones file does not
  // carry has no entry — never a computed substitute.
  decisionStrips: z.record(z.string(), decisionStripSchema),
  // The Rotation donut payload (Ani, 2026-12-06): held-equity
  // allocation segments (shares positions from current-holdings.json's
  // position_details, priced off the board's own snapshots / the
  // zones file's verified closes), the risk-transfer brake + armed
  // transfers, and the #72 active-basket label — computed per serve
  // from the same fresh file reads as the decision chips, so it rides
  // the board's 90-second poll. Null when any position is
  // unpriceable: the visual hides rather than show wrong weights.
  rotation: rotationSchema.nullable(),
  // The main board's status pill (Ani, 2026-12-06): one state at the
  // very top of the board, composed per serve from the alert system's
  // own state files (risk-transfer-state.json + the VWAP hook's state
  // file) — see buildStatusPill. Never null: the calm default is
  // "Wait".
  statusPill: statusPillSchema,
  // The main board's action queue (Ani, 2026-12-06): rows only for
  // live action states (see buildActionQueue), composed per serve
  // from the same reads as the status pill and the decision strips.
  // Empty when nothing is actionable — the client then renders no
  // "Now" section at all; the absence is the signal.
  actionQueue: z.array(actionQueueRowSchema),
  // IRE's share count from current-holdings.json's structured
  // position_details (Ani, 2026-12-06 fold): IRE is a leveraged
  // product derived from IREN and has no standalone presence on the
  // board — IREN's holding card, detail view and Today tag carry it
  // as the small tag "IRE 45,600 sh" next to IREN's own share count.
  // Null when the holdings file carries no IRE shares position.
  ireShares: z.number().nullable(),
  // Sector (peer-group) valuation medians + per-peer multiples — the
  // sector's going rate each name's cheap/rich read is measured
  // against (see PEER_GROUPS). Empty until the first refresh with
  // valuation data lands.
  peerGroups: z.array(peerGroupSchema),
  // When the file-backed sources (Desk grades, grades snapshot, paper
  // tracks) were last re-checked against their source files — the
  // handler re-reads any source whose stored copy is over 3 minutes
  // old before serving, so this is the board's panel-freshness time.
  sourcesCheckedAt: z.string().nullable(),
});

// Last forming-bar aggregate served by getLiveSession, per ticker —
// the monotonic merge there (a cumulative session bar never
// un-trades) reads the previous serve from this map.
const liveSessionAgg = new Map<string, { date: string; open: number; high: number; low: number; close: number; volume: number | null }>();

export const Actions = {
  getDashboard: defineAction({
    description: "Returns the cached dashboard: all ticker snapshots with computed technicals, holdings settings/levels, catalysts, earnings dates, market mood, the catalyst guard state, QQQ-gated IREN scenarios, the live strategy state — test #72 subsector rotation, the system of record since the Nov 13, 2026 session, run forward on the challenger paper track (regime, basket weight w, value, return, drawdown and its ledger series vs SPY/QQQ, read verbatim from the challenger track's status.json/ledger.csv, never computed here) with the H3 paper value series as a benchmark line only — plus the continuing #33 plain-hybrid PARALLEL paper track's alongside state (running value, cumulative return, drawdown, session count, read verbatim from the hybrid33-paper-trading status.json/ledger.csv, never computed here; #33 did not stop when #72 took over) — the C5-V3 forward paper track (completed DeepSeek-tone grades, test #47: cash, total value, started state, first reset / judgement dates, sessions, open sleeve position and its ledger series, read verbatim from the c5v3 track's status.json/ledger.csv, never computed here) — and the stored grades snapshot (kept server-side as the record behind the earnings guard's name blocks; the board displays no local grades anywhere — Ani's 2026-11-11 directive: Desk grades only, no comparison). The board carries only the live strategy — the superseded 9/21 reclaim system (backtests, signal arrows, Best Buy/Sell ideas, rotation) was removed entirely. Also serves the Desk doc (current Desk grades for every name the daily computation grades — the tracker's 32 tracked names from its snapshot files, completed server-side from the same daily snapshot (grades.json daily_grades) for the names outside the tracker's universe, since the tracker itself is written from that snapshot; and when the daily run's close date is newer than the tracker snapshot's, the run itself is the current snapshot for every name it carries — its grades, its prior_grade-anchored transitions and its date become the doc's, so the board never serves an older evening's grades under an older date once the newer close run exists — the Desk plan date, per-name last Desk grade changes and the full per-name change history from the tracker snapshots, each name's grade-tenure start date — the first snapshot date of its current grade's unbroken run, never earlier than the first tracked snapshot — and the latest snapshot's changes — read verbatim from the tracker files, null when no snapshot has ever been stored) and the composed Today strip (latest Desk changes, the live track's regime line, and the IREN position line from settings — shares plus the settings note while today is on or before its note-until date; each line empty/null when its data does not exist; the strip also carries ruleChanges — the grade crossings grading-rule changes caused on the current Desk snapshot's date (on the 2026-12-09 close: the soft-veto adoption — SNDK / MU / CRWV B → A — and the 2026-12-10 test #101 adoption removing the technical analyst — APLD / COHR / CORZ C → B, GOOGL / STX / WDC B → A, IREN C → B, CRWV / MU / SNDK A → A+), served from explicit annotations because the rebuilds' tracker re-baselines overwrote those names' prior grades, so ordinary change detection cannot be relied on to show or label them; empty on every other snapshot date), plus the VIX timing layer (verified ^VIX 10y Monday / intraday probabilities — gap +3.55% avg, open→close −1.49% avg, 93% spike-high rate, and the Fri≥30 Monday-down 68% cut — composed with the live ET session, the VIXY proxy and QQQ's zone/200-day position, all priced through the board's one live-price resolution so its VIXY/QQQ line never contradicts the cards; the windows and stats follow the panel's own day — the Monday arc and the Monday stats are served only on Monday-framed days (Monday, Friday, the weekend), other weekdays get their own session windows and no stats block; a timing/probability layer for WHEN/HOW to execute only, never a trigger), plus the buy-candidate list for the action panel: Desk A/A+ names only (below-A names are never buy candidates), each with its price-structure trigger (descending trendline or calculated pivot from its own stored bars, the chart's own computation), whether that trigger has confirmed on a close, and a state of buy only when confirmed + regime RISK-ON + guard off and no STRONG downgrade — otherwise waiting with the blockers named (blockers are only the unconfirmed trigger, regime off, the catalyst guard — elections / major policy inside their 5-trading-day window only; FOMC is context only since the 2026-12-02 test #89 verdict and never arms it — and the STRONG-downgrade conditions, VIX spiking or QQQ below its 200-day, which the guard payload keeps distinct from the catalyst guard via eventActive; earnings are context only and never block a Buy); ranked buys first, then by distance to trigger. Freshness: before serving, the handler re-reads any file-backed source (Desk doc, grades snapshot, live track, #33 parallel track, C5-V3 track) whose stored copy is over 3 minutes old and reports sourcesCheckedAt, so no panel waits for the 8am/8pm full refresh to follow its source files. Also serves decisionStrips: the detail view's live decision strip (buildDecisionStrip — the trim_context.py ATR gate: classification WAIT / TRIM INTO STRENGTH / TRIM ON CONFIRMED CLOSE, operative support with distance in ATR, touch quality, the price's own session tag) computed per serve for every held name (the ticker keys of current-holdings.json, read fresh on every serve together with zones_trendlines.json), keyed by ticker, so the board's held-name rows/cards carry the same decision chip as the detail strip; a held name the zones file does not carry has no entry. Each strip also carries the risk-transfer mechanism's armed step for that name when one exists (transfer: read verbatim from hidden_files/risk-transfer-state.json on the same per-serve read path — destination ticker and step_pct as a whole percent, or CASH for a trim_to_cash step; null when no entry names the ticker or the state file is missing/unreadable), which the board chip renders as a compact '→ DEST pct%' suffix. Also serves rotation: the main board's Rotation donut payload, scoped to the Individual account only (Ani, 2026-12-07 — that account holds no leveraged products) — held-equity allocation segments (one per shares position held in the Individual account, from current-holdings.json's structured position_details per-account `accounts` splits, priced off the board's own snapshots with the decision strip's live-price resolution, the zones file's verified last_close for held names the board carries no snapshot for; IREN counts at its 8,405 Individual shares, not the 8,514 all-account total, and IRE — held only in the Roth / Rollover accounts — is excluded entirely, never a segment and no longer folded into IREN; AVAV and any position of one share or fewer are likewise excluded entirely — never a segment, never folded into Other, never counted in the total (Ani, restated 2026-12-07); remaining positions under $1,000 fold into an Other slice; a Cash segment only when the holdings file carries a structured cash figure), the risk-transfer drawdown brake and every armed transfer (read verbatim from the same state file), and the #72 rotation's active-basket label from the live track's stance — null when any in-scope position has no usable price, so the visual hides rather than show wrong weights. Also serves statusPill: the main board's single status indicator, composed per serve from the alert system's own state — an armed transfer from risk-transfer-state.json ('→ DEST pct%'), else a VWAP extension the iren-vwap-fade-alerts hook actually fired today per its own state file ('VWAP ext · fired HH:MM'; the state is skipped silently when that file is unreadable — no VWAP is ever computed here), else the state file's drawdown brake ('Brake on'), else the calm default 'Wait'; a risk-transfer state older than today's ET date is flagged stale with its as_of date so the pill renders muted + dated, never as live — with one brake-leg exception: when the state file is older than the newest completed session the zones file carries, no transfer is armed in it, and that session's verified QQQ close sits below QQQ's 200-day, the brake is on at that close by the mechanism's own rule (the QQQ leg alone decides it), so the pill serves 'Brake on' as of that session instead of the file's older date; the override can only turn the brake on, and transfers are never overridden. Also serves actionQueue: the main board's action queue, composed per serve from the same live action states (armed transfers and decision-strip TRIM classifications from the reads above, the VWAP hook's fired-today state, the risk-transfer destination hook's fired state for the current arming, and company-verified earnings dates from earnings_verified.json for a held, non-excluded name reporting on the next trading day, with the earnings-eve checker's own exclusions); each row is verb + ticker + the one essential number/label, priority-ordered and capped at 5, and the array is empty when nothing is actionable so the board renders no queue section at all. Also serves ireShares: IRE's share count from the holdings file's structured position_details (null when no IRE position exists), for the folded 'IRE 45,600 sh' tag on IREN's holding card, detail view and Today line — IRE is a leveraged product derived from IREN and has no standalone presence anywhere on the board (no snapshot, no watchlist row, no holding card, no donut segment, no decision chip).",
    request: z.object({}),
    response: dashboardResponse,
    privileged: [privileged.readGradesSnapshot, privileged.readChallengerTrack, privileged.readHybrid33Track, privileged.readH3Ledger, privileged.readC5v3Track, privileged.readDeskTracking, privileged.readEarningsDates, privileged.readZonesTrendlines, privileged.readCurrentHoldings, privileged.readRiskTransferState, privileged.readVwapHookState, privileged.readEarningsVerified, privileged.readDestinationHookState, privileged.readCatalystCalendar],
    async handler(ctx): Promise<z.infer<typeof dashboardResponse>> {
      await ensureSeeds(ctx);
      // Freshness self-heal (Ani, 2026-11-12: nothing stale at any
      // time): re-read any file-backed source whose stored copy is
      // over 3 minutes old BEFORE serving, so a source update that
      // landed after the last full refresh — the evening Desk capture,
      // the desk nightly record, the C5-V3 track update — is on the
      // board at this load, not at tomorrow's 8am refresh.
      const sourcesCheckedAt = await syncFileSourcesIfStale(ctx, false);
      // First load after the grades wiring: if nothing is stored yet,
      // pull the current snapshot once so the Grades view is populated
      // without waiting for the next scheduled refresh.
      let grades = await loadGrades(ctx);
      if (!grades) {
        await syncGradesSnapshot(ctx);
        grades = await loadGrades(ctx);
      } else if (!grades.nameBlocks || Object.keys(grades.nameBlocks).length === 0 || grades.gradesEngine == null || grades.dailyGrades.length === 0) {
        // Stored snapshot predates the name_blocks wiring, the
        // completed-grades (DeepSeek tone) fields or the daily_grades
        // stances wiring (2026-12-09) — re-read grades.json once so
        // the per-name earnings guard, the tone freshness and the
        // analyst strip's stances / veto_cap are present.
        await syncGradesSnapshot(ctx);
        const refreshed = await loadGrades(ctx);
        if (refreshed && (Object.keys(refreshed.nameBlocks ?? {}).length > 0 || refreshed.gradesEngine != null || refreshed.dailyGrades.length > 0)) grades = refreshed;
      }
      // Same lazy first-load pattern for the live strategy track.
      let strategyTrack = await loadStrategyTrack(ctx);
      if (!strategyTrack) {
        await syncStrategyTrack(ctx);
        strategyTrack = await loadStrategyTrack(ctx);
      } else if (strategyTrack.series.some((r) => !r.riskOn && r.basket == null)) {
        // Stored payload predates the per-session riskOn / basket
        // wiring (2026-12-10, rotation-performance chart): a risk-off
        // session's held basket is QQQ by the system's own rule, so a
        // null basket on one marks the stale shape — re-read the
        // track files once so the shading / switch markers are real.
        await syncStrategyTrack(ctx);
        const refreshed = await loadStrategyTrack(ctx);
        if (refreshed && !refreshed.series.some((r) => !r.riskOn && r.basket == null)) strategyTrack = refreshed;
      }
      // Same lazy first-load pattern for the C5-V3 forward track.
      let c5v3Track = await loadC5v3Track(ctx);
      if (!c5v3Track) {
        await syncC5v3Track(ctx);
        c5v3Track = await loadC5v3Track(ctx);
      }
      // Same lazy first-load pattern for the #33 parallel track.
      let hybrid33Track = await loadHybrid33Track(ctx);
      if (!hybrid33Track) {
        await syncHybrid33Track(ctx);
        hybrid33Track = await loadHybrid33Track(ctx);
      }
      // Same lazy first-load pattern for the DeepMatter Desk doc. When
      // the tracker files are missing/unreadable the sync is a no-op
      // and desk stays null — no Desk chips or lines anywhere. A
      // stored doc predating the transitions field (which the chart's
      // Desk markers derive from) is re-read once so it is present.
      let desk = await loadDesk(ctx);
      if (!desk || desk.transitions === undefined || desk.gradeSince === undefined) {
        await syncDeskSnapshot(ctx);
        desk = (await loadDesk(ctx)) ?? desk;
      }
      const db = ctx.db<typeof schema>();
      const [snaps, settings, catRows, earnRows, logRows, majorRows] = await Promise.all([
        loadSnapshots(ctx),
        loadSettings(ctx),
        db.select().from(schema.catalysts).orderBy(asc(schema.catalysts.id)),
        db.select().from(schema.earnings),
        db.select().from(schema.refreshLog).orderBy(asc(schema.refreshLog.id)),
        db.select().from(schema.majorEvents),
      ]);
      const byTicker = new Map(snaps.map((s) => [s.ticker, s]));
      const qqq = byTicker.get("QQQ") ?? null;

      // Board decision chips (2026-12-06 follow-up): the detail
      // view's live decision strip, computed here for every HELD
      // name so the board's rows/cards carry the decision layer
      // without opening a name. The held set (current-holdings.json
      // keys) and the zones file are read fresh on every serve —
      // the same reads getTickerDetail makes — and buildDecisionStrip
      // is the one computation, run on the same stored snapshot the
      // board renders, so a chip can never disagree with the strip
      // in the name's detail view. A held name with no stored bars
      // or no zones-file entry gets no chip, never a substitute.
      const decisionStrips: Record<string, DecisionStrip> = {};
      let rotation: Rotation | null = null;
      // IRE's share count for IREN's folded tag (see the schema note);
      // set inside the holdings-read block below, null when the
      // holdings file carries no IRE shares position.
      let ireShares: number | null = null;
      // Status pill default — replaced inside the block below once the
      // alert state files are read; stays the calm "Wait" when neither
      // file yields a state.
      let statusPill: StatusPill = { kind: "wait", label: "Wait", stale: false, asOf: null };
      // Action queue default — replaced inside the block below once
      // the alert state files are read; stays empty (no "Now"
      // section renders) when no live action state exists.
      let actionQueue: ActionQueueRow[] = [];
      // Catalysts timeline default — replaced inside the block
      // below from the verified-earnings + macro-calendar reads.
      let catalystTimeline: CatalystEntry[] = [];
      {
        let held = new Set<string>();
        let holdingsPositions: { shares: Map<string, number>; individual: Map<string, number>; cash: number | null } = {
          shares: new Map(),
          individual: new Map(),
          cash: null,
        };
        let positionDetails = new Map<string, { kind: string | null; shares: number | null; expiry: string | null }>();
        let riskDoc: RiskTransferDoc | null = null;
        try {
          const hres = await ctx.executePrivileged(privileged.readCurrentHoldings, {});
          if (hres.found && hres.content) {
            held = parseHeldTickers(hres.content);
            holdingsPositions = parseHoldingsPositions(hres.content);
            positionDetails = parsePositionDetails(hres.content);
            ireShares = holdingsPositions.shares.get("IRE") ?? null;
          }
        } catch {
          /* holdings file unreadable → no chips, never guessed ones */
        }
        let zonesFile: { generatedAt: string | null; tickers: Map<string, ZonesFileEntry> } | null = null;
        try {
          const zres = await ctx.executePrivileged(privileged.readZonesTrendlines, {});
          if (zres.found && zres.content) zonesFile = parseZonesFile(zres.content);
        } catch {
          /* zones file unreadable → no chips */
        }
        // Risk-transfer suffixes (Ani, 2026-12-06): the mechanism's
        // state file, read fresh on this same per-serve path. A
        // missing/unreadable file parses to an empty map — chips
        // render exactly as before, never an error state.
        let riskTransfers = new Map<string, { dest: string; pct: number }>();
        try {
          const rres = await ctx.executePrivileged(privileged.readRiskTransferState, {});
          if (rres.found && rres.content) {
            riskTransfers = parseRiskTransfers(rres.content);
            riskDoc = parseRiskTransferDoc(rres.content);
          }
        } catch {
          /* state file unreadable → no suffixes */
        }
        if (held.size > 0 && zonesFile) {
          for (const ticker of held) {
            const snap = byTicker.get(ticker);
            if (!snap) continue;
            const raw = await loadRawPayload(ctx, ticker);
            if (!raw) continue;
            const strip = buildDecisionStrip(buildZonesTrendlinesPayload(ticker, raw.points, zonesFile), snap);
            if (strip) {
              strip.transfer = riskTransfers.get(ticker) ?? null;
              decisionStrips[ticker] = strip;
            }
          }
        }
        // Rotation donut: same fresh reads (holdings positions,
        // zones file, risk-transfer doc) + the board's snapshots and
        // the #72 track stance. Scoped to the INDIVIDUAL account
        // (Ani, 2026-12-07): positions are the per-account Individual
        // share counts, so IRE (Roth / Rollover only) is excluded
        // outright and IREN counts at 8,405 sh, not 8,514. Null when
        // any in-scope position is unpriceable — the visual hides
        // rather than show wrong weights. A missing risk-transfer
        // file leaves riskDoc null: the donut still renders, with
        // no brake and no arrows.
        rotation = buildRotation({
          positions: holdingsPositions.individual,
          cash: holdingsPositions.cash,
          byTicker,
          zonesFile,
          riskDoc,
          track: strategyTrack,
        });
        // Status pill: composed from the risk-transfer doc just read
        // plus the VWAP hook's own state file (its recorded fire
        // times) — the alert system's own state, read on this same
        // per-serve path so the pill rides the board's 90-second
        // poll. An unreadable hook state simply removes the VWAP
        // state; no extension is ever computed here.
        let vwapState: { date: string; fireTimes: string[] } | null = null;
        try {
          const vres = await ctx.executePrivileged(privileged.readVwapHookState, {});
          if (vres.found && vres.content) vwapState = parseVwapHookState(vres.content);
        } catch {
          /* hook state unreadable → no VWAP pill state, never invented */
        }
        // Brake override (see buildStatusPill): the state file is
        // older than the newest completed session the zones file
        // carries, no transfer is armed in it, and that session's
        // verified QQQ close sits below QQQ's 200-day — the brake is
        // ON at that close by the mechanism's own rule, so the pill
        // serves it as of that session rather than the file's date.
        const qqqZoneEntry = zonesFile?.tickers.get("QQQ") ?? null;
        const brakeOverride =
          riskDoc != null &&
          riskDoc.transfers.length === 0 &&
          qqqZoneEntry != null &&
          (riskDoc.asOf == null || riskDoc.asOf < qqqZoneEntry.as_of) &&
          qqq?.sma200 != null &&
          qqqZoneEntry.last_close < qqq.sma200
            ? { asOf: qqqZoneEntry.as_of }
            : null;
        statusPill = buildStatusPill(riskDoc, vwapState, brakeOverride);
        // Action queue: composed from the SAME reads as the pill and
        // the strips above (risk-transfer doc, decision strips, VWAP
        // hook state) plus the two remaining alert-state files —
        // the destination hook's state and the company-verified
        // earnings dates. Each unreadable file removes only its own
        // row type, silently.
        let destinationFires: string[] = [];
        try {
          const dres = await ctx.executePrivileged(privileged.readDestinationHookState, {});
          if (dres.found && dres.content) destinationFires = parseDestinationFires(dres.content, riskDoc?.asOf ?? null);
        } catch {
          /* hook state unreadable → no destination rows */
        }
        let verifiedEarnings = new Map<string, string[]>();
        let verifiedFull: VerifiedEarning[] = [];
        try {
          const eres = await ctx.executePrivileged(privileged.readEarningsVerified, {});
          if (eres.found && eres.content) {
            verifiedEarnings = parseVerifiedEarnings(eres.content);
            verifiedFull = parseVerifiedEarningsFull(eres.content);
          }
        } catch {
          /* verified-dates file unreadable → no earnings-eve rows */
        }
        // Catalysts timeline (2026-12-09 audit): built per serve
        // from the SAME verified-earnings read above plus the macro
        // calendar file — future, verified entries only, sorted
        // soonest-first. An unreadable calendar leaves the verified
        // earnings standing alone; nothing is ever invented.
        let macroCal = { fomc: [] as string[], cpi: [] as string[], jobs: [] as string[], ppi: [] as string[] };
        try {
          const cres = await ctx.executePrivileged(privileged.readCatalystCalendar, {});
          if (cres.found && cres.content) macroCal = parseCatalystCalendar(cres.content);
        } catch {
          /* calendar unreadable → earnings-only timeline */
        }
        catalystTimeline = buildCatalystTimeline(verifiedFull, macroCal);
        actionQueue = buildActionQueue({
          decisionStrips,
          riskDoc,
          vwap: vwapState,
          destinationFires,
          verifiedEarnings,
          held,
          positionDetails,
          zonesFile,
        });
      }

      // The mood line and the main-board IREN scenarios are REMOVED
      // (2026-12-09): the mood duplicated the status pill + guard +
      // QQQ strip; the scenarios live in the ticker detail now. The
      // guard below still reads VIXY / QQQ's 200-day from the same
      // snapshots.
      const vixy = byTicker.get("VIXY");
      const qqq200 = qqq?.sma200 ?? null;

      // Live catalyst guard for the whole board. Guard events are
      // elections / major policy ONLY (scope "all") inside their
      // 5-trading-day window; FOMC rows are context (scope "context")
      // since the 2026-12-02 test #89 verdict and never arm it. The
      // vol-spike and QQQ-below-200-day conditions are STRONG
      // downgrades, not the catalyst guard — eventActive keeps the
      // two apart so the board never labels a regime downgrade as a
      // catalyst guard (it did until 2026-12-02: QQQ below its
      // 200-day alone produced the "catalyst guard on" banner).
      const guardReasons: string[] = [];
      let guardEventActive = false;
      for (const m of majorRows) {
        if (!isGuardEvent(m)) continue;
        if (guardWindowArmed(m.eventDate, m.endDate ?? m.eventDate)) {
          guardEventActive = true;
          guardReasons.push(`${m.label} — guard open, entries Wait`);
        }
      }
      if ((vixy?.changePercent ?? 0) >= 5) guardReasons.push(`Vol spiking (VIXY ${fmt(vixy?.changePercent, 1)}%)`);
      if (qqq200 != null && qqq?.price != null && qqq.price < qqq200) guardReasons.push(`QQQ below 200-day (${fmt(qqq200)}) — STRONG → WEAK / Wait`);
      const guard = { active: guardReasons.length > 0, eventActive: guardEventActive, reasons: guardReasons };

      // Earnings payload: DB rows plus every name in grades.json
      // guard_state.name_blocks (per-name own-earnings guard). CPI /
      // jobs / PPI are context-only in that file (they appear only in
      // also_in_window as context lines, never in name_blocks) and are
      // therefore never added here.
      const earningsMap = new Map<string, { ticker: string; eventDate: string; label: string | null; daysAway: number }>();
      for (const e of earnRows) {
        const row = { ticker: e.ticker, eventDate: e.eventDate, label: e.label, daysAway: daysUntil(e.eventDate) };
        // Strictly future (2026-12-09 fix): the old >= -1 window
        // served yesterday's and today's already-reported prints
        // (AVGO, Dec 9 AMC) as upcoming earnings.
        if (row.daysAway > 0) earningsMap.set(`${row.ticker}|${row.eventDate}`, row);
      }
      if (grades?.nameBlocks) {
        for (const [ticker, blocks] of Object.entries(grades.nameBlocks)) {
          for (const b of blocks) {
            if (daysUntil(b.earningsDate) <= 0) continue;
            const key = `${ticker}|${b.earningsDate}`;
            const snapName = byTicker.get(ticker)?.name ?? null;
            const label = `${shortCompanyName(snapName, ticker)} earnings — ${fmtDateShort(b.earningsDate)}`;
            earningsMap.set(key, { ticker, eventDate: b.earningsDate, label, daysAway: daysUntil(b.earningsDate) });
          }
        }
      }
      const mergedEarnings = [...earningsMap.values()].sort((a, b) => a.daysAway - b.daysAway);

      // Today strip — composed from the payloads above, each line
      // present only when its data exists. Desk changes only; the
      // local grading engine contributes nothing to this panel.
      let regimeLine: string | null = null;
      if (strategyTrack?.lastRegime) {
        // The track records its risk-off state as "INDEX" (w = 0,
        // 100% QQQ — the strategy panel's own rule line); the Today
        // strip uses the plain RISK-OFF / RISK-ON wording.
        if (strategyTrack.lastRegime === "RISK-OFF" || strategyTrack.lastRegime === "INDEX")
          regimeLine = "#72 regime: RISK-OFF · 100% QQQ";
        else if (strategyTrack.lastRegime === "RISK-ON")
          regimeLine = strategyTrack.lastW != null ? `#72 regime: RISK-ON · w ${fmt(strategyTrack.lastW)} basket` : "#72 regime: RISK-ON";
        else regimeLine = `#72 regime: ${strategyTrack.lastRegime}`;
      }
      const irenSettings = settings.find((s) => s.ticker === "IREN");
      let positionLine: string | null = null;
      let positionShares: string | null = null;
      if (irenSettings) {
        const parts: string[] = [];
        if (irenSettings.shares != null) {
          positionShares = `IREN ${irenSettings.shares.toLocaleString("en-US", { maximumFractionDigits: 2 })} sh`;
          parts.push(positionShares);
        }
        const note = irenSettings.note?.trim() ? irenSettings.note.trim() : null;
        if (note != null && (irenSettings.noteUntil == null || todayET() <= irenSettings.noteUntil)) parts.push(note);
        if (parts.length > 0) positionLine = parts.join(" · ");
      }
      const today: z.infer<typeof todaySchema> = {
        deskChanges: desk?.latestChanges ?? [],
        // Rule-change annotation for the current Desk snapshot's
        // date (see RULE_CHANGE_ANNOTATIONS) — keyed on deskAsOf so
        // the crossings ride along exactly while the board serves
        // the snapshot they happened in, and drop away with the
        // next one, like the change set itself.
        ruleChanges: RULE_CHANGE_ANNOTATIONS.filter((a) => desk?.deskAsOf != null && a.date === desk.deskAsOf).flatMap((a) =>
          a.changes.map((c) => ({ ...c, note: a.note })),
        ),
        regimeLine,
        positionLine,
        positionShares,
      };

      // Buy candidates — Desk A / A+ only (see buyCandidateSchema).
      // Triggers come from each name's own stored bars via the same
      // zones/trendlines + calculated-levels code the chart uses.
      // Excluded: only IREN and QQQ, the two names with their own
      // dedicated rows in the action panel (the position row and the
      // regime-gate row). Other held names with a settings row (SNDK,
      // held since the Nov 2026 rotation staging) stay listed — the
      // candidate row is the board's "add more?" surface for them,
      // and they have no dedicated row to duplicate.
      const regimeOn = strategyTrack?.lastRegime === "RISK-ON";
      const panelRowTickers = new Set(["IREN", "QQQ"]);
      const aNames = desk
        ? Object.entries(desk.grades)
            .filter(([, g]) => g === "A" || g === "A+")
            .map(([ticker, grade]) => ({ ticker, grade }))
            .filter((c) => !panelRowTickers.has(c.ticker))
        : [];
      const buyCandidates: z.infer<typeof buyCandidateSchema>[] = (
        await Promise.all(
          aNames.map(async (c): Promise<z.infer<typeof buyCandidateSchema> | null> => {
            const snap = byTicker.get(c.ticker);
            if (!snap || snap.price == null) return null;
            const raw = await loadRawPayload(ctx, c.ticker);
            const points = raw?.points ?? [];
            if (points.length === 0) return null;
            const zt = computeZonesTrendlines(points);
            const lastBar = points[points.length - 1]!;
            const lastClose = lastBar.close ?? snap.price;
            let triggerLabel: string | null = null;
            let triggerPrice: number | null = null;
            let confirmed = false;
            const desc = zt?.trendlines.descending ?? null;
            if (desc && zt) {
              triggerLabel = "Trendline";
              triggerPrice = Math.round(trendlineValueAtDate(desc, zt.asOf) * 100) / 100;
              // `broken` = a daily close above the line after its
              // second anchor — the trigger confirmed on a close.
              confirmed = desc.broken;
            } else {
              const pivot = calculatedLevels(snap, points).find((l) => l.kind === "pivot")?.price ?? null;
              if (pivot != null) {
                triggerLabel = "Pivot";
                triggerPrice = pivot;
                confirmed = lastClose >= pivot;
              }
            }
            if (triggerLabel == null || triggerPrice == null) return null;
            const blockers: string[] = [];
            if (!confirmed) blockers.push(`needs close >$${fmt(triggerPrice)}`);
            if (!regimeOn) blockers.push("#72 regime off");
            if (guard.eventActive) blockers.push("catalyst guard on");
            else if (guard.active) blockers.push("STRONG downgraded — QQQ/vol");
            // Earnings are NEVER a blocker (Ani's rule, 2026-11-11:
            // earnings are context only — they stay in the earnings
            // strip and the detail view's earnings block, and never
            // fail a Buy condition or appear in this list).
            return {
              ticker: c.ticker,
              grade: c.grade,
              price: snap.price,
              changePercent: snap.changePercent,
              triggerLabel,
              triggerPrice,
              distPct: Math.round(((triggerPrice - snap.price) / snap.price) * 1000) / 10,
              confirmed,
              belowTrigger: confirmed && snap.price < triggerPrice,
              state: blockers.length === 0 ? "buy" : "waiting",
              blockers,
            };
          }),
        )
      )
        .filter((c): c is z.infer<typeof buyCandidateSchema> => c != null)
        .sort(
          (a, b) =>
            (a.state === "buy" ? 0 : 1) - (b.state === "buy" ? 0 : 1) ||
            (a.confirmed ? 0 : 1) - (b.confirmed ? 0 : 1) ||
            a.distPct - b.distPct,
        );

      const lastLog = logRows[logRows.length - 1];
      return {
        snapshots: snaps.sort((a, b) => a.tier - b.tier || b.score - a.score),
        catalysts: catRows.map((c) => ({ topic: c.topic, title: c.title, source: c.source, url: c.url, publishedAt: c.publishedAt })),
        settings,
        earnings: mergedEarnings,
        catalystTimeline,
        refreshedAt: lastLog ? lastLog.at.toISOString() : null,
        guard,
        // Upcoming only (2026-12-09 fix): the old >= -7 window kept
        // a decided event (the Dec 9 FOMC) in the served catalyst
        // payload for a week after it passed. Strictly future, the
        // same rule as the timeline and the detail's next catalyst.
        majorEvents: majorRows
          .map((m) => ({ eventDate: m.eventDate, endDate: m.endDate, label: m.label, daysAway: daysUntil(m.eventDate), guardEvent: isGuardEvent(m) }))
          .filter((m) => m.daysAway > 0)
          .sort((a, b) => a.daysAway - b.daysAway),
        grades,
        strategyTrack,
        hybrid33Track,
        c5v3Track,
        desk,
        today,
        buyCandidates,
        decisionStrips,
        rotation,
        statusPill,
        actionQueue,
        ireShares,
        peerGroups: buildPeerGroups(snaps),
        sourcesCheckedAt,
      };
    },
  }),

  getTickerDetail: defineAction({
    description: "Returns one ticker's chart payload for the live strategy only: daily candles (~1 year) with per-bar 9/21/50 EMAs, weekly candles (for tickers with grade markers the real weekly bars back to Nov 2021 so the earliest grade markers render; every ticker's weekly bars also carry the 200-period weekly EMA — computed over the deep weekly history back to Jan 2021, lazily fetched and persisted for any ticker whose stored weekly series is under 200 bars, and null on every bar when fewer than 200 weekly bars exist, so no partial line is ever drawn; the EMA200 value is chart-line only and never appears as text), monthly candles (real 1mo bars back to Jan 2021, lazily backfilled and persisted on first open — the one series where every grade marker resolves, since daily history is capped at ~260 bars), its levels (for IREN/QQQ: the user's saved zones / dated extremes / cost basis merged with rolling calculated pivots and the rolling 200-day SMA, recomputed fresh on every serve; calculated from its own data otherwise — a saved level may be a zone carrying priceHi, its high edge, with price as the low edge / decision trigger), the daily grade markers for this ticker (Buy/Hold/Sell session actions from grade_markers_daily.json, each resolved to its daily, weekly and monthly bar date — markers position BY DATE at the bar's own close, the file price is Adj Close reference only), the grade reset state (last/next reset, secondary — grading itself is daily), the live catalyst-guard state, and the NEXT if-then actionable box (its support/resistance rungs taken from the zones file's zones when the file carries the name — support zones at their low edge, resistance zones at their high edge — so the box can never contradict the decision strip over a superseded saved level; the pivot, break-even and reference rungs still come from the merged saved/rolling levels). Markers merge two read-only sources: the daily sleeve's actual trades from grade_markers_daily.json (Buy/Hold/Sell, the anchor, unchanged) and the Desk grade-transition markers derived server-side from the Desk tracker snapshot history — exactly one neutral GradeChange marker per recorded Desk grade change for the name, dated by that snapshot's captured_at date, priced at that session's close from the bar series, carrying the NEW Desk grade letter as its label and the neutral reason 'Desk grade changed to <letter> — Desk snapshot <date>'; there is no Desk history before the 2026-11-11 baseline, so a name with no recorded Desk change carries no grade markers, and nothing is ever backfilled from the local grading files. Desk markers are never emitted as Buy/Sell/Trim and carry no trade-action framing. The superseded 9/21 reclaim system (signal arrows, backtests, strategy panel) was removed entirely. The payload also carries zonesTrendlines: the ticker's support/resistance zones and trendlines read VERBATIM from the live system's zones_trendlines.json on every serve (daily zones from full history, weekly/monthly zones from those timeframes' own bars, trendlines with active/broken status, plus the file's weekly-trend read) — the same zones the watchlist alerts and daily notes use, with the file's own ranges and touch counts; a name the file does not carry falls back to zones computed from its stored bars and the payload's source field says 'computed'. The payload also carries the file's per-ticker recorded sell targets (Ani-recorded only — IREN's $21 first sell target; empty for every other name, never derived from market data), which the chart draws as labelled target lines. It also carries decisionStrip for held names (the ticker keys of hidden_files/current-holdings.json, read fresh on every serve): the live decision layer computed per serve from the same live price the chart's live line shows (live regular price, or the live extended session's trade, or the last regular close when no session is live — always with its session and the print's own time) and the zones file's zones / ATR14, implementing files/trim_context.py's ATR gate with Ani's decision-label discipline on top — the operative support and strength zones around the live price, distance to support in $ / % / ATR units, touch-count quality (1 touch fragile, 3+ established), the WAIT / TRIM INTO STRENGTH / TRIM ON CONFIRMED CLOSE classification (TRIM ON CONFIRMED CLOSE only ever off a completed regular-session close below the support zone — the zones payload's lastClose is a completed bar's close by construction, never an in-progress bar or an intraday / extended-hours print; TRIM INTO STRENGTH only when the price has actually entered the strength zone, never on proximity alone), and the ATR-scaled 1-day expected range; null for names not held or not carried by the zones file. For IREN it also carries ireShares — IRE's share count from current-holdings.json — for the folded 'IRE 45,600 sh' tag on IREN's position line (IRE itself is not a served ticker: it has no snapshot, so its detail request returns found:false exactly like any non-served ticker). It also carries nextCatalyst: the name's next earnings or the next major market event (whichever is first) with its distance in trading days. It also carries the name's Desk grade (every name the daily computation grades; the tracker's names from its snapshot history, the rest completed from the same daily snapshot) with the Desk plan date, its most recent Desk grade change, and its grade tenure (the date the current grade began within tracked history and its whole-day span to the latest capture; null when tenure cannot be computed), read verbatim from the tracker files — null for ungraded names or when no Desk snapshot exists. It also carries the analyst breakdown for names the daily grades run carries: the run's grade and soft-veto cap plus one plain-language reason sentence per analyst — four analysts since the 2026-12-10 test #101 adoption removed the technical analyst from the live grade (fundamental = the last reported quarter's figures from the tone layer's release record; value = EV / fwd sales against the peer bars' own average; rotation = the trailing 1-month return against its peer basket's median; sentiment = the DeepSeek tone reader's own summary of the last scored earnings release, read from tone_layer_deepseek on this serve) — no vote codes and no conviction number are served for the strip.",
    request: z.object({ ticker: z.string().min(1).max(10) }),
    privileged: [privileged.readGradesSnapshot, privileged.readGradeMarkers, privileged.readGradeActionsHistory, privileged.readDeskTracking, privileged.readEarningsDates, privileged.readZonesTrendlines, privileged.readCurrentHoldings, privileged.readScenarioLog, privileged.readToneRelease],
    response: z.object({
      found: z.boolean(),
      snapshot: snapshotSchema.nullable(),
      bars: z.array(detailBarSchema),
      weeklyBars: z.array(detailBarSchema),
      monthlyBars: z.array(detailBarSchema),
      zonesTrendlines: zonesTrendlinesSchema.nullable(),
      // Live decision strip for HELD names (the ticker keys of
      // hidden_files/current-holdings.json): computed per serve from
      // the same live price the chart's live line shows and the
      // zones file's zones / ATR14, implementing
      // files/trim_context.py — operative support / strength zones,
      // distance to support in $ / % / ATR, touch-count quality, the
      // WAIT / TRIM INTO STRENGTH / TRIM ON CONFIRMED CLOSE
      // classification (the last only ever off a regular-session
      // close below the support zone, never off a live print), and
      // the ATR-scaled 1-day expected range. Null for names not
      // held or not carried by the zones file.
      decisionStrip: decisionStripSchema.nullable(),
      // IRE's share count (current-holdings.json position_details),
      // served ONLY on IREN's detail: IRE is a leveraged product
      // derived from IREN and has no detail view of its own (it is
      // not a served ticker — it has no snapshot, so a request for
      // it returns found:false exactly like any non-served ticker);
      // IREN's position line carries it as the tag "IRE 45,600 sh".
      // Null for every other ticker and when no IRE position exists.
      ireShares: z.number().nullable(),
      // The next dated catalyst for this name — its own next earnings
      // or the next major market event, whichever lands first — with
      // its distance in TRADING days, so the chart can show the
      // decision deadline (2026-12-06 timing pass). Null when neither
      // source carries a future date.
      nextCatalyst: z.object({ label: z.string(), date: z.string(), tradingDays: z.number() }).nullable(),
      levels: z.array(levelSchema),
      levelsSource: z.string(),
      actionable: actionableSchema.nullable(),
      settings: settingsSchema.nullable(),
      liveGuard: z.string().nullable(),
      liveDowngrade: z.string().nullable(),
      earningsBlock: z.string().nullable(),
      gradeMarkers: z.array(
        gradeMarkerSchema.extend({
          barDate: z.string().nullable(),
          weekBarDate: z.string().nullable(),
          monthBarDate: z.string().nullable(),
          origin: z.enum(["sleeve", "desk"]),
          grade: z.string().nullable(),
          conviction: z.number().nullable(),
          gradeLabel: z.string().nullable(),
        }),
      ),
      gradeState: z.object({ lastReset: z.string().nullable(), nextReset: z.string().nullable() }).nullable(),
      // This name's sector (peer group) with the sector median
      // multiples and every peer's multiples — the sector read for the
      // valuation section. Null for ETFs / ungrouped names.
      valuationPeerGroup: peerGroupSchema.nullable(),
      // The key levels drawn on the chart — derived from the SAME
      // `levels` rows the NEXT box and the levels list use (see
      // buildChartLevels), so chart and text never disagree. Every
      // name with bars carries at least its calculated pivot / R1 /
      // S1, so coverage is the whole book, not a subset.
      chartLevels: z.array(levelSchema),
      // DeepMatter Desk grade for this name (tracked names only): the
      // current Desk grade, the Desk plan date, and the name's most
      // recent Desk grade change from the tracker snapshot history
      // (null when no change is on record). Null entirely when the
      // name is untracked or no Desk snapshot has ever been stored.
      desk: z
        .object({
          grade: z.string(),
          deskAsOf: z.string().nullable(),
          change: deskChangeSchema.nullable(),
          // Grade tenure for this name: the ET date the current grade
          // began (within tracked history) and its whole-day span to
          // the Desk doc's capture date. Both null when tenure cannot
          // be computed — the client then shows the grade alone.
          gradeSince: z.string().nullable(),
          tenureDays: z.number().nullable(),
        })
        .nullable(),
      // The daily run's analyst breakdown for this name (grades.json
      // daily_grades via the cached grades snapshot): the run's
      // grade, the soft-veto cap and the snapshot's tone-stale flag,
      // plus ONE plain-language reason sentence per analyst
      // (composed server-side from served facts — see the analyst
      // reasons block; the strip shows no vote codes and no
      // conviction number). Null when the daily run does not carry
      // the name. Additive to the Desk grade — never a second
      // grade display.
      analyst: z
        .object({
          grade: z.string(),
          vetoCap: z.string().nullable(),
          toneStale: z.boolean(),
          reasons: analystReasonsSchema,
        })
        .nullable(),
      // Scenario simulation — present only for a current Individual-
      // account share holding (live holdings gate, see
      // scenarioSimSchema); null for every other name.
      scenarioSim: scenarioSimSchema.nullable(),
    }),
    async handler(ctx, args) {
      await ensureSeeds(ctx);
      const ticker = args.ticker.toUpperCase();
      // Grade markers: serve the stored doc; pull it once on first use
      // when nothing is stored yet (same pattern as the grades snapshot).
      let markerDoc = await loadGradeMarkers(ctx);
      if (!markerDoc) {
        await syncGradeMarkers(ctx);
        markerDoc = await loadGradeMarkers(ctx);
      }
      // Per-name grade-action history: same lazy first-load pattern.
      let historyDoc = await loadGradeActionsHistory(ctx);
      if (!historyDoc) {
        await syncGradeActionsHistory(ctx);
        historyDoc = await loadGradeActionsHistory(ctx);
      }
      // Transition repair: stored docs written before the daily wiring
      // hold the RESET-era files (52 reset entries per name vs 1,031
      // daily sessions). Detect that shape and re-read the daily files
      // once — the markers doc is written and synced together with the
      // history, so a reset-era history means reset-era markers too.
      if (historyDoc) {
        const sampleLen = Object.values(historyDoc.actionsByTicker)[0]?.length ?? 0;
        if (sampleLen > 0 && sampleLen <= 100) {
          await syncGradeActionsHistory(ctx);
          await syncGradeMarkers(ctx);
          historyDoc = (await loadGradeActionsHistory(ctx)) ?? historyDoc;
          markerDoc = (await loadGradeMarkers(ctx)) ?? markerDoc;
        }
      }
      // Freshness rule (2026-11-12): the markers + history files are
      // regenerated by the 07:39 / 19:39 grades jobs — a stored copy
      // over 3 minutes old is re-read so the chart's sleeve markers
      // and session enrichment follow the current files, not the last
      // full refresh's.
      {
        const db = ctx.db<typeof schema>();
        const [markerRows, historyRows] = await Promise.all([
          db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id)),
          db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id)),
        ]);
        const lastMarker = markerRows[markerRows.length - 1];
        const lastHistory = historyRows[historyRows.length - 1];
        const markerStale = !lastMarker || Date.now() - lastMarker.fetchedAt.getTime() > SOURCE_SYNC_MAX_AGE_MS;
        const historyStale = !lastHistory || Date.now() - lastHistory.fetchedAt.getTime() > SOURCE_SYNC_MAX_AGE_MS;
        if (markerStale || historyStale) {
          if (markerStale) await syncGradeMarkers(ctx);
          if (historyStale) await syncGradeActionsHistory(ctx);
          markerDoc = (await loadGradeMarkers(ctx)) ?? markerDoc;
          historyDoc = (await loadGradeActionsHistory(ctx)) ?? historyDoc;
        }
      }
      let gradesSnap = await loadGrades(ctx);
      if (!gradesSnap) {
        await syncGradesSnapshot(ctx);
        gradesSnap = await loadGrades(ctx);
      } else if (!gradesSnap.nameBlocks || Object.keys(gradesSnap.nameBlocks).length === 0) {
        await syncGradesSnapshot(ctx);
        const refreshed = await loadGrades(ctx);
        if (refreshed && Object.keys(refreshed.nameBlocks ?? {}).length > 0) gradesSnap = refreshed;
      }
      // Stored snapshot predates the daily_grades stances wiring
      // (2026-12-09) — re-read grades.json once so the analyst strip
      // has its stances / veto_cap.
      if (gradesSnap && gradesSnap.dailyGrades.length === 0) {
        await syncGradesSnapshot(ctx);
        const refreshed = await loadGrades(ctx);
        if (refreshed && refreshed.dailyGrades.length > 0) gradesSnap = refreshed;
      }
      const gradeState =
        gradesSnap || markerDoc
          ? { lastReset: gradesSnap?.lastReset ?? markerDoc?.lastReset ?? null, nextReset: gradesSnap?.nextReset ?? null }
          : null;
      // Desk doc: same lazy first-load pattern as the grades snapshot,
      // plus a one-time re-read when the stored doc predates the
      // transitions field the Desk chart markers derive from, plus the
      // freshness rule — a stored copy over 3 minutes old is re-read
      // from the tracker files so an open chart never shows a Desk
      // grade (or misses a Desk transition marker) the source has
      // already superseded.
      let deskDoc = await loadDesk(ctx);
      if (!deskDoc || deskDoc.transitions === undefined || deskDoc.gradeSince === undefined) {
        await syncDeskSnapshot(ctx);
        deskDoc = (await loadDesk(ctx)) ?? deskDoc;
      } else {
        const db = ctx.db<typeof schema>();
        const deskRows = await db.select().from(schema.deskSnapshots).orderBy(asc(schema.deskSnapshots.id));
        const lastDesk = deskRows[deskRows.length - 1];
        if (lastDesk && Date.now() - lastDesk.fetchedAt.getTime() > SOURCE_SYNC_MAX_AGE_MS) {
          await syncDeskSnapshot(ctx);
          deskDoc = (await loadDesk(ctx)) ?? deskDoc;
        }
      }
      const deskGrade = deskDoc?.grades[ticker] ?? null;
      const deskSince = deskDoc?.gradeSince?.[ticker] ?? null;
      const deskTenureDays =
        deskDoc?.capturedAt && deskSince
          ? Math.round((Date.parse(deskDoc.capturedAt.slice(0, 10)) - Date.parse(deskSince)) / 86400000)
          : null;
      const desk =
        deskDoc && deskGrade != null
          ? {
              grade: deskGrade,
              deskAsOf: deskDoc.deskAsOf,
              change: deskDoc.lastChanges[ticker] ?? null,
              gradeSince: deskSince,
              tenureDays: deskTenureDays != null && deskTenureDays >= 0 ? deskTenureDays : null,
            }
          : null;
      const raw = await loadRawPayload(ctx, ticker);
      if (!raw) {
        return {
          found: false,
          snapshot: null,
          bars: [],
          weeklyBars: [],
          monthlyBars: [],
          zonesTrendlines: null,
          decisionStrip: null,
          ireShares: null,
          nextCatalyst: null,
          levels: [],
          levelsSource: "none",
          actionable: null,
          settings: null,
          liveGuard: null,
          liveDowngrade: null,
          earningsBlock: null,
          gradeMarkers: [],
          gradeState,
          desk,
          valuationPeerGroup: null,
          chartLevels: [],
          analyst: null,
          scenarioSim: null,
        };
      }
      const { points } = raw;
      let snap = raw.snap;
      // Valuation backfill: a snapshot stored before the valuation
      // wiring (or one whose refresh hit a Yahoo outage) carries no
      // multiples — fetch this name's set on first open and persist
      // it into the stored payload, the same lazy pattern as the
      // weekly / monthly bar backfills below.
      if (snap.valuationAsOf == null) {
        try {
          const valMap = await fetchYahooValuations([ticker]);
          const v = valMap.get(ticker);
          if (v) {
            const backfillAt = new Date().toISOString();
            snap = applyLiveValuation({ ...snap, ...v, valuationAsOf: backfillAt, valuationLiveAt: backfillAt });
            try {
              const dbv = ctx.db<typeof schema>();
              const rowsV = await dbv.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
              const rowV = rowsV[0];
              if (rowV) {
                const payloadObj = JSON.parse(rowV.payload) as Record<string, unknown>;
                Object.assign(payloadObj, v, { valuationAsOf: backfillAt, valuationLiveAt: backfillAt });
                await dbv
                  .update(schema.snapshots)
                  .set({ payload: JSON.stringify(payloadObj) })
                  .where(eq(schema.snapshots.ticker, ticker));
              }
            } catch {
              /* persistence is best-effort; this response already has the multiples */
            }
          }
        } catch {
          /* valuation is a bonus layer; the detail view carries on without it */
        }
      }
      const settings = (await loadSettings(ctx)).find((s) => s.ticker === ticker) ?? null;
      const userLevels = settings?.levels ?? [];
      const levels = userLevels.length > 0 ? mergeRollingLevels(userLevels, snap, points) : calculatedLevels(snap, points);
      const levelsSource = userLevels.length > 0 ? "Your saved levels + rolling calculated pivots" : "Calculated from its own recent price data";

      const closes = points.map((p) => p.close ?? 0);
      const e9 = emaSeries(closes, 9);
      const e21 = emaSeries(closes, 21);
      const e50 = emaSeries(closes, 50);
      const bars = points.map((p, i) => ({
        date: p.date,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
        volume: p.volume,
        ema9: e9[i] ?? null,
        ema21: e21[i] ?? null,
        ema50: e50[i] ?? null,
        ema200: null,
      }));
      // Zones + trendlines for the chart: read VERBATIM from the live
      // system's zones_trendlines.json (Ani's level-provenance rule —
      // zone values come fresh from that file, and its full-history
      // ranges / touch counts cannot be reproduced from this
      // dashboard's ~260 stored bars). Read on every serve so the
      // chart can never carry a stale copy; a name the file does not
      // carry falls back to the locally computed nearest zones and
      // the payload's source field says so.
      let zonesFile: { generatedAt: string | null; tickers: Map<string, ZonesFileEntry> } | null = null;
      try {
        const zres = await ctx.executePrivileged(privileged.readZonesTrendlines, {});
        if (zres.found && zres.content) zonesFile = parseZonesFile(zres.content);
      } catch {
        /* zones file unreadable → computed fallback below */
      }
      const zonesTrendlines = buildZonesTrendlinesPayload(ticker, points, zonesFile);
      const db = ctx.db<typeof schema>();
      const qqqRaw = await loadRawPayload(ctx, "QQQ");
      // Catalyst guard inputs: major events (all tickers) + this
      // ticker's earnings, for the live guard state below.
      const [majorRows, earnRows] = await Promise.all([db.select().from(schema.majorEvents), db.select().from(schema.earnings)]);

      // Catalyst guard (today) — elections / major policy ONLY
      // (scope "all" rows inside their 5-trading-day window; Ani's
      // guard definition, amended 2026-11-11: earnings are NOT part
      // of it; amended 2026-12-02 per test #89: FOMC is context only
      // and never arms it — its rows are scope "context"). The
      // STRONG-downgrade conditions (vol spike, QQQ < 200-day) ride
      // in their own field and are never presented as arming this
      // guard. Earnings live in their own field below and are never
      // presented as arming this guard either.
      const eventReasons: string[] = [];
      for (const m of majorRows) {
        if (!isGuardEvent(m)) continue;
        if (guardWindowArmed(m.eventDate, m.endDate ?? m.eventDate)) eventReasons.push(m.label);
      }
      const liveGuard = eventReasons.length ? eventReasons.join(" · ") : null;
      const downgradeReasons: string[] = [];
      const vixyRaw = await loadRawPayload(ctx, "VIXY");
      if ((vixyRaw?.snap.changePercent ?? 0) >= 5) downgradeReasons.push(`vol spiking (VIXY ${fmt(vixyRaw!.snap.changePercent, 1)}%)`);
      const qqq200 = qqqRaw?.snap.sma200 ?? null;
      if (qqq200 != null && qqqRaw?.snap.price != null && qqqRaw.snap.price < qqq200) downgradeReasons.push(`QQQ below 200-day (${fmt(qqq200)})`);
      const liveDowngrade = downgradeReasons.length ? downgradeReasons.join(" · ") : null;

      // Own-earnings block — the name's earnings window, shown as its
      // own line, never as part of the catalyst guard.
      // Strictly future (2026-12-09 fix): a block whose earnings date
      // is today or past never renders its dated line — the Dec 9
      // AVGO block (print that evening, window still open) bannered
      // the decided date as if upcoming. The entry blocking itself
      // is unaffected: it lives in the grades guard state the buy
      // panel reads, not in this display line.
      const ownBlocks = (gradesSnap?.nameBlocks?.[ticker] ?? []).filter((b) => b.earningsDate > todayET());
      const earningsParts: string[] = [];
      if (ownBlocks.length > 0) {
        earningsParts.push(ownEarningsGuardText(ownBlocks));
      } else {
        for (const e of earnRows) {
          if (e.ticker !== ticker) continue;
          const d = daysUntil(e.eventDate);
          // Strictly future (2026-12-09 fix): d >= 0 bannered
          // "Earnings — Wed Dec 9, 2026" on AVGO's detail the
          // evening after its AMC print.
          if (d >= 1 && d <= 5) earningsParts.push(e.label ?? `in ${d}d · entries WAIT`);
        }
      }
      const earningsBlock = earningsParts.length ? earningsParts.join(" · ") : null;

      // Next dated catalyst (timing pass, 2026-12-06): this name's own
      // next earnings vs the next major market event, whichever lands
      // first, with the distance in trading days — the chart's stamp
      // shows the decision deadline. Dates only from the stored
      // earnings / major-events rows; nothing is estimated.
      // STRICTLY future (2026-12-09 fix): an event dated TODAY is
      // never the "next" catalyst — the same rule buildCatalystTimeline
      // applies on the board. The old `date < today` test kept the
      // Dec 9 FOMC (decided 14:00 ET that day) stamped as the next
      // catalyst, "today", on every ticker's detail into the evening
      // after it had already happened.
      let nextCatalyst: { label: string; date: string; tradingDays: number } | null = null;
      {
        const today = todayET();
        const consider = (label: string, date: string) => {
          if (date <= today) return;
          if (!nextCatalyst || date < nextCatalyst.date) nextCatalyst = { label, date, tradingDays: tradingDaysUntil(date) };
        };
        for (const e of earnRows) if (e.ticker === ticker) consider(`${ticker} earnings`, e.eventDate);
        for (const m of majorRows) consider(m.label, m.eventDate);
      }

      // The NEXT box's support / resistance rungs come from the
      // zones file when it carries the name (2026-12-08 audit
      // follow-through, found opening the detail views the earlier
      // audit never reached): the saved settings levels are a frozen
      // snapshot — IREN's saved "support zone" $14.95–$16.09 is the
      // file's overhead RESISTANCE zone now, so the box headlined
      // "below support 14.95 · under all support" on the same view
      // whose decision strip read WAIT inside the file's
      // [13.07–14.05] support zone. Each zones-file support zone
      // contributes its LOW edge (the close-below break line; the
      // inside zone's low edge is the rung directly under the price)
      // and each resistance zone its HIGH edge (the close-above
      // confirmation line). The pivot, the cost-basis break-even and
      // the reference rungs still come from the merged levels — they
      // are not zone facts. When the file does not carry the name
      // (source "computed"), the merged levels stand as before. The
      // chart's saved-levels layer itself is unchanged: it is the
      // user's saved record, labelled as such.
      const actionableLevels: Level[] =
        zonesTrendlines && zonesTrendlines.source === "file"
          ? [
              ...levels.filter((l) => l.kind !== "support" && l.kind !== "resistance"),
              ...(zonesTrendlines.insideZone
                ? [{ label: `Support zone ${fmt(zonesTrendlines.insideZone.lo)}–${fmt(zonesTrendlines.insideZone.hi)} (zones file)`, price: zonesTrendlines.insideZone.lo, kind: "support" }]
                : []),
              ...zonesTrendlines.supportZones.map((z) => ({ label: `Support zone ${fmt(z.lo)}–${fmt(z.hi)} (zones file)`, price: z.lo, kind: "support" })),
              ...zonesTrendlines.resistanceZones.map((z) => ({ label: `Resistance zone ${fmt(z.lo)}–${fmt(z.hi)} (zones file)`, price: z.hi, kind: "resistance" })),
            ]
          : levels;
      // isHolding = an actual position (shares > 0): QQQ's settings
      // row carries 0 shares, and a 0-share name must not get the
      // holder's HOLD verb in its NEXT plan.
      const actionable = buildActionable(snap, actionableLevels, qqqRaw?.snap ?? null, settings?.shares != null && settings.shares > 0, liveGuard, liveDowngrade);

      // Weekly CHART bars: weekly candles aggregated from the stored
      // daily bars (~52 weeks) are the fallback; when real weekly bars
      // are stored (tickers with grade markers — 260 weeks back to Nov
      // 2021) they carry the chart, so grade markers from 2022–2025
      // have a bar to sit on — the daily provider window (260 bars from
      // 2025-10-27) can never reach them. Display EMAs are computed on
      // the chart series.
      const weeklyPoints = aggregateWeekly(points);
      // Lazy backfill: the stored wkBars only exist once a refresh has
      // run with the marker-aware code, so a detail view opened before
      // that refresh (or on an install whose refresh predates the
      // markers) would serve only the ~54 aggregated weeks and every
      // pre-window marker would resolve to no bar. When this ticker has
      // markers older than the stored weekly series reaches, fetch the
      // deep weekly bars on demand (same call refreshDashboard makes),
      // use them for this response, and persist them into the snapshot
      // payload so later loads and refreshes keep them.
      // Merged chart markers for this ticker: the sleeve's actual
      // trades (grade_markers_daily.json — the anchor, served unchanged)
      // enriched with their session grades, plus the Desk grade-
      // transition markers derived from the DeepMatter tracker
      // snapshot history (one per recorded Desk grade change for this
      // name — never backfilled from the local grading files, so a
      // name with no recorded Desk change carries no grade markers).
      // Sorted by date; resolved onto bars below.
      const sleeveMarkers = markerDoc?.markersByTicker[ticker] ?? [];
      const historyEntries = historyDoc?.actionsByTicker[ticker] ?? [];
      const mergedMarkers: ChartMarker[] = [
        ...enrichSleeveMarkers(sleeveMarkers, historyEntries),
        ...deriveDeskTransitions(deskDoc?.transitions?.[ticker] ?? [], points),
      ].sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
      let chartWkBars = raw.wkBars;
      const tickerMarkers = mergedMarkers;
      if (tickerMarkers.length > 0) {
        const earliestMarker = tickerMarkers.reduce((min, m) => (m.date < min ? m.date : min), tickerMarkers[0]!.date);
        const storedFirst = chartWkBars.length > weeklyPoints.length ? chartWkBars[0]?.date : weeklyPoints[0]?.date;
        if (storedFirst == null || earliestMarker < storedFirst) {
          try {
            const wkFull = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2021-01-01" });
            let fetched: Bar[] = (wkFull.content.instrument?.history?.points ?? [])
              .filter((p) => p.date != null && p.close != null)
              .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            if (fetched.length === 0) {
              // Fallback source for symbols the managed resolver misses.
              const y = await fetchYahoo(ticker, "1wk", "5y");
              if (y) fetched = y.points.filter((p) => p.date >= "2021-01-01");
            }
            if (fetched.length > 0 && fetched[0]!.date <= earliestMarker) {
              chartWkBars = fetched;
              try {
                const db2 = ctx.db<typeof schema>();
                const rows2 = await db2.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
                const row2 = rows2[0];
                if (row2) {
                  const payloadObj = JSON.parse(row2.payload) as Record<string, unknown>;
                  payloadObj.wkBars = fetched;
                  await db2
                    .update(schema.snapshots)
                    .set({ payload: JSON.stringify(payloadObj) })
                    .where(eq(schema.snapshots.ticker, ticker));
                }
              } catch {
                /* persistence is best-effort; this response already has the bars */
              }
            }
          } catch {
            /* deep weekly fetch is a bonus; aggregated weekly carries the view */
          }
        }
      }
      // Weekly 200 EMA history extension: the 200-period weekly EMA
      // needs at least 200 weekly bars, but real deep weekly bars are
      // stored only for tickers with grade markers — every other name's
      // weekly view falls back to the ~52 weeks aggregated from daily
      // bars, far too short. When the effective weekly series has
      // fewer than 200 bars, fetch the same deep weekly history the
      // marker path uses (back to Jan 2021), use it for this response
      // when it is longer, and persist it as wkBars so later loads and
      // refreshes keep it. Names whose whole listed history is under
      // 200 weeks simply never reach 200 bars — their ema200 stays
      // null on every bar and no line is drawn.
      {
        const effectiveWeeklyLen = chartWkBars.length > weeklyPoints.length ? chartWkBars.length : weeklyPoints.length;
        if (effectiveWeeklyLen < 200) {
          try {
            const wkFull = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2021-01-01" });
            let fetched: Bar[] = (wkFull.content.instrument?.history?.points ?? [])
              .filter((p) => p.date != null && p.close != null)
              .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            if (fetched.length === 0) {
              // Fallback source for symbols the managed resolver misses.
              const y = await fetchYahoo(ticker, "1wk", "5y");
              if (y) fetched = y.points.filter((p) => p.date >= "2021-01-01");
            }
            if (fetched.length > effectiveWeeklyLen) {
              chartWkBars = fetched;
              try {
                const db4 = ctx.db<typeof schema>();
                const rows4 = await db4.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
                const row4 = rows4[0];
                if (row4) {
                  const payloadObj = JSON.parse(row4.payload) as Record<string, unknown>;
                  payloadObj.wkBars = fetched;
                  await db4
                    .update(schema.snapshots)
                    .set({ payload: JSON.stringify(payloadObj) })
                    .where(eq(schema.snapshots.ticker, ticker));
                }
              } catch {
                /* persistence is best-effort; this response already has the bars */
              }
            }
          } catch {
            /* deep weekly fetch is a bonus; aggregated weekly carries the view */
          }
        }
      }
      const weeklyChartPoints = repairPeriodTail(chartWkBars.length > weeklyPoints.length ? chartWkBars : weeklyPoints, points, mondayOf);
      const wcCloses = weeklyChartPoints.map((p) => p.close ?? 0);
      const wcE9 = emaSeries(wcCloses, 9);
      const wcE21 = emaSeries(wcCloses, 21);
      const wcE50 = emaSeries(wcCloses, 50);
      // EMA200 over the full weekly series: emaSeries seeds at bar 200,
      // so every value is null until 200 weekly bars exist — the line
      // appears only where the history honestly supports it.
      const wcE200 = emaSeries(wcCloses, 200);
      const weeklyBars = weeklyChartPoints.map((p, i) => ({
        date: p.date,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
        volume: p.volume,
        ema9: wcE9[i] ?? null,
        ema21: wcE21[i] ?? null,
        ema50: wcE50[i] ?? null,
        ema200: wcE200[i] ?? null,
      }));
      // Monthly CHART bars: real monthly OHLCV (provider interval "1mo",
      // back to Jan 2021 — probed 2026-11-08, 71 bars for MU). This is
      // the one chart where EVERY grade marker resolves to its own bar
      // by date: daily bars are capped at ~260 (from 2025-10-27), so a
      // marker like MU's daily-sleeve entry Buy (2025-10-15, 8 sessions
      // before the cap) has no daily bar at all. Display-only — monthly
      // EMAs are computed on the monthly series for display.
      //
      // Lazy backfill (same pattern as the weekly one): stored moBars
      // exist only after a marker-aware refresh or a previous detail
      // open, so fetch them on demand for ANY ticker whose snapshot
      // lacks them, use them for this response, and persist them into
      // the snapshot payload so later loads keep them.
      let monthlyChartPoints = raw.moBars;
      if (monthlyChartPoints.length === 0) {
        try {
          const moFull = await ctx.tool.finance_ticker(ticker, { interval: "1mo", since: "2021-01-01" });
          let fetched: Bar[] = (moFull.content.instrument?.history?.points ?? [])
            .filter((p) => p.date != null && p.close != null)
            .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
          if (fetched.length === 0) {
            // Fallback source for symbols the managed resolver misses.
            const y = await fetchYahoo(ticker, "1mo", "10y");
            if (y) fetched = y.points.filter((p) => p.date >= "2021-01-01");
          }
          if (fetched.length > 0) {
            monthlyChartPoints = fetched;
            try {
              const db3 = ctx.db<typeof schema>();
              const rows3 = await db3.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
              const row3 = rows3[0];
              if (row3) {
                const payloadObj = JSON.parse(row3.payload) as Record<string, unknown>;
                payloadObj.moBars = fetched;
                await db3
                  .update(schema.snapshots)
                  .set({ payload: JSON.stringify(payloadObj) })
                  .where(eq(schema.snapshots.ticker, ticker));
              }
            } catch {
              /* persistence is best-effort; this response already has the bars */
            }
          }
        } catch {
          /* monthly is a bonus view; daily/weekly carry the detail page */
        }
      }
      monthlyChartPoints = repairPeriodTail(monthlyChartPoints, points, (d) => `${d.slice(0, 7)}-01`);
      const moCloses = monthlyChartPoints.map((p) => p.close ?? 0);
      const moE9 = emaSeries(moCloses, 9);
      const moE21 = emaSeries(moCloses, 21);
      const moE50 = emaSeries(moCloses, 50);
      const monthlyBars = monthlyChartPoints.map((p, i) => ({
        date: p.date,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
        volume: p.volume,
        ema9: moE9[i] ?? null,
        ema21: moE21[i] ?? null,
        ema50: moE50[i] ?? null,
        ema200: null,
      }));
      // Grade markers for this ticker, resolved BY DATE onto the chart
      // bars: barDate = the daily bar on the marker's own date (null
      // when the marker predates the stored daily window — the provider
      // caps daily history at ~260 bars, so 2022–Oct 2025 markers have
      // no daily bar); weekBarDate = the Monday of the weekly chart bar
      // containing the marker's date. The client positions each marker
      // at that bar's own close — the file's Adj Close price is never
      // used for placement.
      const dailyBarDates = new Set(points.map((p) => p.date));
      const gradeMarkers = mergedMarkers.map((m) => {
        let weekBarDate: string | null = null;
        for (const wb of weeklyChartPoints) {
          if (wb.date <= m.date) weekBarDate = wb.date;
          else break;
        }
        if (weekBarDate != null) {
          const monday = new Date(`${weekBarDate}T12:00:00Z`);
          monday.setUTCDate(monday.getUTCDate() + 6);
          if (m.date > monday.toISOString().slice(0, 10)) weekBarDate = null;
        }
        // Monthly bar = the monthly chart bar of the marker's own
        // calendar month (monthly bars are keyed by their month start).
        // Monthly bars reach back to Jan 2021, so every marker in the
        // file resolves here — including ones with no daily bar.
        let monthBarDate: string | null = null;
        for (const mb of monthlyChartPoints) {
          if (mb.date.slice(0, 7) === m.date.slice(0, 7)) {
            monthBarDate = mb.date;
            break;
          }
        }
        return { ...m, barDate: dailyBarDates.has(m.date) ? m.date : null, weekBarDate, monthBarDate };
      });

      // Sector read for the valuation section: peer medians computed
      // from every stored snapshot, with this name's (possibly just
      // backfilled) multiples substituted for its stored row.
      let allSnaps = (await loadSnapshots(ctx)).map((s) => (s.ticker === ticker ? snap : s));
      const valuationPeerGroup = peerGroupFor(ticker, buildPeerGroups(allSnaps));

      // EDGAR history series behind the numeric valuation's
      // own-history average (evHistAvg / evHistQuarters). Lazy
      // backfill — a snapshot stored before the series wiring
      // (or whose refresh missed EDGAR) carries no series, so fetch
      // the missing series for this name and, when fewer than 3
      // peers carry one, for the missing peers too, and persist
      // each into its stored payload (same pattern as the weekly /
      // monthly backfills above). One-time per name; failures leave
      // that leg honestly empty. (The series is no longer served as
      // a fair-value history payload — the chart overlay it fed was
      // removed 2026-11-14 and the payload with it, 2026-11-15;
      // the stored series stays because the history average is
      // computed from it at refresh.)
      {
        const groupTickers = PEER_GROUPS.find((g) => g.tickers.includes(ticker))?.tickers ?? [ticker];
        const byTicker = new Map(allSnaps.map((s) => [s.ticker, s]));
        const presentPeers = groupTickers.filter((t) => (byTicker.get(t)?.evHistSeries.length ?? 0) > 0).length;
        const targetMissing = (byTicker.get(ticker)?.evHistSeries.length ?? 0) === 0;
        const missing = groupTickers.filter(
          (t) => (byTicker.get(t)?.evHistSeries.length ?? 0) === 0 && !lazyHistMissed.has(t),
        );
        if (targetMissing || (presentPeers < 3 && missing.length > 0)) {
          const toFetch = missing;
          for (let i = 0; i < toFetch.length; i += 4) {
            const chunk = toFetch.slice(i, i + 4);
            const fetched = await Promise.all(
              chunk.map(async (t) => {
                try {
                  return { t, hist: await fetchEvHistSeries(t) };
                } catch {
                  return { t, hist: null };
                }
              }),
            );
            for (const { t, hist } of fetched) {
              if (!hist) {
                lazyHistMissed.add(t);
                continue;
              }
              const existing = byTicker.get(t);
              if (existing) {
                const updatedSnap = { ...existing, evHistSeries: hist.points, evHistAvg: hist.avg, evHistQuarters: hist.quarters };
                byTicker.set(t, updatedSnap);
                if (t === ticker) snap = updatedSnap;
              }
              try {
                const dbf = ctx.db<typeof schema>();
                const rowsF = await dbf.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, t));
                const rowF = rowsF[0];
                if (rowF) {
                  const payloadObj = JSON.parse(rowF.payload) as Record<string, unknown>;
                  payloadObj.evHistSeries = hist.points;
                  payloadObj.evHistAvg = hist.avg;
                  payloadObj.evHistQuarters = hist.quarters;
                  await dbf.update(schema.snapshots).set({ payload: JSON.stringify(payloadObj) }).where(eq(schema.snapshots.ticker, t));
                }
              } catch {
                /* persistence is best-effort; this response already has the series */
              }
            }
          }
          allSnaps = [...byTicker.values()];
        }
      }
      // Full-history extension: a series stored before the span-
      // pool reconstruction can start YEARS after the name's price
      // history (IREN: first point Sep 2025 against monthly bars
      // from Nov 2021). When the opened name's stored series starts
      // >185 days after its first monthly bar, refetch it once per
      // worker session and keep the refetch only if it reaches
      // earlier or resolves more points, persisted like the
      // backfill above. The scheduled full refresh rewrites every
      // name's series with the extended reconstruction regardless;
      // peers extend at their own open or that refresh.
      {
        const firstBarDate = monthlyChartPoints[0]?.date ?? weeklyBars[0]?.date ?? bars[0]?.date ?? null;
        const cur = allSnaps.find((s) => s.ticker === ticker);
        const firstPoint = cur?.evHistSeries?.[0]?.date ?? null;
        if (
          firstBarDate &&
          cur &&
          cur.evHistSeries.length > 0 &&
          firstPoint &&
          !lazyHistExtendTried.has(ticker) &&
          Date.parse(`${firstPoint}T00:00:00Z`) - Date.parse(`${firstBarDate}T00:00:00Z`) > 185 * 86400000
        ) {
          lazyHistExtendTried.add(ticker);
          try {
            const hist = await fetchEvHistSeries(ticker);
            if (hist && (hist.points.length > cur.evHistSeries.length || (hist.points[0] != null && hist.points[0].date < firstPoint))) {
              const updatedSnap = { ...cur, evHistSeries: hist.points, evHistAvg: hist.avg, evHistQuarters: hist.quarters };
              snap = updatedSnap;
              allSnaps = allSnaps.map((s) => (s.ticker === ticker ? updatedSnap : s));
              try {
                const dbf = ctx.db<typeof schema>();
                const rowsF = await dbf.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
                const rowF = rowsF[0];
                if (rowF) {
                  const payloadObj = JSON.parse(rowF.payload) as Record<string, unknown>;
                  payloadObj.evHistSeries = hist.points;
                  payloadObj.evHistAvg = hist.avg;
                  payloadObj.evHistQuarters = hist.quarters;
                  await dbf.update(schema.snapshots).set({ payload: JSON.stringify(payloadObj) }).where(eq(schema.snapshots.ticker, ticker));
                }
              } catch {
                /* persistence is best-effort; this response already has the series */
              }
            }
          } catch {
            /* keep the stored series */
          }
        }
      }
      // Live decision strip (held names only): the held set is the
      // ticker keys of current-holdings.json, read fresh on every
      // serve like the zones file — a name Ani stops holding loses
      // its strip the same day the file changes, and a name the
      // zones file does not carry never gets one.
      let decisionStrip: DecisionStrip | null = null;
      // IRE's share count for IREN's folded tag — read from the same
      // holdings file on this same serve; only IREN carries it.
      let ireShares: number | null = null;
      // Scenario simulation gate (2026-12-09 follow-up): computed
      // from THIS serve's live holdings read — Individual-account
      // share holdings only (kind "shares", >1 share, so AVAV's
      // single share and ASTS's short puts are out, and IRE — no
      // Individual shares — never qualifies). A sold name drops out
      // on the next serve after the file updates; a bought name
      // gains the paths from its snapshot beta + the displayed
      // price (see the re-anchor below). No beta → no simulation.
      let scenarioSim: ScenarioSim | null = null;
      try {
        const hres = await ctx.executePrivileged(privileged.readCurrentHoldings, {});
        if (hres.found && hres.content) {
          if (ticker === "IREN") ireShares = parseHoldingsPositions(hres.content).shares.get("IRE") ?? null;
          if (parseHeldTickers(hres.content).has(ticker)) {
            decisionStrip = buildDecisionStrip(zonesTrendlines, snap);
          }
          const positions = parseHoldingsPositions(hres.content);
          const details = parsePositionDetails(hres.content);
          const indShares = positions.individual.get(ticker) ?? 0;
          const close = zonesTrendlines?.lastClose ?? snap.price;
          // Re-anchor (2026-12-10): the paths run off the DISPLAYED
          // price — the decision strip's own price, resolved on this
          // same serve from the same snapshot, so the bars can never
          // anchor to a different price than the strip is showing.
          // When the strip is showing the overnight print, the
          // anchor IS that overnight print; when it shows the close,
          // the anchor is the zones file's verified last close (the
          // close the strip's fallback stands on); the live /
          // pre-market / after-hours prints anchor likewise while
          // the strip shows them. With no strip (a name the zones
          // file does not carry), the same session resolution runs
          // directly off the snapshot's stored extended fields —
          // an overnight print only when the stored session IS the
          // live overnight session — else the close. Every serve
          // stamps the basis ("as of overnight" / "as of close
          // Dec 9" / …) so a stale-anchored simulation never reads
          // as live.
          let anchor: number | null = null;
          let basis: ScenarioSim["basis"] = "close";
          let basisDate: string | null = zonesTrendlines?.asOf ?? null;
          let basisLabel = basisDate ? `as of close ${fmtMonDay(basisDate)}` : "as of close";
          if (decisionStrip) {
            if (decisionStrip.priceSession === "Overnight") {
              anchor = decisionStrip.price;
              basis = "overnight";
              basisDate = null;
              basisLabel = "as of overnight";
            } else if (decisionStrip.priceSession === "Close") {
              anchor = close;
              basis = "close";
              basisDate = zonesTrendlines?.asOf ?? null;
              basisLabel = basisDate ? `as of close ${fmtMonDay(basisDate)}` : "as of close";
            } else if (decisionStrip.priceSession === "Live") {
              anchor = decisionStrip.price;
              basis = "live";
              basisDate = null;
              basisLabel = "as of live price";
            } else if (decisionStrip.priceSession === "Pre-market") {
              anchor = decisionStrip.price;
              basis = "pre-market";
              basisDate = null;
              basisLabel = "as of pre-market";
            } else {
              anchor = decisionStrip.price;
              basis = "after-hours";
              basisDate = null;
              basisLabel = "as of after-hours";
            }
          } else {
            const session = extSessionOf(new Date());
            if (session === "overnight" && snap.extPrice != null && snap.extSession === "Overnight") {
              anchor = snap.extPrice;
              basis = "overnight";
              basisDate = null;
              basisLabel = "as of overnight";
            } else if (session === "pre" && snap.extPrice != null && snap.extSession === "Pre-market") {
              anchor = snap.extPrice;
              basis = "pre-market";
              basisDate = null;
              basisLabel = "as of pre-market";
            } else if (session === "post" && snap.extPrice != null && snap.extSession === "After-hours") {
              anchor = snap.extPrice;
              basis = "after-hours";
              basisDate = null;
              basisLabel = "as of after-hours";
            } else if (session === "regular" && snap.price != null) {
              anchor = snap.price;
              basis = "live";
              basisDate = null;
              basisLabel = "as of live price";
            } else {
              anchor = close;
            }
          }
          if (
            details.get(ticker)?.kind === "shares" &&
            indShares > 1 &&
            snap.beta != null &&
            close != null &&
            close > 0 &&
            anchor != null &&
            anchor > 0
          ) {
            const beta = snap.beta;
            let call: ScenarioCallInfo | null = null;
            try {
              const sres = await ctx.executePrivileged(privileged.readScenarioLog, {});
              if (sres.found && sres.content) call = parseScenarioLog(sres.content);
            } catch {
              /* log unreadable → paths only, no tokens */
            }
            const logged = call != null && call.tickers.has(ticker);
            // Call-token expiry (2026-12-09 fix): the tokens were
            // written for ONE FOMC — the first FOMC decision day
            // on/after the date the token record was stated (the
            // Dec 6 correction → the Dec 9 meeting). Once that
            // meeting's date is no longer strictly ahead, the call
            // has played out: the beta paths still serve, but the
            // driver / dovish-FOMC override / post-FOMC checkpoint
            // tokens do not — left ungated they presented the
            // decided Dec 9 FOMC as live scenario context. An
            // undatable log keeps its tokens (nothing proven stale).
            let tokensLive = logged;
            const callAsOf = call?.asOf ?? null;
            if (logged && callAsOf) {
              const refFomc =
                majorRows
                  .filter((m) => m.label.startsWith("FOMC") && m.eventDate >= callAsOf)
                  .map((m) => m.eventDate)
                  .sort()[0] ?? null;
              tokensLive = refFomc != null && refFomc > todayET();
            }
            scenarioSim = {
              beta,
              close,
              anchor,
              basis,
              basisLabel,
              basisDate,
              paths: [-2, -1, -0.5, 0.5, 1, 2, 3].map((m) => ({
                qqqMove: m,
                price: Math.round(anchor * (1 + (beta * m) / 100) * 100) / 100,
              })),
              driver: tokensLive ? "QQQ/Fed" : null,
              overridePrices: tokensLive && call?.overridePrices ? [call.overridePrices[0], call.overridePrices[1]] : null,
              checkpointLevel: tokensLive ? (call?.checkpointLevel ?? null) : null,
            };
          }
        }
      } catch {
        /* holdings file unreadable → no strip, never a guessed one */
      }
      // Analyst breakdown for this name from the cached daily run:
      // the run's grade + veto cap, and one plain-language reason
      // sentence per analyst composed from the facts above (see
      // the analyst-reasons block). The tone layer's release file
      // is read on this serve — it supplies both the fundamental
      // leg's reported-quarter figures and the sentiment leg's
      // verbatim release summary, picked point-in-time at the
      // run's close date.
      const analystEntry = gradesSnap?.dailyGrades.find((g) => g.ticker === ticker) ?? null;
      let analyst: {
        grade: string;
        vetoCap: string | null;
        toneStale: boolean;
        reasons: AnalystReasons;
      } | null = null;
      if (analystEntry) {
        let toneRec: ToneRecord | null = null;
        try {
          const tres = await ctx.executePrivileged(privileged.readToneRelease, { ticker });
          if (tres.found && tres.content) toneRec = pickToneRecord(tres.content, gradesSnap?.latestClose ?? null);
        } catch {
          /* tone file unreadable → the legs fall back to their
             no-release wording; nothing is invented */
        }
        const sent = sentReason(toneRec);
        analyst = {
          grade: analystEntry.grade,
          vetoCap: analystEntry.vetoCap,
          toneStale: gradesSnap?.toneStale ?? false,
          reasons: {
            fund: fundReason(snap, toneRec),
            value: valueReason(snap, valuationPeerGroup),
            rot: rotReason(ticker, snap, allSnaps),
            sent: sent.text,
            sentDate: sent.date,
          },
        };
      }
      return {
        found: true,
        snapshot: snap,
        bars,
        weeklyBars,
        monthlyBars,
        zonesTrendlines,
        decisionStrip,
        ireShares,
        nextCatalyst,
        levels,
        levelsSource,
        actionable,
        settings,
        liveGuard,
        liveDowngrade,
        earningsBlock,
        gradeMarkers,
        gradeState,
        desk,
        valuationPeerGroup,
        chartLevels: buildChartLevels(levels),
        analyst,
        scenarioSim,
      };
    },
  }),

  getIntraday: defineAction({
    description: "Returns one ticker's intraday candles for the detail chart's 15-minute view: real 15-minute bars (Yahoo chart API, last ~5 trading days) with per-bar 9/21 EMAs computed on the intraday closes — 9 and 21 PERIODS OF THE INTRADAY BARS (≈2¼h / ≈5¼h of 15m bars), NOT the daily 9/21 EMAs — and a per-ET-session VWAP computed from the same window's real 1-minute bars (regular-session VWAP per Ani's standing definition: cumulative typical price × volume over the session's 1-minute bars; each served bar carries the VWAP at its own end, so the forming bar's point is the live VWAP and moves with every poll; the served bars' own typical-price computation survives only as the fallback for a bar the 1-minute fetch does not cover); when 15-minute bars cannot be fetched, falls back to the managed quote source's real 30-minute bars and says so in `note` (interval reports what was actually served — bars are never fabricated or resampled). Loaded lazily, only when the 15-minute view is opened for that ticker; the detail view polls it every few seconds during the regular session so the forming candle and the VWAP tail form live.",
    request: z.object({ ticker: z.string().min(1).max(10) }),
    response: z.object({
      available: z.boolean(),
      interval: z.enum(["15m", "30m"]).nullable(),
      note: z.string().nullable(),
      bars: z.array(
        z.object({
          ts: z.string(),
          open: z.number().nullable(),
          high: z.number().nullable(),
          low: z.number().nullable(),
          close: z.number().nullable(),
          volume: z.number().nullable(),
          ema9: z.number().nullable(),
          ema21: z.number().nullable(),
          vwap: z.number().nullable(),
        }),
      ),
    }),
    async handler(_ctx, args) {
      const ticker = args.ticker.toUpperCase();
      let raw: IntradayBar[] = [];
      let interval: "15m" | "30m" = "15m";
      let note: string | null = null;
      // The 1-minute series rides along on every serve: the session
      // VWAP below is computed from IT (Ani's standing definition —
      // regular-session VWAP from 1-minute bars, typical price,
      // volume-weighted), never from the served bars' own typical
      // prices. Both fetches are regular-session only (no pre/post
      // bars), so the VWAP is the regular session's by construction.
      const [raw15, raw1m] = await Promise.all([
        fetchYahooIntradayCached(ticker, "15m", "5d"),
        fetchYahooIntradayCached(ticker, "1m", "5d"),
      ]);
      raw = raw15;
      if (raw.length < 2) {
        // Fallback: the managed source's real 30-minute bars. Its
        // intraday points carry full ISO timestamps in `date`.
        try {
          const res = await _ctx.tool.finance_ticker(ticker, { interval: "30m" });
          const pts = (res.content.instrument?.history?.points ?? [])
            .filter((p) => p.date != null && p.close != null)
            .map((p) => ({ ts: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
          if (pts.length >= 2) {
            raw = pts;
            interval = "30m";
            note = "15-minute bars weren't available — showing real 30-minute bars instead.";
          }
        } catch {
          /* both sources missed — honest unavailable below */
        }
      }
      if (raw.length < 2) return { available: false, interval: null, note: null, bars: [] };
      const closes = raw.map((b) => b.close ?? 0);
      const e9 = emaSeries(closes, 9);
      const e21 = emaSeries(closes, 21);
      // Cumulative VWAP points from the 1-minute bars: one point per
      // minute bar, per ET session (reset at each new ET date), the
      // value being the session VWAP through that minute. A served
      // bar's VWAP is the last 1-minute point before the served bar's
      // END — for the forming (last) bar that is the live VWAP right
      // now, so the line's tail redraws with every poll as the candle
      // forms.
      const minPts: { t: number; s: string; vwap: number }[] = [];
      {
        let cumPV = 0;
        let cumV = 0;
        let session = "";
        for (const b of raw1m) {
          const etDate = ET_DATE_FMT.format(new Date(b.ts));
          if (etDate !== session) {
            session = etDate;
            cumPV = 0;
            cumV = 0;
          }
          if (b.volume != null && b.volume > 0 && b.high != null && b.low != null && b.close != null) {
            cumPV += ((b.high + b.low + b.close) / 3) * b.volume;
            cumV += b.volume;
          }
          if (cumV > 0) minPts.push({ t: Date.parse(b.ts), s: etDate, vwap: cumPV / cumV });
        }
      }
      const barMs = (interval === "30m" ? 30 : 15) * 60_000;
      let mi = 0;
      // Session VWAP from the served bars themselves — kept ONLY as
      // the fallback for a served bar the 1-minute series does not
      // cover (a fetch gap); wherever 1-minute bars exist they win.
      let cumPV = 0;
      let cumV = 0;
      let session = "";
      const bars = raw.map((b, i) => {
        const etDate = ET_DATE_FMT.format(new Date(b.ts));
        if (etDate !== session) {
          session = etDate;
          cumPV = 0;
          cumV = 0;
        }
        let legacy: number | null = cumV > 0 ? cumPV / cumV : null;
        if (b.volume != null && b.volume > 0 && b.high != null && b.low != null && b.close != null) {
          cumPV += ((b.high + b.low + b.close) / 3) * b.volume;
          cumV += b.volume;
          legacy = cumPV / cumV;
        }
        const end = Date.parse(b.ts) + barMs;
        while (mi < minPts.length && minPts[mi]!.t < end) mi++;
        // Same-session points only: the last minute point before the
        // bar's end must belong to the bar's own session, never the
        // previous session's tail.
        const lastMin = mi > 0 ? minPts[mi - 1]! : null;
        const fromMinutes = lastMin && lastMin.s === etDate ? lastMin.vwap : null;
        return { ...b, ema9: e9[i] ?? null, ema21: e21[i] ?? null, vwap: fromMinutes ?? legacy };
      });
      return { available: true, interval, note, bars };
    },
  }),

  getLiveSession: defineAction({
    description: "Returns one ticker's live regular-session tail for the open detail view, aggregated fresh from the session's real 1-minute bars (Yahoo chart API, regular session only): the latest trade price, the regular-session VWAP (cumulative typical price × volume over the 1-minute bars — Ani's standing VWAP definition), and today's forming daily bar (open = the session's first minute open, high/low the session extremes so far, close = the latest trade, volume the session total). The detail view polls this every few seconds while the regular session is live so the daily chart's in-progress candle, the header price and the live price line form live; available is false when no 1-minute bar exists yet (pre-open, or the fetch missed) and the client then keeps its stored-snapshot values.",
    request: z.object({ ticker: z.string().min(1).max(10) }),
    response: z.object({
      available: z.boolean(),
      price: z.number().nullable(),
      vwap: z.number().nullable(),
      bar: z
        .object({
          date: z.string(),
          open: z.number(),
          high: z.number(),
          low: z.number(),
          close: z.number(),
          volume: z.number().nullable(),
        })
        .nullable(),
      asOf: z.string().nullable(),
    }),
    async handler(_ctx, args) {
      const ticker = args.ticker.toUpperCase();
      const raw = await fetchYahooIntradayCached(ticker, "1m", "1d");
      const last = raw[raw.length - 1];
      if (!last || last.close == null) return { available: false, price: null, vwap: null, bar: null, asOf: null };
      // Only the LAST ET session present in the series is the live
      // one (a range=1d fetch can tail into the previous session);
      // everything before it is a completed session, not the forming
      // bar.
      const sessionDate = ET_DATE_FMT.format(new Date(last.ts));
      const bars = raw.filter((b) => ET_DATE_FMT.format(new Date(b.ts)) === sessionDate);
      let open: number | null = null;
      let high = -Infinity;
      let low = Infinity;
      let volume: number | null = null;
      let cumPV = 0;
      let cumV = 0;
      for (const b of bars) {
        if (open == null) open = b.open ?? b.close;
        if (b.high != null) high = Math.max(high, b.high);
        if (b.low != null) low = Math.min(low, b.low);
        if (b.volume != null) volume = (volume ?? 0) + b.volume;
        if (b.volume != null && b.volume > 0 && b.high != null && b.low != null && b.close != null) {
          cumPV += ((b.high + b.low + b.close) / 3) * b.volume;
          cumV += b.volume;
        }
      }
      const close = last.close;
      if (open == null || close == null || !Number.isFinite(high) || !Number.isFinite(low)) {
        return { available: false, price: null, vwap: null, bar: null, asOf: null };
      }
      // Monotonic forming bar: Yahoo restates the in-progress
      // minute between fetches, so a fresh aggregate can tick DOWN
      // in volume (or narrow the extremes) versus the previous
      // serve — a cumulative session bar cannot un-trade. Merge
      // against the last aggregate served for this ticker + session:
      // the open is the first-seen open, the extremes only widen,
      // the volume only grows; close / price / VWAP stay the fresh
      // read.
      const prevAgg = liveSessionAgg.get(ticker);
      let bar = { date: sessionDate, open, high, low, close, volume };
      if (prevAgg && prevAgg.date === sessionDate) {
        bar = {
          date: sessionDate,
          open: prevAgg.open,
          high: Math.max(high, prevAgg.high),
          low: Math.min(low, prevAgg.low),
          close,
          volume: volume != null && prevAgg.volume != null ? Math.max(volume, prevAgg.volume) : (volume ?? prevAgg.volume),
        };
      }
      liveSessionAgg.set(ticker, bar);
      return {
        available: true,
        price: close,
        vwap: cumV > 0 ? cumPV / cumV : null,
        bar,
        asOf: last.ts,
      };
    },
  }),

  updateSettings: defineAction({
    description: "Saves the user's position size, entry price and chart levels for one ticker (their own records, edited in the UI), plus the optional Today-panel position note and its show-through date (YYYY-MM-DD). Levels, note and note-until are all optional: any of them omitted keeps its stored value, so a position-only save (shares / entry price / note) never wipes the user's chart levels.",
    request: z.object({
      ticker: z.string().min(1).max(10),
      shares: z.number().nullable(),
      entryPrice: z.number().nullable(),
      levels: z.array(levelSchema).max(12).optional(),
      note: z.string().max(300).nullable().optional(),
      noteUntil: z
        .string()
        .regex(/^\d{4}-\d{2}-\d{2}$/)
        .nullable()
        .optional(),
    }),
    response: z.object({ ok: z.literal(true) }),
    async handler(ctx, args): Promise<{ ok: true }> {
      const db = ctx.db<typeof schema>();
      const ticker = args.ticker.toUpperCase();
      // Optional fields keep their stored values when omitted — a
      // caller saving only the position must not blank the levels or
      // the note the user already has on file.
      let levels: z.infer<typeof levelSchema>[] | null = args.levels ?? null;
      let note: string | null = args.note !== undefined ? args.note : null;
      let noteUntil: string | null = args.noteUntil !== undefined ? args.noteUntil : null;
      if (levels == null || args.note === undefined || args.noteUntil === undefined) {
        const rows = await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, ticker));
        const existing = rows[0];
        if (existing) {
          if (levels == null) {
            try {
              levels = z.array(levelSchema).parse(JSON.parse(existing.levels));
            } catch {
              levels = [];
            }
          }
          if (args.note === undefined) note = existing.note ?? null;
          if (args.noteUntil === undefined) noteUntil = existing.noteUntil ?? null;
        }
      }
      const finalLevels = levels ?? [];
      await db
        .insert(schema.tickerSettings)
        .values({ ticker, shares: args.shares, entryPrice: args.entryPrice, levels: JSON.stringify(finalLevels), note, noteUntil })
        .onConflictDoUpdate({
          target: schema.tickerSettings.ticker,
          set: { shares: args.shares, entryPrice: args.entryPrice, levels: JSON.stringify(finalLevels), note, noteUntil },
        });
      ctx.invalidateQueries();
      return { ok: true };
    },
  }),

  refreshDashboard: defineAction({
    description: "Fetches live quotes and daily history for the full watchlist (ctx.tool.finance_ticker primary, Yahoo Finance chart-API fallback for symbols its resolver misses), recomputes all technicals and levels inputs, fetches valuation multiples for every name (trailing / forward P/E, PEG, P/S, EV/Sales, EV/EBITDA, profit margin, revenue growth — Yahoo Finance quote + quoteSummary via its cookie/crumb flow, merged per-field over the stored values so a source miss never blanks a multiple), plus the forward-sales read: next-twelve-months consensus revenue per name (Yahoo earningsTrend quarterly + fiscal-year revenue estimates anchored on reported quarters; null when no reliable consensus closes) behind EV / fwd sales (the board's one comparison metric — enterprise value, so debt counts) and the minor forward P/S — all of it behind a permanent validation gate: Yahoo's enterprise value must sit within 0.4–4.0× market cap or be rebuilt from its debt/cash lines and re-gated (ASML's Yahoo EV reads $31.85T and is rebuilt; a name whose EV cannot be validated shows n/a for every EV multiple), non-USD statement figures (ASML EUR, TSM TWD) are FX-converted to USD before any multiple is computed, the NTM revenue anchor must sit within 0.5–8.0× reported TTM revenue, and a computed EV / fwd sales outside 0.25–60× is quarantined to n/a with its anchor; quarantines are logged in the refresh log, and each name's own historical average EV/S over the last 12 reported quarters (SEC EDGAR filing revenue, shares, debt and cash with Yahoo monthly closes; null when no usable series exists), refreshes sourced catalysts and earnings dates, saves fresh snapshots, and re-reads the completed grades snapshot, grade markers and per-name grade-action history from the paper trade's grades.json / grade_markers_daily.json / grade_actions_daily.json (regenerated just before the 8am/8pm refreshes), plus the live strategy track state from the challenger track's status.json / ledger.csv, the #33 parallel track state from the hybrid33 track's status.json / ledger.csv, the H3 benchmark ledger.csv, the C5-V3 forward track state from the c5v3 track's status.json / ledger.csv, and the Desk tracker snapshot (latest.json + snapshots.jsonl + baseline from the deepmatter-tracking folder). Each snapshot also carries the extended-hours line for the session in progress at refresh time (pre-market at the 8am run, overnight at the evening run): the latest extended-session trade next to the regular close, display context only, from Yahoo Finance v7 quote pre/post-market fields (CNBC's quote API as fallback) for pre-market / after-hours, and from the overnight price writer's file (hidden_files/overnight-prices.json) for the overnight session. Runs on the 8am/8pm ET weekday schedule and from the Refresh button.",
    request: z.object({}),
    response: z.object({ ok: z.boolean(), updated: z.number(), failed: z.array(z.string()), refreshedAt: z.string() }),
    privileged: [privileged.readGradesSnapshot, privileged.readGradeMarkers, privileged.readGradeActionsHistory, privileged.readChallengerTrack, privileged.readHybrid33Track, privileged.readH3Ledger, privileged.readC5v3Track, privileged.readDeskTracking, privileged.readEarningsDates, privileged.readOvernightPrices],
    async handler(ctx) {
      await ensureSeeds(ctx);
      await syncEarningsDates(ctx, true);
      const db = ctx.db<typeof schema>();
      const failed: string[] = [];
      let updated = 0;
      const now = new Date();

      // Grade markers are synced FIRST: the set of tickers that carry
      // markers decides which tickers also store real weekly bars (the
      // only history deep enough to render the earliest grade markers).
      // The per-name grade-action history is re-read alongside (it
      // feeds the charts' grade-transition markers on detail open).
      await syncGradeMarkers(ctx);
      await syncGradeActionsHistory(ctx);
      const markerDoc = await loadGradeMarkers(ctx);
      const markerTickers = new Set(Object.keys(markerDoc?.markersByTicker ?? {}));

      // Previously stored beta / market cap / valuation multiples per
      // ticker — carried forward when the fallback quote source (which
      // carries none of them) serves a ticker, or when the valuation
      // source misses a name, so a partial refresh never blanks them.
      const priorStats = new Map<string, { beta: number | null; marketCap: number | null } & ValuationData & { valuationAsOf: string | null }>();
      for (const row of await db.select().from(schema.snapshots)) {
        try {
          const p = JSON.parse(row.payload) as { beta?: number | null; marketCap?: number | null; valuationAsOf?: string | null } & Partial<ValuationData>;
          priorStats.set(row.ticker, {
            beta: p.beta ?? null,
            marketCap: p.marketCap ?? null,
            peTrailing: p.peTrailing ?? null,
            peForward: p.peForward ?? null,
            peg: p.peg ?? null,
            priceSales: p.priceSales ?? null,
            evSales: p.evSales ?? null,
            evEbitda: p.evEbitda ?? null,
            profitMargin: p.profitMargin ?? null,
            revenueGrowth: p.revenueGrowth ?? null,
            valuationBasePrice: p.valuationBasePrice ?? null,
            sharesOutstanding: p.sharesOutstanding ?? null,
            netDebt: p.netDebt ?? null,
            totalRevenue: p.totalRevenue ?? null,
            ebitda: p.ebitda ?? null,
            epsTtm: p.epsTtm ?? null,
            epsForward: p.epsForward ?? null,
            evSalesForward: p.evSalesForward ?? null,
            priceSalesForward: p.priceSalesForward ?? null,
            revenueForward: p.revenueForward ?? null,
            evHistAvg: p.evHistAvg ?? null,
            evHistQuarters: p.evHistQuarters ?? null,
            evHistSeries: Array.isArray(p.evHistSeries) ? p.evHistSeries : [],
            valuationAsOf: p.valuationAsOf ?? null,
          });
        } catch {
          /* unparsable stored payload — nothing to carry forward */
        }
      }

      // Valuation multiples for the whole watchlist (Yahoo crumb flow:
      // one batch quote + one quoteSummary per name). A total miss
      // leaves the map empty and every name keeps its stored multiples
      // via the carry-forward above. Every multiple passes the
      // validation gate first (see the gate note above
      // ntmRevenueFromTrend); quarantines land in the refresh log.
      const valuationQuarantines: string[] = [];
      const valMap = await fetchYahooValuations(ALL_TICKERS, valuationQuarantines);

      // Extended-hours line for the session in progress at this
      // refresh (the 8am refresh lands in pre-market, the evening
      // one in the overnight session): the source batches (Yahoo
      // pre/post fields, CNBC extended quotes) fetched once and
      // shared by every ticker; in the overnight session the
      // writer's file is read instead (its only source). See the
      // extended-hours block above fetchYahooExtended.
      const extSession = extSessionOf(now);
      const extLive = extSession === "pre" || extSession === "post";
      const extYahoo = extLive ? await fetchYahooExtended(ALL_TICKERS) : new Map<string, YahooExt>();
      const extCnbc = extLive ? await fetchCnbcExtended(ALL_TICKERS) : new Map<string, CnbcExt>();
      const extFile = extSession === "overnight" ? await loadOvernightFileQuotes(ctx, now) : new Map<string, OvernightFileQuote>();

      const fetchOne = async (ticker: string): Promise<void> => {
        try {
          // `since` widens the daily window from the 64-bar default to the
          // provider's ~260-bar cap (about a year of trading days) so the
          // chart and backtest can be verified well beyond one month.
          // When the managed resolver misses the symbol entirely (the
          // 2026-11-09 QQQ/MU/SPY/… outage), the Yahoo chart-API
          // fallback supplies the same quote + history shape; its
          // daily series is trimmed to the same ~260-bar window.
          type InstShape = {
            name: string;
            price: number;
            change: number | null;
            change_percent: number | null;
            high: number | null;
            low: number | null;
            week_52_high: number | null;
            week_52_low: number | null;
            beta: number | null;
            market_cap: number | null;
            as_of: string | null;
          };
          let inst: InstShape | null = null;
          let points: Bar[] = [];
          const res = await ctx.tool.finance_ticker(ticker, { interval: "1d", since: "2024-01-01" });
          const primary = res.content.instrument;
          // Trailing P/E fallback: the managed instrument's summary
          // text carries "Price/earnings (trailing 12 months): X" —
          // used only when the Yahoo valuation fetch missed this
          // name's trailing P/E entirely.
          let summaryPe: number | null = null;
          const summaryText = (primary as unknown as { summary?: unknown } | null)?.summary;
          if (typeof summaryText === "string") {
            const peMatch = summaryText.match(/Price\/earnings \(trailing 12 months\):\s*([\d.]+)/);
            if (peMatch) {
              const v = Number(peMatch[1]);
              if (Number.isFinite(v) && v > 0) summaryPe = Math.round(v * 100) / 100;
            }
          }
          let wrongInstrument = false;
          // Yahoo chart quote for this symbol (USD, symbol-exact) —
          // the identity anchor below, and the verified USD source
          // the market-cap / 52-week repair further down reads from.
          let anchorQuote: QuoteData | null = null;
          if (primary && primary.price != null) {
            if (primaryLooksWrong(primary.name)) {
              wrongInstrument = true;
            } else {
              anchorQuote = await fetchYahoo(ticker, "1d", "5d");
              if (anchorQuote && anchorQuote.price > 0 && Math.abs(primary.price - anchorQuote.price) / anchorQuote.price > 0.15)
                wrongInstrument = true;
            }
          }
          if (primary && primary.price != null && !wrongInstrument) {
            inst = {
              name: primary.name,
              price: primary.price,
              change: primary.change ?? null,
              change_percent: primary.change_percent ?? null,
              high: primary.high ?? null,
              low: primary.low ?? null,
              week_52_high: primary.week_52_high ?? null,
              week_52_low: primary.week_52_low ?? null,
              beta: primary.beta ?? null,
              market_cap: primary.market_cap ?? null,
              as_of: primary.as_of ?? null,
            };
            points = (primary.history?.points ?? [])
              .filter((p) => p.date != null && p.close != null)
              .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
          } else {
            const y = await fetchYahoo(ticker, "1d", "2y");
            if (y) {
              anchorQuote = y;
              inst = {
                name: y.name ?? ticker,
                price: y.price,
                change: y.change,
                change_percent: y.changePercent,
                high: y.high,
                low: y.low,
                week_52_high: y.week52High,
                week_52_low: y.week52Low,
                beta: priorStats.get(ticker)?.beta ?? null,
                market_cap: priorStats.get(ticker)?.marketCap ?? null,
                as_of: y.asOf,
              };
              points = y.points.slice(-260);
            }
          }
          // Stale-history repair (2026-12-06, verified live in the
          // sandbox): the managed provider's instrument PRICE is
          // current while its history can end a full session behind
          // (IREN: price = the Dec 4 close $14.48 while its history
          // stopped at Dec 3, close $16.30) — left alone, the chart's
          // last candle, its close marker and every bar-derived
          // technical trail the market by a session, permanently.
          // The Yahoo anchor quote fetched above carries the true
          // latest session; when it is newer than the provider's last
          // history point, the full Yahoo series replaces the points
          // (in the same verification diff, Yahoo's closes matched
          // the provider's on all 258 overlapping dates).
          if (inst && anchorQuote && points.length > 0) {
            const lastPoint = points[points.length - 1]!.date;
            const anchorLast = anchorQuote.points[anchorQuote.points.length - 1]?.date ?? null;
            if (anchorLast && anchorLast > lastPoint) {
              const y = await fetchYahoo(ticker, "1d", "2y");
              if (y && y.points.length > 0 && y.points[y.points.length - 1]!.date > lastPoint) points = y.points.slice(-260);
            }
          }
          if (!inst) {
            failed.push(ticker);
            return;
          }
          const closes = points.map((p) => p.close!);
          const e9 = lastOf(emaSeries(closes, 9));
          const e21 = lastOf(emaSeries(closes, 21));
          const e50 = lastOf(emaSeries(closes, 50));
          const bb = bollinger(closes);
          const price = inst.price;
          // Weekly EMAs for every ticker, derived from its daily bars —
          // the detail view's weekly EMA stats need them watchlist-wide.
          const derivedWeekly = weeklyCloses(points);
          let ema9w: number | null = lastOf(emaSeries(derivedWeekly, 9));
          let ema21w: number | null = lastOf(emaSeries(derivedWeekly, 21));
          // Real weekly bars (back to 2023, ~201 bars) are stored for
          // IREN/QQQ: QQQ's drive the 3-year regime gate (Cooper et al.
          // 2004 define UP/DOWN on the trailing 3-year market return,
          // which the ~260 daily bars cannot span).
          let wkPoints: { date: string; close: number }[] = [];
          if (ticker === "IREN" || ticker === "QQQ") {
            try {
              const wk = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2023-01-01" });
              wkPoints = (wk.content.instrument?.history?.points ?? [])
                .filter((p) => p.date != null && p.close != null)
                .map((p) => ({ date: p.date!, close: p.close! }));
            } catch {
              /* weekly is a bonus; daily carries the board */
            }
            if (wkPoints.length === 0) {
              // Fallback source (QQQ's resolver miss would otherwise
              // starve the 3-year regime gate of its weekly series).
              const y = await fetchYahoo(ticker, "1wk", "5y");
              if (y) {
                wkPoints = y.points.filter((p) => p.date >= "2023-01-01" && p.close != null).map((p) => ({ date: p.date, close: p.close! }));
              }
            }
            if (wkPoints.length > 0) {
              const wcloses = wkPoints.map((p) => p.close);
              // Real weekly bars win where fetched; derived values are the fallback.
              ema9w = lastOf(emaSeries(wcloses, 9)) ?? ema9w;
              ema21w = lastOf(emaSeries(wcloses, 21)) ?? ema21w;
            }
          }
          const ret3y =
            ticker === "QQQ" && wkPoints.length > 156 && wkPoints[wkPoints.length - 157]!.close > 0
              ? ((wkPoints[wkPoints.length - 1]!.close - wkPoints[wkPoints.length - 157]!.close) / wkPoints[wkPoints.length - 157]!.close) * 100
              : null;
          // Real weekly OHLCV bars for tickers with grade markers: 260
          // weeks back to Nov 2021. The provider caps DAILY history at
          // the most recent ~260 bars (earliest daily bar obtainable is
          // 2025-10-27), so daily bars can never reach the 2022–2025
          // grade markers — the weekly series is what renders them.
          // Display-only; nothing else reads these bars.
          let wkBars: Bar[] = [];
          if (markerTickers.has(ticker)) {
            try {
              const wkFull = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2021-01-01" });
              wkBars = (wkFull.content.instrument?.history?.points ?? [])
                .filter((p) => p.date != null && p.close != null)
                .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            } catch {
              /* weekly extension is a bonus; aggregated weekly carries the view */
            }
            if (wkBars.length === 0) {
              const y = await fetchYahoo(ticker, "1wk", "5y");
              if (y) wkBars = y.points.filter((p) => p.date >= "2021-01-01");
            }
          }
          // Real monthly OHLCV bars for the same marker tickers (back
          // to Jan 2021): the Monthly chart is where every grade marker
          // — including entries that predate the ~260-bar daily cap,
          // like MU's 2025-10-14 Buy — resolves to its own bar by date.
          // Display-only, like wkBars. Other tickers backfill monthly
          // bars lazily on their first detail open.
          let moBars: Bar[] = [];
          if (markerTickers.has(ticker)) {
            try {
              const moFull = await ctx.tool.finance_ticker(ticker, { interval: "1mo", since: "2021-01-01" });
              moBars = (moFull.content.instrument?.history?.points ?? [])
                .filter((p) => p.date != null && p.close != null)
                .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            } catch {
              /* monthly extension is a bonus; detail view backfills lazily */
            }
            if (moBars.length === 0) {
              const y = await fetchYahoo(ticker, "1mo", "10y");
              if (y) moBars = y.points.filter((p) => p.date >= "2021-01-01");
            }
          }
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

          // Fetch-time repair of the primary record's home-market
          // fields (2026-11-14 audit of all 56 tickers). The managed
          // provider prices TSM's USD ADR but returns its Taiwan
          // listing's figures for market cap and the 52-week range:
          // cap stored as ~$62.1 TRILLION (the TWD figure) and a
          // per-share TWD range of 1375–2590 against a $398.73
          // price. CLS's record is corrupt the same way: price
          // $240.34 under a stated $276.06 low, and a cap implying
          // ~181M shares against the verified 126M — which is why
          // its stored EV / fwd sales (0.8×, computed on Yahoo's
          // USD cap) never reconciled with the displayed cap
          // (1.19× recomputed from it). A 52-week range the price
          // sits more than 5% outside of cannot be the listed
          // instrument's USD range — stale-range lag on a big day
          // is a few percent at most (the same session NVDA sat 1%
          // under its low and four names sat ≤1.5% over their
          // highs) — so when the range is impossible, the record's
          // cap and range are repaired from the verified USD
          // sources already fetched: Yahoo's chart range (the
          // identity anchor — TSM $266.82–$487.47, CLS
          // $197.50–$474.03, both bracketing the price) and shares
          // outstanding × price (Yahoo's own quote cap for both
          // names, to the dollar: TSM $2.068T, CLS $30.31B — the
          // cap every live recompute on this board already uses).
          // A field with no verified replacement is quarantined to
          // n/a rather than displayed impossible. TSM's statement
          // figures (TTM revenue, NTM revenue) are NOT affected:
          // fetchYahooValuations already converts them from TWD at
          // the Nov 13 gate's FX rate — cap and range were the two
          // fields still arriving unconverted.
          let marketCap = inst.market_cap ?? null;
          let week52High = inst.week_52_high ?? null;
          let week52Low = inst.week_52_low ?? null;
          const rangeImpossible =
            (week52Low != null && price < week52Low * 0.95) || (week52High != null && price > week52High * 1.05);
          if (rangeImpossible) {
            const yHi = anchorQuote?.week52High ?? null;
            const yLo = anchorQuote?.week52Low ?? null;
            const yahooRangeOk = yHi != null && yLo != null && price >= yLo && price <= yHi;
            week52High = yahooRangeOk ? yHi : null;
            week52Low = yahooRangeOk ? yLo : null;
            const shares = valMap.get(ticker)?.sharesOutstanding ?? priorStats.get(ticker)?.sharesOutstanding ?? null;
            marketCap = shares != null ? Math.round(shares * price) : null;
            const msg = `${ticker}: primary market cap / 52-week range inconsistent with its USD price — repaired from Yahoo USD quote fields`;
            if (!valuationQuarantines.includes(msg)) valuationQuarantines.push(msg);
            console.warn(`[valuation-gate] repaired ${msg}`);
          }

          // Extended-hours line for the session in progress,
          // measured against this name's regular price (display
          // only — nothing below reads it).
          const ext = resolveExtQuote(price, extYahoo.get(ticker), extCnbc.get(ticker), extFile.get(ticker), extSession, now);
          // Day change / prev close from the daily series only (see
          // dailySeriesBases): the provider's own change — and any
          // prevClose derived from it — is never the base. The
          // provider values survive only as the fallback for a
          // series too short to compute from.
          const bases = dailySeriesBases(points, price, now);
          const dayChange = bases ? Math.round((price - bases.changeBase) * 10000) / 10000 : (inst.change ?? null);
          const dayChangePercent = bases ? ((price - bases.changeBase) / bases.changeBase) * 100 : (inst.change_percent ?? null);
          const dayPrevClose = bases
            ? Math.round((ext ? bases.lastCompletedClose : bases.changeBase) * 100) / 100
            : inst.change != null
              ? Math.round((price - inst.change) * 100) / 100
              : null;
          const snap: Snapshot & { points: Bar[]; wkPoints: { date: string; close: number }[]; wkBars: Bar[]; moBars: Bar[] } = {
            ticker,
            name: inst.name,
            tier: TIER_OF.get(ticker) ?? 3,
            price,
            change: dayChange,
            changePercent: dayChangePercent,
            prevClose: dayPrevClose,
            dayHigh: inst.high ?? null,
            dayLow: inst.low ?? null,
            extPrice: ext?.price ?? null,
            extChangePercent: ext?.changePercent ?? null,
            extSession: ext?.session ?? null,
            extAsOf: ext?.asOf ?? null,
            beta: inst.beta ?? null,
            marketCap,
            week52High,
            week52Low,
            ema9: e9,
            ema21: e21,
            ema50: e50,
            ema9w,
            ema21w,
            bbUpper: bb?.upper ?? null,
            bbMid: bb?.mid ?? null,
            bbLower: bb?.lower ?? null,
            atr14: atr(points),
            rsi14: rsi(closes),
            sma200: lastOf(smaSeries(closes, 200)),
            ret12m: closes.length > 252 && closes[closes.length - 253]! > 0 ? ((closes[closes.length - 1]! - closes[closes.length - 253]!) / closes[closes.length - 253]!) * 100 : null,
            adx14: lastOf(adxSeries(points)),
            realisedVol: realisedVolPct(closes),
            // Valuation multiples: fresh Yahoo values win per field;
            // a field the source missed keeps the stored value, and
            // the trailing P/E falls back to the managed summary's
            // stated figure before going null.
            peTrailing: valMap.get(ticker)?.peTrailing ?? priorStats.get(ticker)?.peTrailing ?? summaryPe,
            peForward: valMap.get(ticker)?.peForward ?? priorStats.get(ticker)?.peForward ?? null,
            peg: valMap.get(ticker)?.peg ?? priorStats.get(ticker)?.peg ?? null,
            priceSales: valMap.get(ticker)?.priceSales ?? priorStats.get(ticker)?.priceSales ?? null,
            evSales: valMap.get(ticker)?.evSales ?? priorStats.get(ticker)?.evSales ?? null,
            evEbitda: valMap.get(ticker)?.evEbitda ?? priorStats.get(ticker)?.evEbitda ?? null,
            profitMargin: valMap.get(ticker)?.profitMargin ?? priorStats.get(ticker)?.profitMargin ?? null,
            revenueGrowth: valMap.get(ticker)?.revenueGrowth ?? priorStats.get(ticker)?.revenueGrowth ?? null,
            valuationAsOf: valMap.has(ticker) ? now.toISOString() : (priorStats.get(ticker)?.valuationAsOf ?? null),
            // Fundamentals anchor for the live recompute: fresh
            // values win per field; a missed field keeps the stored
            // fundamental so the live basis never degrades. When the
            // fresh set carries no anchor price (quote missed), the
            // stored multiples and the stored anchor belong to the
            // same older fetch and stay paired.
            valuationBasePrice: valMap.get(ticker)?.valuationBasePrice ?? (valMap.has(ticker) ? price : (priorStats.get(ticker)?.valuationBasePrice ?? null)),
            sharesOutstanding: valMap.get(ticker)?.sharesOutstanding ?? priorStats.get(ticker)?.sharesOutstanding ?? null,
            netDebt: valMap.get(ticker)?.netDebt ?? priorStats.get(ticker)?.netDebt ?? null,
            totalRevenue: valMap.get(ticker)?.totalRevenue ?? priorStats.get(ticker)?.totalRevenue ?? null,
            ebitda: valMap.get(ticker)?.ebitda ?? priorStats.get(ticker)?.ebitda ?? null,
            epsTtm: valMap.get(ticker)?.epsTtm ?? priorStats.get(ticker)?.epsTtm ?? null,
            epsForward: valMap.get(ticker)?.epsForward ?? priorStats.get(ticker)?.epsForward ?? null,
            evSalesForward: valMap.get(ticker)?.evSalesForward ?? priorStats.get(ticker)?.evSalesForward ?? null,
            priceSalesForward: valMap.get(ticker)?.priceSalesForward ?? priorStats.get(ticker)?.priceSalesForward ?? null,
            revenueForward: valMap.get(ticker)?.revenueForward ?? priorStats.get(ticker)?.revenueForward ?? null,
            evHistAvg: valMap.get(ticker)?.evHistAvg ?? priorStats.get(ticker)?.evHistAvg ?? null,
            evHistQuarters: valMap.get(ticker)?.evHistQuarters ?? priorStats.get(ticker)?.evHistQuarters ?? null,
            evHistSeries: valMap.get(ticker)?.evHistSeries ?? priorStats.get(ticker)?.evHistSeries ?? [],
            valuationLiveAt: now.toISOString(),
            ret3y,
            ret5d,
            ret1m: closes.length >= 22 ? ((closes[closes.length - 1]! - closes[closes.length - 22]!) / closes[closes.length - 22]!) * 100 : null,
            dist9: d9,
            dist21: d21,
            volRatio,
            candle: candlePattern(points),
            swingHigh20: swingHigh20 != null && Number.isFinite(swingHigh20) ? swingHigh20 : null,
            swingLow20: swingLow20 != null && Number.isFinite(swingLow20) ? swingLow20 : null,
            score: Math.round(score * 10) / 10,
            bullSignals,
            closes: closes.slice(-30),
            asOf: inst.as_of ?? now.toISOString(),
            points,
            wkPoints,
            wkBars,
            moBars,
          };
          await db
            .insert(schema.snapshots)
            .values({ ticker, payload: JSON.stringify(snap), asOf: now })
            .onConflictDoUpdate({ target: schema.snapshots.ticker, set: { payload: JSON.stringify(snap), asOf: now } });
          updated++;
        } catch {
          failed.push(ticker);
        }
      };

      // Batched parallel fetch — one call per ticker, chunks of 8.
      for (let i = 0; i < ALL_TICKERS.length; i += 8) {
        await Promise.all(ALL_TICKERS.slice(i, i + 8).map(fetchOne));
      }

      // Catalysts — sourced headlines, replaced wholesale. The search
      // windows are built from TODAY's month on every run: these
      // queries used to carry frozen November 2026 dates, so every
      // refresh re-fetched the same mid-November headlines and the
      // board's "Latest reporting" could never advance past Nov 17
      // (found 2026-11-26 — the recurring staleness behind "did you
      // fix everything from last night?"). Dated results older than
      // 21 days are dropped for the same reason: the panel is the
      // latest reporting or it is nothing.
      try {
        const monthYear = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "long", year: "numeric" }).format(new Date());
        const queries: { topic: string; q: string }[] = [
          { topic: "Earnings watch", q: `CoreWeave CRWV IREN Nebius earnings news ${monthYear}` },
          { topic: "Market catalysts", q: `stock market catalysts this week Fed CPI jobs earnings ${monthYear}` },
          { topic: "Fed / FOMC", q: `FOMC Federal Reserve rate decision outlook ${monthYear}` },
          { topic: "AI / neocloud", q: `IREN CoreWeave Nebius Applied Digital data center news ${monthYear}` },
        ];
        const rows: { topic: string; title: string; source: string | null; url: string | null; publishedAt: string | null }[] = [];
        const seen = new Set<string>();
        for (const { topic, q } of queries) {
          const res = await ctx.tool.web_search(q);
          let added = 0;
          for (const r of res.content.results) {
            if (added >= 4) break;
            if (!r.url || seen.has(r.url)) continue;
            const publishedAt = r.published_at ?? null;
            if (publishedAt) {
              const t = Date.parse(publishedAt);
              if (Number.isFinite(t) && Date.now() - t > 21 * 86400000) continue;
            }
            seen.add(r.url);
            rows.push({ topic, title: r.title, source: r.source ?? null, url: r.url, publishedAt });
            added++;
          }
        }
        if (rows.length) {
          await db.delete(schema.catalysts);
          await db.insert(schema.catalysts).values(rows.map((r) => ({ topic: r.topic, title: r.title, source: r.source, url: r.url, publishedAt: r.publishedAt })));
        }
      } catch {
        /* keep prior catalysts on search failure */
      }


      // Grades snapshot — regenerated by the paper trade's grading job at
      // ~07:39 / ~19:39 ET, just before this refresh runs. Read it fresh
      // every time; a missing or malformed file keeps the stored copy.
      await syncGradesSnapshot(ctx);

      // Live strategy track — the challenger track (now running #72)
      // updates weekdays ~16:05 ET; the 8pm refresh picks up that
      // day's state and the 8am refresh re-reads the same files. The
      // H3 ledger rides along for the benchmark line. Failures keep
      // the stored state.
      await syncStrategyTrack(ctx);

      // #33 parallel track — same pattern: its own job updates
      // status.json / ledger.csv in hybrid33-paper-trading/; failures
      // keep the stored state.
      await syncHybrid33Track(ctx);

      // C5-V3 forward track (completed grades) — same pattern: its own
      // job updates status.json / ledger.csv; failures keep the stored
      // state.
      await syncC5v3Track(ctx);

      // DeepMatter Desk tracker — the tracker cron appends its snapshot
      // each weekday evening (~19:39 ET); the 8pm refresh picks it up
      // and the 8am refresh re-reads the same files. A missing or
      // unreadable latest.json keeps the stored doc.
      await syncDeskSnapshot(ctx);

      const logNote =
        [
          failed.length ? `failed: ${failed.join(",")}` : null,
          valuationQuarantines.length ? `valuation gate: ${valuationQuarantines.slice(0, 6).join(" · ")}` : null,
        ]
          .filter(Boolean)
          .join(" | ") || null;
      await db.insert(schema.refreshLog).values({ at: now, okCount: updated, failCount: failed.length, note: logNote });
      const oldLogs = await db.select().from(schema.refreshLog).orderBy(asc(schema.refreshLog.id));
      if (oldLogs.length > 50) {
        for (const row of oldLogs.slice(0, oldLogs.length - 50)) {
          await db.delete(schema.refreshLog).where(eq(schema.refreshLog.id, row.id));
        }
      }
      ctx.invalidateQueries();
      return { ok: failed.length < ALL_TICKERS.length, updated, failed, refreshedAt: now.toISOString() };
    },
  }),

  refreshSources: defineAction({
    description: "Sources-only freshness sync for the open dashboard (Ani's 2026-11-12 rule: nothing stale at any time): re-reads every file-backed source — the Desk tracker (latest.json + snapshots.jsonl + baseline), the completed-grades snapshot (grades.json), the daily sleeve markers, the per-name grade-action history, the #72 live strategy track (challenger status.json/ledger.csv + H3 benchmark ledger), the #33 parallel track (hybrid33 status.json/ledger.csv), the C5-V3 track and the per-ticker earnings dates file (earnings_dates.json — each watchlist name's next report date) — and replaces the stored docs, so the Desk grades, Today panel, paper tracks, chart markers and earnings strip follow their source files within one poll cycle instead of waiting for the 8am/8pm full refresh. No quote fetches, no web search, no recomputation; each sync keeps the previously stored doc when its source file is missing or malformed. The client polls this every 3 minutes while the dashboard is open and visible, at any market state, and immediately when the tab becomes visible again.",
    request: z.object({}),
    response: refreshSourcesResponse,
    privileged: [privileged.readGradesSnapshot, privileged.readGradeMarkers, privileged.readGradeActionsHistory, privileged.readChallengerTrack, privileged.readHybrid33Track, privileged.readH3Ledger, privileged.readC5v3Track, privileged.readDeskTracking, privileged.readEarningsDates],
    async handler(ctx): Promise<z.infer<typeof refreshSourcesResponse>> {
      await syncGradesSnapshot(ctx);
      await syncGradeMarkers(ctx);
      await syncGradeActionsHistory(ctx);
      await syncStrategyTrack(ctx);
      await syncHybrid33Track(ctx);
      await syncC5v3Track(ctx);
      await syncDeskSnapshot(ctx);
      await syncEarningsDates(ctx, true);
      const desk = await loadDesk(ctx);
      return { ok: true, refreshedAt: new Date().toISOString(), deskCapturedAt: desk?.capturedAt ?? null };
    },
  }),

  refreshPrices: defineAction({
    description: "Prices + live valuations update for the open dashboard during market and extended hours: re-fetches the current quote for every watchlist ticker and updates price, day change, prev close, day high/low and as-of in the stored snapshots, AND recomputes every price-driven valuation multiple (P/E, forward P/E, PEG, P/S, EV / fwd sales and forward P/S on NTM consensus revenue, EV/Sales, EV/EBITDA) and market cap from that live price over the stored fundamentals (shares, net debt, TTM revenue/EBITDA, EPS, NTM consensus revenue) captured at the last full refresh — so multiples, sector medians and CHEAP/RICH verdicts move on the same 90-second poll as prices (plus a 'live prices' refresh-log row so the board's Updated time advances). The fundamentals themselves (valuationAsOf) change only at the full refresh. Quote source is ctx.tool.finance_ticker with a Yahoo Finance chart-API fallback for symbols its resolver misses; a ticker is reported failed only when both sources miss. Day change, change % and prev close are never taken from the quote: all three are derived from the stored daily series via dailySeriesBases (the prior regular close — the zones file's last_close value — as the one base for every surface; the provider's change field and any prevClose derived from it proved a full session stale on 2026-12-06). It also maintains each snapshot's extended-hours line (extPrice / extChangePercent / extSession / extAsOf): the latest trade of whichever extended session is in progress — pre-market 04:00–09:30, after-hours 16:00–20:00, overnight 20:00–04:00 ET — from Yahoo Finance's v7 quote pre/post-market fields for pre-market / after-hours (CNBC's quote API as their fallback; each print accepted only when its own regular close coheres with the board's fresh price), and for the overnight session from the overnight price writer's file (hidden_files/overnight-prices.json, read through the privileged layer — the file is the only overnight source, so a missing file or entry stores no overnight line), stored only when the trade's / read's own timestamp falls inside the live session and cleared otherwise; the line is display context only and no decision reads it. Never recomputes technicals, grades, the paper trade, the catalyst guard, risk or holdings — those change only on the full refreshDashboard (8am/8pm schedule + Refresh button). The client polls this about every 90 seconds while the market is open or in any extended session (pre-market / after-hours / overnight); it is not scheduled.",
    request: z.object({}),
    response: z.object({ ok: z.boolean(), updated: z.number(), failed: z.array(z.string()), refreshedAt: z.string() }),
    privileged: [privileged.readOvernightPrices],
    async handler(ctx) {
      const db = ctx.db<typeof schema>();
      const rows = await db.select().from(schema.snapshots);
      const stored = new Map(rows.map((r) => [r.ticker, r.payload]));
      const failed: string[] = [];
      let updated = 0;
      const now = new Date();
      // Extended-hours line (see the extended-hours block above):
      // the session in progress is resolved once per poll and the
      // source batches (Yahoo pre/post fields, CNBC extended
      // quotes) are fetched once, shared by every ticker — in the
      // overnight session the writer's file is read once instead.
      // Outside
      // the extended sessions every ticker's ext fields are cleared
      // below, so a finished session's line can never linger into
      // the regular session or the weekend.
      const extSession = extSessionOf(now);
      const extLive = extSession === "pre" || extSession === "post";
      const extYahoo = extLive ? await fetchYahooExtended(ALL_TICKERS) : new Map<string, YahooExt>();
      const extCnbc = extLive ? await fetchCnbcExtended(ALL_TICKERS) : new Map<string, CnbcExt>();
      const extFile = extSession === "overnight" ? await loadOvernightFileQuotes(ctx, now) : new Map<string, OvernightFileQuote>();
      const fetchOne = async (ticker: string): Promise<void> => {
        const text = stored.get(ticker);
        if (text == null) return; // no snapshot yet — the full refresh creates it
        try {
          // Managed provider first; when its resolver misses the symbol
          // (the 2026-11-09 QQQ/MU/SPY/… outage) the Yahoo chart-API
          // fallback supplies the live quote. A ticker lands in
          // `failed` — and shows as "not updating" — only when BOTH
          // sources miss.
          type QuoteShape = { price: number; change: number | null; changePercent: number | null; high: number | null; low: number | null; asOf: string | null };
          let quote: QuoteShape | null = null;
          const payload = JSON.parse(text) as Record<string, unknown>;
          const res = await ctx.tool.finance_ticker(ticker, { interval: "1d" });
          const inst = res.content.instrument;
          // Identity guard (see primaryLooksWrong): a primary whose
          // name brands it a wrapper/namesake, or whose price sits far
          // outside the stored 52-week range of the real instrument,
          // is a wrong-instrument match — Yahoo serves the quote.
          let usePrimary = false;
          if (inst && inst.price != null && !primaryLooksWrong(inst.name)) {
            const wHi = typeof payload.week52High === "number" ? payload.week52High : null;
            const wLo = typeof payload.week52Low === "number" ? payload.week52Low : null;
            usePrimary = !(wHi != null && wLo != null && (inst.price > wHi * 1.6 || inst.price < wLo * 0.55));
          }
          if (usePrimary && inst && inst.price != null) {
            quote = { price: inst.price, change: inst.change ?? null, changePercent: inst.change_percent ?? null, high: inst.high ?? null, low: inst.low ?? null, asOf: inst.as_of ?? null };
          } else {
            const y = await fetchYahoo(ticker, "1d", "5d");
            if (y) quote = { price: y.price, change: y.change, changePercent: y.changePercent, high: y.high, low: y.low, asOf: y.asOf };
          }
          if (!quote) {
            failed.push(ticker);
            return;
          }
          // Mutate the quote fields on the stored payload, plus the
          // live-recomputed valuation multiples (from the stored
          // fundamentals — see liveValuationPatch): market cap and
          // every price-driven multiple follow this fresh price, so
          // the sector read moves with the poll. Points, EMAs,
          // grades inputs, the fundamentals themselves and
          // valuationAsOf stay exactly as the last full refresh left
          // them.
          const liveVal = liveValuationPatch(payload, quote.price, quote.asOf ?? now.toISOString());
          // The extended-hours line for the session in progress,
          // measured against this fresh regular price; null (cleared)
          // outside the extended sessions or before the name's first
          // trade in the live one. Display only — the quote fields
          // below and every decision downstream stay on the regular
          // session's price. Resolved first because the stored
          // prevClose base depends on whether this name carries a
          // live extended print (see dailySeriesBases).
          const ext = resolveExtQuote(quote.price, extYahoo.get(ticker), extCnbc.get(ticker), extFile.get(ticker), extSession, now);
          // Day change / prev close from the stored daily series
          // only (see dailySeriesBases): the quote's own change —
          // and any prevClose derived from it — is never the base.
          // The quote values survive only as the fallback for a
          // stored series too short to compute from.
          const storedPoints = Array.isArray(payload.points) ? (payload.points as Bar[]) : [];
          const bases = dailySeriesBases(storedPoints, quote.price, now);
          payload.price = quote.price;
          payload.change = bases ? Math.round((quote.price - bases.changeBase) * 10000) / 10000 : quote.change;
          payload.changePercent = bases ? ((quote.price - bases.changeBase) / bases.changeBase) * 100 : quote.changePercent;
          payload.prevClose = bases
            ? Math.round((ext ? bases.lastCompletedClose : bases.changeBase) * 100) / 100
            : quote.change != null
              ? Math.round((quote.price - quote.change) * 100) / 100
              : (payload.prevClose ?? null);
          payload.dayHigh = quote.high;
          payload.dayLow = quote.low;
          payload.asOf = quote.asOf ?? now.toISOString();
          payload.extPrice = ext?.price ?? null;
          payload.extChangePercent = ext?.changePercent ?? null;
          payload.extSession = ext?.session ?? null;
          payload.extAsOf = ext?.asOf ?? null;
          Object.assign(payload, liveVal);
          await db.update(schema.snapshots).set({ payload: JSON.stringify(payload), asOf: now }).where(eq(schema.snapshots.ticker, ticker));
          updated++;
        } catch {
          failed.push(ticker);
        }
      };
      // Same batched-parallel shape as the full refresh: one call per
      // ticker, chunks of 8.
      for (let i = 0; i < ALL_TICKERS.length; i += 8) {
        await Promise.all(ALL_TICKERS.slice(i, i + 8).map(fetchOne));
      }
      // One sequential retry pass for whatever failed — a transient
      // resolver miss on one poll should not leave a price stale for a
      // whole interval. Tickers still failing after the retry are
      // reported in `failed` and the client surfaces them as not
      // updating instead of claiming them live.
      if (failed.length > 0) {
        const retry = [...failed];
        failed.length = 0;
        for (const ticker of retry) {
          await fetchOne(ticker);
        }
      }
      if (updated > 0) {
        await db.insert(schema.refreshLog).values({ at: now, okCount: updated, failCount: failed.length, note: "live prices" });
      }
      return { ok: updated > 0, updated, failed, refreshedAt: now.toISOString() };
    },
  }),
} satisfies ActionsModule;
