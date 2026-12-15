// Snapshot/settings/level schemas, shared verbatim by artifact server and desk.
import { z } from "zod";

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
export const levelSchema = z.object({ label: z.string(), price: z.number(), kind: z.string(), priceHi: z.number().optional() });
export type Level = z.infer<typeof levelSchema>;

export const pointSchema = z.object({
  date: z.string(),
  open: z.number().nullable(),
  high: z.number().nullable(),
  low: z.number().nullable(),
  close: z.number().nullable(),
  volume: z.number().nullable(),
});
export type Bar = z.infer<typeof pointSchema>;

export const snapshotSchema = z.object({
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
  // Price / book (2026-12-15 audit): the bank metric beside forward
  // P/E for JPM. Yahoo defaultKeyStatistics priceToBook, live-scaled
  // with price like the P/E family; null when absent, never invented.
  priceBook: z.number().nullable().default(null),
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
export type Snapshot = z.infer<typeof snapshotSchema>;

export const settingsSchema = z.object({
  ticker: z.string(),
  shares: z.number().nullable(),
  entryPrice: z.number().nullable(),
  levels: z.array(levelSchema),
  // Today-panel position note (see ticker_settings.note). `.default`
  // keeps settings payloads written before the note columns parseable.
  note: z.string().nullable().default(null),
  noteUntil: z.string().nullable().default(null),
});

export type Settings = z.infer<typeof settingsSchema>;
export const actionableSchema = z.object({
  headline: z.string(),
  strength: z.string(),
  lines: z.array(z.string()),
});
