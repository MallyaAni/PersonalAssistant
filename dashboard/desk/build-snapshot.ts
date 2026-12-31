// Desk snapshot builder: reads the SAME source files the artifact
// server reads through its privileged layer, fetches market data the
// SAME way the artifact refresh does (Yahoo chart bars + v7 quote +
// quoteSummary valuations via shared/compose), composes the dashboard
// payload with the SAME shared composition functions, and writes
// site/snapshot.json (schema v3). Rendering is the shared
// DashboardApp; this file is data only. Holdings are included only
// because the desk sits behind Cloudflare Access (Ani-only); site/ is
// gitignored and never committed.
//
// Source honesty: every snapshot field is filled from a real source
// or left null with a recorded reason in nullReasons (parity asserts
// populated-or-honest-null for all 60 tickers, no sampling). The
// data/prices CSVs are stale (last bar 2026-11-06 vs zones as_of
// 2026-12-11) and are deliberately NOT used; Yahoo chart bars are
// the builder's bar source, same fallback the artifact uses, with a
// gitignored cache (site/.desk-cache.json) so a transient Yahoo miss
// never blanks a field that was filled before.

import { mkdir, readFile, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { join } from "node:path";
import {
  ALL_TICKERS,
  MAJOR_EVENT_SEEDS,
  TIER_OF,
  applyLiveValuation,
  betaVsBenchmark,
  buildActionQueue,
  buildBuyCandidates,
  buildCatalystTimeline,
  buildDecisionStrip,
  buildDeskDoc,
  displayGradeChangeWhy,
  deriveHistoryGradeChanges,
  deriveGradeTimeline,
  DESK_BASELINE_DATE,
  deskDocSchema,
  mergeDeskHistory,
  isCompletedGradeRun,
  buildGuard,
  buildMajorEvents,
  buildPeerGroups,
  buildRotation,
  buildStatusPill,
  buildTechnicals,
  buildToday,
  buildZonesTrendlinesPayload,
  dailySeriesBases,
  dedupePeriodBars,
  enrichSleeveMarkers,
  extSessionOf,
  fetchCnbcExtended,
  fetchYahoo,
  fetchYahooExtended,
  fetchYahooIntraday,
  sessionVwap,
  fetchYahooQuotes,
  fetchYahooValuations,
  fmtDateFull,
  mergeEarnings,
  parseC5v3Track,
  parseCatalystCalendar,
  parseDailyGrades,
  parseDestinationFires,
  parseGradeActionsHistoryFile,
  parseGradeMarkersFile,
  parseGradesFile,
  parseHeldTickers,
  parseHoldingsPositions,
  parseHybrid33Track,
  parseOvernightPrices,
  parsePositionDetails,
  parseRiskTransferDoc,
  liveRiskTransfers,
  parseAnalystStates,
  parseScenarioLog,
  parseStrategyTrack,
  regimeOnOf,
  parseVerifiedEarnings,
  parseVerifiedEarningsFull,
  parseVwapHookState,
  buildPositionHeaders,
  dailySwing,
  buildPositionsList,
  parseZonesFile,
  pickToneRecord,
  resolveExtQuote,
  resolveRegularPrice,
  seededSettings,
  shortCompanyName,
  todayET,
  type Bar,
  type EarningsRow,
  type QuoteData,
  type Snapshot,
  type ValuationData,
  type YahooQuoteRow,
} from "../shared/compose";
import type { DashboardData } from "../shared/api";

const GOAL = join(homedir(), "workspace/goals/daily-end-of-day-stock-analysis");
const FILES = join(GOAL, "files");
const HIDDEN = join(GOAL, "hidden_files");
const OUT = join(homedir(), "workspace/stock-system/site");
const CACHE_PATH = join(OUT, ".desk-cache.json");
const VALUATION_TTL_MS = 4 * 60 * 60 * 1000;

async function readOptional(path: string): Promise<string | null> {
  try {
    return await readFile(path, "utf8");
  } catch {
    return null;
  }
}
const readRequired = (path: string) => readFile(path, "utf8");

type Snap = DashboardData["snapshots"][number];

function emptySnapshot(ticker: string): Snap {
  return {
    ticker, name: ticker, tier: TIER_OF.get(ticker) ?? 3,
    price: null, change: null, changePercent: null, prevClose: null,
    dayHigh: null, dayLow: null,
    extPrice: null, extChangePercent: null, extSession: null, extAsOf: null,
    beta: null, marketCap: null, week52High: null, week52Low: null,
    ema9: null, ema21: null, ema50: null, ema9w: null, ema21w: null,
    bbUpper: null, bbMid: null, bbLower: null, atr14: null, rsi14: null,
    sma200: null, ret12m: null, ret3y: null, adx14: null, realisedVol: null,
    peTrailing: null, peForward: null, peg: null, priceSales: null,
    evSales: null, evEbitda: null, priceBook: null, profitMargin: null, revenueGrowth: null,
    valuationAsOf: null, valuationBasePrice: null, sharesOutstanding: null,
    netDebt: null, totalRevenue: null, ebitda: null, epsTtm: null,
    epsForward: null, valuationLiveAt: null,
    evSalesForward: null, priceSalesForward: null, revenueForward: null,
    evHistAvg: null, evHistQuarters: null, evHistSeries: [],
    ret5d: null, ret1m: null, dist9: null, dist21: null, volRatio: null,
    candle: null, swingHigh20: null, swingLow20: null,
    score: 0, bullSignals: 0, closes: [], asOf: null,
  };
}

const now = new Date();
const today = todayET(now);
const gradesContent = await readRequired(join(FILES, "h3-paper-trading/grades.json"));
const zonesContent = await readRequired(join(FILES, "zones_trendlines.json"));
const holdingsContent = await readRequired(join(HIDDEN, "current-holdings.json"));
const earningsVerifiedContent = await readRequired(join(FILES, "data/earnings_verified.json"));

const gradesRaw = JSON.parse(gradesContent) as Record<string, unknown>;
const zonesRaw = JSON.parse(zonesContent) as { generated_at?: string; tickers: Record<string, Record<string, unknown>> };
const holdingsRaw = JSON.parse(holdingsContent) as { updated_at?: string; position_details?: Record<string, Record<string, unknown>> };
const dailyGrades = (gradesRaw["daily_grades"] as Array<Record<string, unknown>> | undefined) ?? [];
const gradeByTicker = new Map(dailyGrades.map((d) => [String(d["ticker"]).toUpperCase(), d]));
const latestClose = typeof gradesRaw["latest_close"] === "string" ? (gradesRaw["latest_close"] as string) : null;

// --- Legacy parity fields (rows/decisions/holdings/catalysts) ---
const rows = [...dailyGrades]
  .sort((a, b) => Number(b["conviction"] ?? 0) - Number(a["conviction"] ?? 0))
  .map((d) => {
    const ticker = String(d["ticker"]);
    const t = zonesRaw.tickers[ticker] ?? {};
    return {
      ticker, grade: d["grade"] ?? null, prior_grade: d["prior_grade"] ?? null,
      grade_change_why: displayGradeChangeWhy(d["grade_change_why"] as string | null | undefined),
      conviction: d["conviction"] ?? null, action: d["action"] ?? null,
      stances: d["stances"] ?? null, veto_cap: d["veto_cap"] ?? null,
      reasons: d["reasons"] ?? null, close: t["last_close"] ?? null,
      close_as_of: t["as_of"] ?? null, atr14: t["atr14"] ?? null,
      support_zones: t["support_zones"] ?? [], resistance_zones: t["resistance_zones"] ?? [],
      pivots_day: t["pivots_day"] ?? null, targets: t["targets"] ?? null,
    };
  });

const earningsRaw = JSON.parse(earningsVerifiedContent) as Record<string, Array<Record<string, unknown>>>;
const catalysts: { ticker: string; date: string; timing: string | null }[] = [];
for (const [ticker, list] of Object.entries(earningsRaw)) {
  if (ticker.startsWith("_") || !Array.isArray(list)) continue;
  for (const e of list) {
    const date = String(e["date"] ?? "");
    if (date >= today) catalysts.push({ ticker, date, timing: (e["timing"] as string | null) ?? null });
  }
}
catalysts.sort((a, b) => a.date.localeCompare(b.date) || a.ticker.localeCompare(b.ticker));

const holdings: Record<string, unknown>[] = [];
for (const [ticker, p] of Object.entries(holdingsRaw.position_details ?? {})) {
  if (ticker.startsWith("_") || p["kind"] === "none") continue;
  const close = (zonesRaw.tickers[ticker]?.["last_close"] as number | undefined) ?? null;
  if (p["kind"] === "shares") {
    const shares = Number(p["shares"]);
    holdings.push({ ticker, kind: "shares", shares, accounts: p["accounts"] ?? null, close, value: close != null ? Math.round(shares * close * 100) / 100 : null });
  } else {
    holdings.push({ ticker, kind: p["kind"] ?? null, contracts: p["contracts"] ?? null, strike: p["strike"] ?? null, expiry: p["expiry"] ?? null, close });
  }
}
const heldSet = new Set(holdings.map((h) => String(h["ticker"])));
const decisions = rows.filter((r) => heldSet.has(r.ticker) || (r.action != null && r.action !== "Wait")).map((r) => r.ticker);
const gradeChanges = rows
  .filter((r) => r.prior_grade != null && r.prior_grade !== r.grade)
  .map((r) => ({
    ticker: r.ticker,
    from: r.prior_grade,
    to: r.grade,
    // Same why the dashboard banner and the alert show (Ani,
    // 2026-12-22); null when the grades file predates stored prior
    // factor data — the change then shows with no why clause,
    // never unavailable wording.
    why: displayGradeChangeWhy(r.grade_change_why as string | null),
  }));

// --- Shared composition inputs (same parsers as artifact server) ---
const zonesFile = parseZonesFile(zonesContent);
let grades = parseGradesFile(gradesContent);
// Completed grades only (2026-12-15 META fix, desk parity with the
// artifact's syncGradesSnapshot): a provisional intraday
// regeneration never replaces the last completed published grades
// payload / detail grade inputs. buildDeskDoc already ignores the
// provisional daily rows for grades/transitions.
const gradesCompleted = isCompletedGradeRun(
  typeof gradesRaw["generated_at"] === "string" ? (gradesRaw["generated_at"] as string) : null,
  latestClose,
);
let prevDetailGrades: Record<string, unknown> | null = null;
if (!gradesCompleted) grades = null; // refilled from the previous publish below, when one exists
const held = parseHeldTickers(holdingsContent);
const { individual: positions, cash } = parseHoldingsPositions(holdingsContent);
const positionDetails = parsePositionDetails(holdingsContent);

const riskContent = await readOptional(join(HIDDEN, "risk-transfer-state.json"));
const riskDoc = riskContent ? parseRiskTransferDoc(riskContent) : null;
// Live arms only (2026-12-29): trim-to-CASH is a hold, expired/
// undated is not an instruction — strips and the stored compose
// inputs carry nothing else, so no surface can print "→ CASH".
const guardAtBuild = buildGuard({
  majorRows: MAJOR_EVENT_SEEDS,
  vixyChangePercent: null, qqqPrice: null, qqqSma200: null, now,
});
const transfers = new Map(
  liveRiskTransfers(riskDoc, todayET(now), { guardActive: guardAtBuild.eventActive, zonesFile })
    .map((t) => [t.source, { dest: t.dest, pct: t.pct }]),
);
const vwapContent = await readOptional(join(homedir(), "hooks/state/iren-vwap-fade-alerts.json"));
const vwapState = vwapContent ? parseVwapHookState(vwapContent) : null;
const destContent = await readOptional(join(homedir(), "hooks/state/risk-transfer-destination-alerts.json"));
const destinationFires = destContent ? parseDestinationFires(destContent, riskDoc?.asOf ?? null) : [];
const calendarContent = await readOptional(join(FILES, "h3-paper-trading/catalyst_calendar.json"));
const macroCal = calendarContent ? parseCatalystCalendar(calendarContent) : { fomc: [], cpi: [], jobs: [], ppi: [] };
const verifiedEarnings = parseVerifiedEarnings(earningsVerifiedContent);
const verifiedFull = parseVerifiedEarningsFull(earningsVerifiedContent);

const strategyStatus = await readOptional(join(FILES, "challenger-paper-trading/status.json"));
const strategyLedger = await readOptional(join(FILES, "challenger-paper-trading/ledger.csv"));
const h3Ledger = await readOptional(join(FILES, "h3-paper-trading/ledger.csv"));
const strategyTrack = strategyStatus && strategyLedger ? parseStrategyTrack(strategyStatus, strategyLedger, h3Ledger) : null;
const hybridStatus = await readOptional(join(FILES, "hybrid33-paper-trading/status.json"));
const hybridLedger = await readOptional(join(FILES, "hybrid33-paper-trading/ledger.csv"));
const hybrid33Track = hybridStatus && hybridLedger ? parseHybrid33Track(hybridStatus, hybridLedger) : null;
const c5Status = await readOptional(join(FILES, "c5v3-paper-trading/status.json"));
const c5Ledger = await readOptional(join(FILES, "c5v3-paper-trading/ledger.csv"));
const c5v3Track = c5Status && c5Ledger ? parseC5v3Track(c5Status, c5Ledger) : null;

const deskLatest = await readOptional(join(HIDDEN, "deepmatter-tracking/latest.json"));
const deskHistory = await readOptional(join(HIDDEN, "deepmatter-tracking/snapshots.jsonl"));
const deskBaseline = await readOptional(join(HIDDEN, "deepmatter-tracking/snapshots-baseline-2026-11-11.json"));
const deskBuilt = deskLatest ? buildDeskDoc(deskLatest, deskHistory, deskBaseline, parseDailyGrades(gradesContent)) : null;
// Accumulate recorded grade history across publishes, exactly as the
// artifact accumulates across syncs (mergeDeskHistory, 2026-12-15):
// the previous published snapshot's Desk doc is the prior record, so
// a merged name's transition/tenure survives past the one run that
// revealed it on both surfaces.
let desk = deskBuilt;
if (deskBuilt) {
  try {
    const prevRaw = await readOptional(join(OUT, "snapshot.json"));
    const prevSnap = prevRaw ? JSON.parse(prevRaw) : null;
    const prevDesk = prevSnap ? deskDocSchema.safeParse(prevSnap?.dashboard?.desk) : null;
    if (prevDesk?.success) desk = mergeDeskHistory(prevDesk.data, deskBuilt);
    if (!gradesCompleted) {
      grades = prevSnap?.dashboard?.grades ?? null;
      prevDetailGrades = prevSnap?.detailInputs ?? null;
    }
  } catch { /* no usable previous snapshot — the fresh doc stands */ }
}

// --- Earnings rows: earnings_dates next date per ticker (artifact
// syncEarningsDates) merged with company-verified future dates. ---
const earnRows: EarningsRow[] = [];
{
  const seen = new Set<string>();
  const datesContent = await readOptional(join(FILES, "data/earnings_dates.json"));
  if (datesContent) {
    try {
      const raw = JSON.parse(datesContent) as Record<string, { dates?: unknown }>;
      for (const ticker of ALL_TICKERS) {
        const dates = raw[ticker]?.dates;
        if (!Array.isArray(dates)) continue;
        const next = dates.filter((d): d is string => typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d) && d >= today).sort()[0];
        if (!next) continue;
        earnRows.push({ ticker, eventDate: next, label: fmtDateFull(next) });
        seen.add(`${ticker}|${next}`);
      }
    } catch { /* malformed file: verified rows below still serve */ }
  }
  for (const e of verifiedFull) {
    if (e.date < today || seen.has(`${e.ticker}|${e.date}`)) continue;
    earnRows.push({ ticker: e.ticker, eventDate: e.date, label: fmtDateFull(e.date) });
  }
  earnRows.sort((a, b) => a.eventDate.localeCompare(b.eventDate));
}

// --- Rich-flag fallback/cross-check (EV/fwd sales written nightly
// from the dashboard payload; valuation-sources.json registry). ---
interface RichFlag { date: string; evFwd: number; peerMedian: number | null; close: number | null }
const richFlag = new Map<string, RichFlag>();
{
  const csv = await readOptional(join(FILES, "valuation-forward/rich-flag-log.csv"));
  if (csv) {
    const lines = csv.trim().split("\n");
    const head = lines[0]!.split(",").map((h) => h.trim());
    const ix = (n: string) => head.indexOf(n);
    for (const line of lines.slice(1)) {
      const c = line.split(",");
      const ticker = c[ix("ticker")]?.trim().toUpperCase();
      const date = c[ix("date")]?.trim();
      const ev = Number(c[ix("ev_fwd_sales")]);
      if (!ticker || !date || !Number.isFinite(ev)) continue;
      const prev = richFlag.get(ticker);
      if (!prev || date > prev.date) {
        richFlag.set(ticker, {
          date, evFwd: ev,
          peerMedian: Number.isFinite(Number(c[ix("peer_median")])) ? Number(c[ix("peer_median")]) : null,
          close: Number.isFinite(Number(c[ix("close")])) ? Number(c[ix("close")]) : null,
        });
      }
    }
  }
}

// --- Market data fetch with cache fallback ---
interface DeskCache {
  charts: Record<string, { fetchedAt: string; data: QuoteData }>;
  weekly: Record<string, { fetchedAt: string; points: Bar[] }>;
  quotes: Record<string, { fetchedAt: string; row: YahooQuoteRow }>;
  valuations: Record<string, { fetchedAt: string; data: ValuationData }>;
}
let cache: DeskCache = { charts: {}, weekly: {}, quotes: {}, valuations: {} };
try {
  const raw = JSON.parse(await readFile(CACHE_PATH, "utf8")) as Partial<DeskCache>;
  cache = { charts: raw.charts ?? {}, weekly: raw.weekly ?? {}, quotes: raw.quotes ?? {}, valuations: raw.valuations ?? {} };
} catch { /* first run */ }

async function batched<T>(items: string[], size: number, fn: (t: string) => Promise<T>): Promise<Map<string, T>> {
  const out = new Map<string, T>();
  for (let i = 0; i < items.length; i += size) {
    const chunk = items.slice(i, i + size);
    const settled = await Promise.allSettled(chunk.map(async (t) => ({ t, v: await fn(t) })));
    for (const s of settled) if (s.status === "fulfilled") out.set(s.value.t, s.value.v);
  }
  return out;
}

const chartFetch = await batched(ALL_TICKERS, 8, (t) => fetchYahoo(t, "1d", "2y"));
const charts = new Map<string, QuoteData>();
const chartSource = new Map<string, string>();
for (const t of ALL_TICKERS) {
  const fresh = chartFetch.get(t);
  if (fresh && fresh.points.length > 0) {
    charts.set(t, fresh);
    chartSource.set(t, `yahoo-chart ${now.toISOString()}`);
    cache.charts[t] = { fetchedAt: now.toISOString(), data: fresh };
  } else if (cache.charts[t]) {
    charts.set(t, cache.charts[t]!.data);
    chartSource.set(t, `yahoo-chart cache ${cache.charts[t]!.fetchedAt}`);
  }
}
// Real weekly bars for IREN/QQQ only (artifact refresh mirror).
const weeklyPoints = new Map<string, Bar[]>();
for (const t of ["IREN", "QQQ"]) {
  const fresh = await fetchYahoo(t, "1wk", "10y").catch(() => null);
  if (fresh && fresh.points.length > 0) {
    const pts = dedupePeriodBars(fresh.points);
    weeklyPoints.set(t, pts);
    cache.weekly[t] = { fetchedAt: now.toISOString(), points: pts };
  } else if (cache.weekly[t]) weeklyPoints.set(t, cache.weekly[t]!.points);
}

const quoteFetch = await fetchYahooQuotes(ALL_TICKERS).catch(() => new Map<string, YahooQuoteRow>());
const quotes = new Map<string, YahooQuoteRow>();
for (const t of ALL_TICKERS) {
  const fresh = quoteFetch.get(t);
  if (fresh) {
    quotes.set(t, fresh);
    cache.quotes[t] = { fetchedAt: now.toISOString(), row: fresh };
  } else if (cache.quotes[t]) quotes.set(t, cache.quotes[t]!.row);
}

const valuationStale = ALL_TICKERS.some((t) => {
  const c = cache.valuations[t];
  return !c || now.getTime() - Date.parse(c.fetchedAt) > VALUATION_TTL_MS;
});
const valuationFetch = valuationStale
  ? await fetchYahooValuations(ALL_TICKERS).catch(() => new Map<string, ValuationData>())
  : new Map<string, ValuationData>();
const valuations = new Map<string, { data: ValuationData; fetchedAt: string; fresh: boolean }>();
for (const t of ALL_TICKERS) {
  const fresh = valuationFetch.get(t);
  if (fresh) {
    valuations.set(t, { data: fresh, fetchedAt: now.toISOString(), fresh: true });
    cache.valuations[t] = { fetchedAt: now.toISOString(), data: fresh };
  } else if (cache.valuations[t]) {
    valuations.set(t, { data: cache.valuations[t]!.data, fetchedAt: cache.valuations[t]!.fetchedAt, fresh: false });
  }
}

// Extended-session quotes (only when a session is live).
const session = extSessionOf(now);
const yahooExt = session === "pre" || session === "post" ? await fetchYahooExtended(ALL_TICKERS).catch(() => new Map()) : new Map();
const cnbcExt = session === "pre" || session === "post" ? await fetchCnbcExtended(ALL_TICKERS).catch(() => new Map()) : new Map();
const overnightContent = session === "overnight" ? await readOptional(join(HIDDEN, "overnight-prices.json")) : null;
const overnight = overnightContent ? parseOvernightPrices(overnightContent, now) : new Map();

// --- Compose snapshots ---
const qqqPoints = charts.get("QQQ")?.points ?? [];
const nullReasons: Record<string, Record<string, string>> = {};
const sourceNotes: Record<string, Record<string, string>> = {};

const completedCloses: Record<string, { date: string; close: number }> = {};
const snapshots: Snap[] = ALL_TICKERS.map((ticker) => {
  const snap = emptySnapshot(ticker);
  const chart = charts.get(ticker);
  const quote = quotes.get(ticker);
  const zonesEntry = zonesFile?.tickers.get(ticker);
  const points = chart?.points ?? [];
  // One regular-price resolution for both surfaces (2026-12-16 CLS
  // parity failure): outside the regular session the price is the
  // last COMPLETED bar close, never the zones file's last_close when
  // the zones run lags the market (Dec 14 zones reverted CLS to
  // $201.17 after its Dec 16 close at $229.98 and rescaled its
  // EV/fwd sales to 0.56 vs rich-flag 0.67).
  const resolved = resolveRegularPrice({
    points,
    quotePrice: quote?.price ?? null,
    chartPrice: chart?.price ?? null,
    zonesEntry: zonesEntry ? { as_of: zonesEntry.as_of, last_close: zonesEntry.last_close } : null,
    now,
  });
  const price = resolved.price;
  if (resolved.completedDate != null && resolved.completedClose != null)
    completedCloses[ticker] = { date: resolved.completedDate, close: resolved.completedClose };
  snap.price = price;
  snap.name = quote?.name ?? chart?.name ?? ticker;
  snap.dayHigh = quote?.dayHigh ?? chart?.high ?? null;
  snap.dayLow = quote?.dayLow ?? chart?.low ?? null;
  snap.week52High = quote?.week52High ?? chart?.week52High ?? null;
  snap.week52Low = quote?.week52Low ?? chart?.week52Low ?? null;
  snap.marketCap = quote?.marketCap ?? null;
  snap.asOf = chart?.asOf ?? zonesEntry?.as_of ?? null;

  const bases = points.length ? dailySeriesBases(points, price, now) : null;
  if (bases && price != null) {
    snap.prevClose = bases.changeBase;
    snap.change = Math.round((price - bases.changeBase) * 10000) / 10000;
    snap.changePercent = (snap.change / bases.changeBase) * 100;
  } else if (chart?.change != null) {
    snap.change = chart.change;
    snap.changePercent = chart.changePercent;
    snap.prevClose = price != null ? price - chart.change : null;
  }

  if (price != null && points.length > 0) {
    // Technicals run on COMPLETED bars through the zones/grades close
    // (zones as_of), never today's in-progress bar: including the
    // partial bar made atr14/ema21 drift >5%/>2% from the close-based
    // zones file intraday and parity blocked every market-hours
    // publish (2026-12-14, 46 mismatches; same bug class as the
    // 2026-12-08 false TRIM). Live price overlays separately above.
    const techAsOf = zonesEntry?.as_of ?? latestClose ?? today;
    const completed = points.filter((p) => p.date <= techAsOf);
    const techPoints = completed.length >= 60 ? completed : points;
    const weekly = (weeklyPoints.get(ticker) ?? []).filter(
      (b): b is Bar & { close: number } => b.close != null && b.date <= techAsOf,
    );
    Object.assign(snap, buildTechnicals(ticker, techPoints, price, weekly));
  }

  // Beta: Yahoo quote first (artifact primary), else OLS vs QQQ.
  snap.beta = quote?.beta ?? null;
  let betaNote = snap.beta != null ? "yahoo-quote beta" : "";
  if (snap.beta == null && points.length > 0 && qqqPoints.length > 0) {
    snap.beta = ticker === "QQQ" ? 1 : betaVsBenchmark(points, qqqPoints);
    if (snap.beta != null) betaNote = ticker === "QQQ" ? "QQQ vs itself = 1 by construction" : "OLS daily returns vs QQQ, 252 sessions";
  }

  // Valuation: fresh/cached Yahoo quoteSummary, rich-flag fallback
  // for EV/fwd sales only when Yahoo missed entirely.
  const val = valuations.get(ticker);
  let valNote = "";
  if (val) {
    const d = val.data;
    snap.peTrailing = d.peTrailing; snap.peForward = d.peForward; snap.peg = d.peg;
    snap.priceSales = d.priceSales; snap.evSales = d.evSales; snap.evEbitda = d.evEbitda; snap.priceBook = d.priceBook;
    snap.profitMargin = d.profitMargin; snap.revenueGrowth = d.revenueGrowth;
    snap.valuationBasePrice = d.valuationBasePrice;
    // Total shares implied by the quote's market cap ÷ price when
    // available: cached/stored sharesOutstanding can be single-class
    // (GOOGL class A only), which halved live EV/fwd sales and
    // blocked parity on 2026-12-14. Market cap counts all classes.
    snap.sharesOutstanding =
      quote?.marketCap != null && quote?.price != null && quote.price > 0
        ? quote.marketCap / quote.price
        : d.sharesOutstanding;
    snap.netDebt = d.netDebt;
    snap.totalRevenue = d.totalRevenue; snap.ebitda = d.ebitda;
    snap.epsTtm = d.epsTtm; snap.epsForward = d.epsForward;
    snap.evSalesForward = d.evSalesForward; snap.priceSalesForward = d.priceSalesForward;
    snap.revenueForward = d.revenueForward;
    snap.evHistAvg = d.evHistAvg; snap.evHistQuarters = d.evHistQuarters;
    snap.evHistSeries = d.evHistSeries ?? [];
    snap.valuationAsOf = val.fetchedAt;
    valNote = val.fresh ? "yahoo quoteSummary fresh" : `yahoo quoteSummary cache ${val.fetchedAt}`;
    if (snap.marketCap == null && d.sharesOutstanding != null && price != null)
      snap.marketCap = Math.round(d.sharesOutstanding * price);
  }
  const rf = richFlag.get(ticker);
  if (snap.evSalesForward == null && rf) {
    snap.evSalesForward = rf.evFwd;
    if (snap.valuationAsOf == null) snap.valuationAsOf = rf.date;
    if (snap.valuationBasePrice == null) snap.valuationBasePrice = rf.close;
    valNote = valNote ? `${valNote}; evSalesForward rich-flag ${rf.date}` : `rich-flag-log ${rf.date} (Yahoo valuation missed)`;
  }

  // Extended line: live session print only, never stale.
  const ext = resolveExtQuote(price, yahooExt.get(ticker), cnbcExt.get(ticker), overnight.get(ticker), session, now);
  if (ext) {
    snap.extPrice = ext.price;
    snap.extChangePercent = ext.changePercent;
    snap.extSession = ext.session;
    snap.extAsOf = ext.asOf;
  }

  const live = applyLiveValuation(snap as Snapshot) as Snap;
  if (live.evSalesForward != null || live.peForward != null) live.valuationLiveAt = now.toISOString();

  // Honest-null reasons for everything still empty.
  const reasons: Record<string, string> = {};
  const etf = ["QQQ", "SPY", "XLE", "SCHD", "VIXY", "DRAM", "SMH", "VOO", "SCHG", "QUAL", "MOAT", "DGRO", "AVUV"].includes(ticker);
  for (const [field, value] of Object.entries(live)) {
    const empty = value == null || (Array.isArray(value) && value.length === 0) || value === "";
    if (!empty) continue;
    if (field.startsWith("ext")) reasons[field] = session === "regular" || session === "closed"
      ? `no extended session live at build (${session})`
      : `no fresh ${session} print in session window`;
    else if (field === "ret3y") reasons[field] = "QQQ-only regime input by design";
    else if (field === "candle") reasons[field] = "no named candle pattern on last bar";
    else if (field === "beta") reasons[field] = "Yahoo quote beta absent and <60 aligned sessions vs QQQ";
    else if (field === "marketCap") reasons[field] = etf ? "ETF: Yahoo quote carries no market cap" : "Yahoo quote market cap absent";
    else if (field.startsWith("evHist")) reasons[field] = etf ? "ETF: no EDGAR issuer series" : "no usable EDGAR EV/S history series (20-F/foreign or <3 quarters)";
    else if (["peTrailing", "peg"].includes(field)) reasons[field] = val ? "Yahoo quoteSummary: absent/negative EPS leg" : "Yahoo valuation missed; rich-flag carries EV/fwd sales only";
    else if (field === "priceBook") reasons[field] = val ? "Yahoo quoteSummary: priceToBook absent" : "Yahoo valuation missed; rich-flag carries EV/fwd sales only";
    else if (field === "evEbitda" || field === "ebitda") reasons[field] = val ? "Yahoo quoteSummary: EBITDA absent/non-positive" : "Yahoo valuation missed; rich-flag carries EV/fwd sales only";
    else if (field === "evSalesForward" || field === "priceSalesForward" || field === "revenueForward")
      reasons[field] = etf ? "ETF: no NTM consensus revenue / peer group" : "no reliable NTM consensus revenue (gate) and no rich-flag row";
    else if (["peForward", "priceSales", "evSales", "profitMargin", "revenueGrowth", "sharesOutstanding", "netDebt", "totalRevenue", "epsTtm", "epsForward", "valuationAsOf", "valuationBasePrice", "valuationLiveAt"].includes(field))
      reasons[field] = val ? "Yahoo quoteSummary field absent/gated" : "Yahoo valuation missed; rich-flag carries EV/fwd sales only";
    else reasons[field] = chart ? "insufficient bar history for this technical" : "Yahoo chart fetch missed and no cache";
  }
  if (Object.keys(reasons).length) nullReasons[ticker] = reasons;
  sourceNotes[ticker] = {
    price: `${resolved.source}${resolved.completedDate ? ` completed=${resolved.completedDate}` : ""}`,
    bars: chartSource.get(ticker) ?? "none",
    beta: betaNote || "none",
    valuation: valNote || "none",
    richFlag: rf ? `${rf.date} ev_fwd=${rf.evFwd}` : "none",
  };
  return live;
});
const byTicker = new Map(snapshots.map((s) => [s.ticker, s]));

// Settings: seeded rows only (IREN/QQQ/VIX/SNDK) — AVAV/IRE never.
const irenShares = holdings.find((h) => h["ticker"] === "IREN")?.["shares"] as number | undefined;
const sndkShares = holdings.find((h) => h["ticker"] === "SNDK")?.["shares"] as number | undefined;
const ireShares = (holdings.find((h) => h["ticker"] === "IRE")?.["shares"] as number | undefined) ?? null;
const avgCostOf = (t: string) => { try { const v = JSON.parse(holdingsContent).position_details?.[t]?.avg_cost; return typeof v === "number" ? v : null; } catch { return null; } };
const settings = seededSettings({ irenShares: irenShares ?? null, sndkShares: sndkShares ?? null, irenEntryPrice: avgCostOf("IREN"), sndkEntryPrice: avgCostOf("SNDK") });
// Legacy rows/holdings closes: the last completed bar close when it
// is at least as current as the zones file, same resolution as the
// snapshot price above — never a stale zones close (2026-12-16).
for (const r of rows) {
  const cc = completedCloses[r.ticker];
  const zAsOf = zonesRaw.tickers[r.ticker]?.["as_of"] as string | undefined;
  if (cc && (!zAsOf || cc.date >= zAsOf)) {
    r.close = cc.close;
    r.close_as_of = cc.date;
  }
}
for (const h of holdings) {
  const cc = completedCloses[String(h["ticker"])];
  const zAsOf = zonesRaw.tickers[String(h["ticker"])]?.["as_of"] as string | undefined;
  if (cc && (!zAsOf || cc.date >= zAsOf)) {
    h["close"] = cc.close;
    if (typeof h["shares"] === "number") h["value"] = Math.round(h["shares"] * cc.close * 100) / 100;
  }
}
// Position headers from holdings file ONLY (2026-12-13 conflation fix).
const positionHeaders = buildPositionHeaders(
  holdingsContent,
  new Map(holdings.map((h) => [String(h["ticker"]), (h["close"] as number | null) ?? null])),
  new Map(holdings.map((h) => [String(h["ticker"]), dailySwing(charts.get(String(h["ticker"]))?.points ?? [], now)])),
);
const irenSettings = settings.find((s) => s.ticker === "IREN") ?? null;

const guard = buildGuard({
  majorRows: MAJOR_EVENT_SEEDS,
  vixyChangePercent: byTicker.get("VIXY")?.changePercent ?? null,
  qqqPrice: byTicker.get("QQQ")?.price ?? null,
  qqqSma200: byTicker.get("QQQ")?.sma200 ?? null,
  now,
});
const peerGroups = buildPeerGroups(snapshots as Snapshot[]);
const pointsByTicker = new Map(ALL_TICKERS.map((t) => [t, charts.get(t)?.points ?? []]));
// Shared regime derivation: VOL + ledger riskOn is risk-on,
// matching the rotation donut (strategy.ts regimeOnOf).
const regimeOn = regimeOnOf(strategyTrack) ?? false;
const buyCandidates = buildBuyCandidates({
  deskGrades: desk?.grades ?? null,
  byTicker: byTicker as Map<string, Snapshot>,
  pointsByTicker,
  regimeOn,
  guard,
  now,
});

// Decision strips: held names the board carries (universe + zones).
const analystContent = await readOptional(join(HIDDEN, "delta-analyst-state.json"));
const analystStates = analystContent ? parseAnalystStates(analystContent) : new Map();
const decisionStrips: DashboardData["decisionStrips"] = {};
for (const ticker of held) {
  const snap = byTicker.get(ticker);
  if (!snap) continue;
  const strip = buildDecisionStrip(buildZonesTrendlinesPayload(ticker, charts.get(ticker)?.points ?? [], zonesFile, { now }), snap, now);
  if (strip) {
    const transfer = transfers.get(ticker);
    decisionStrips[ticker] = { ...strip, ...(transfer ? { transfer } : {}), analyst: analystStates.get(ticker) ?? null };
  }
}

const rotation = buildRotation({ positions, cash, byTicker, zonesFile, riskDoc, track: strategyTrack, guardActive: guard.eventActive, now });
const qqqSma200 = byTicker.get("QQQ")?.sma200 ?? null;
// Destination extension gate inputs (2026-12-16) — same gate the
// artifact runs per serve.
const destinationQuotes = new Map<string, { price: number | null; prevClose: number | null; vwap: number | null }>();
for (const t of liveRiskTransfers(riskDoc, todayET(now), { guardActive: guard.eventActive, zonesFile })) {
  if (destinationQuotes.has(t.dest)) continue;
  const snap = byTicker.get(t.dest);
  const vwap = sessionVwap(await fetchYahooIntraday(t.dest, "1m", "1d").catch(() => []), todayET(now));
  destinationQuotes.set(t.dest, { price: snap?.price ?? null, prevClose: snap?.prevClose ?? null, vwap });
}
const statusPill = buildStatusPill(riskDoc, vwapState, now, {
  destinationQuotes,
  zonesFile,
  irenClassification: decisionStrips["IREN"]?.classification ?? null,
  guardActive: guard.eventActive,
});
const catalystTimeline = buildCatalystTimeline(verifiedFull, macroCal, now);
const actionQueue = buildActionQueue({
  decisionStrips, riskDoc, vwap: vwapState, destinationFires,
  verifiedEarnings, held, positionDetails, zonesFile, destinationQuotes,
  guardActive: guard.eventActive, now,
});
const earnings = mergeEarnings({
  earnRows,
  nameBlocks: grades?.nameBlocks ?? null,
  nameOf: (t) => byTicker.get(t)?.name ?? null,
  shortName: shortCompanyName,
  now,
});

const dashboard: DashboardData = {
  snapshots,
  // Artifact catalysts are DB web-search rows; no file source exists
  // for the desk builder — honest empty, recorded in parityNotes.
  catalysts: [],
  settings,
  earnings,
  catalystTimeline,
  refreshedAt: now.toISOString(),
  guard,
  majorEvents: buildMajorEvents(MAJOR_EVENT_SEEDS, now),
  grades,
  strategyTrack,
  hybrid33Track,
  c5v3Track,
  desk,
  today: buildToday({
    desk, strategyTrack,
    irenSettings: irenSettings ? { shares: irenSettings.shares, note: irenSettings.note, noteUntil: irenSettings.noteUntil } : null,
    now,
  }),
  buyCandidates,
  decisionStrips,
  positions: buildPositionsList(holdingsContent, new Map(holdings.map((h) => [String(h["ticker"]), (h["close"] as number | null) ?? null]))),
  rotation,
  statusPill,
  actionQueue,
  ireShares,
  peerGroups,
  sourcesCheckedAt: now.toISOString(),
};

// --- Detail inputs ---
const markersContent = await readOptional(join(FILES, "h3-paper-trading/grade_markers_daily.json"));
const actionsContent = await readOptional(join(FILES, "h3-paper-trading/grade_actions_uniform.json"));
const markerDoc = markersContent ? parseGradeMarkersFile(markersContent) : null;
const historyDoc = actionsContent ? parseGradeActionsHistoryFile(actionsContent) : null;
const scenarioContent = await readOptional(join(FILES, "scenario-calls-log.md"));
const scenarioCall = scenarioContent ? parseScenarioLog(scenarioContent) : null;

const detailInputs: Record<string, unknown> = {};
for (const ticker of ALL_TICKERS) {
  const grade = gradeByTicker.get(ticker);
  const toneContent = await readOptional(join(FILES, `tone_layer_deepseek/${ticker}.json`));
  const toneRec = toneContent ? pickToneRecord(toneContent, latestClose) : null;
  detailInputs[ticker] = {
    zonesEntry: zonesRaw.tickers[ticker] ?? null,
    grade: !gradesCompleted
      ? ((prevDetailGrades?.[ticker] as { grade?: unknown } | undefined)?.grade ?? null)
      : grade
        ? { grade: grade["grade"] ?? null, priorGrade: grade["prior_grade"] ?? null, conviction: grade["conviction"] ?? null, vetoCap: grade["veto_cap"] ?? null, reasons: grade["reasons"] ?? null, action: grade["action"] ?? null, lookthrough: grade["lookthrough"] != null }
        : null,
    toneRec,
    sleeveMarkers: enrichSleeveMarkers(markerDoc?.markersByTicker[ticker] ?? [], historyDoc?.actionsByTicker[ticker] ?? []),
    // Historical grade-change chips, same rule as the artifact:
    // before the Desk baseline for tracked names, every date for
    // merged names the tracker never carried. Ticker passed so
    // documented legacy whys annotate here exactly as the artifact
    // server does (2026-12-29 parity fix — the artifact call gained
    // the arg Dec 25, this builder never did).
    historyMarkers: deriveHistoryGradeChanges(
      historyDoc?.actionsByTicker[ticker] ?? [],
      desk?.tracked == null || desk.tracked.includes(ticker) ? DESK_BASELINE_DATE : undefined,
      ticker,
    ),
    gradeTimeline: deriveGradeTimeline(
      historyDoc?.actionsByTicker[ticker] ?? [],
      desk?.tracked == null || desk.tracked.includes(ticker) ? DESK_BASELINE_DATE : undefined,
      desk?.transitions?.[ticker] ?? [],
      desk?.grades?.[ticker] && (desk.gradeSince?.[ticker] || desk.capturedAt)
        ? { grade: desk.grades[ticker], date: desk.gradeSince?.[ticker] ?? desk.capturedAt!.slice(0, 10) }
        : null,
    ),
  };
}

// Buy-candidate points for live recompose (A/A+ names only).
const buyPoints: Record<string, Bar[]> = {};
for (const c of buyCandidates) buyPoints[c.ticker] = (pointsByTicker.get(c.ticker) ?? []).slice(-260);
if (desk?.grades) {
  for (const [t, g] of Object.entries(desk.grades)) {
    if ((g === "A" || g === "A+") && t !== "IREN" && t !== "QQQ" && !buyPoints[t])
      buyPoints[t] = (pointsByTicker.get(t) ?? []).slice(-260);
  }
}

// Daily-bar coverage (2026-12-13 polish): last-60-bar (3M) window per
// ticker must be continuous — count + max calendar gap, parity-asserted.
const barCoverage: Record<string, { bars60: number; maxGapDays: number; first: string | null; last: string | null }> = {};
for (const t of ALL_TICKERS) {
  const pts = (charts.get(t)?.points ?? []).slice(-60);
  let maxGap = 0;
  for (let i = 1; i < pts.length; i++) {
    const gap = Math.round((Date.parse(pts[i]!.date) - Date.parse(pts[i - 1]!.date)) / 86400000);
    if (gap > maxGap) maxGap = gap;
  }
  barCoverage[t] = { bars60: pts.length, maxGapDays: maxGap, first: pts[0]?.date ?? null, last: pts[pts.length - 1]?.date ?? null };
}

const snapshot = {
  schemaVersion: 3,
  barCoverage,
  completedCloses,
  generated_at: now.toISOString(),
  grades_as_of: gradesRaw["latest_close"] ?? null,
  grades_generated_at: gradesRaw["generated_at"] ?? null,
  zones_generated_at: zonesRaw.generated_at ?? null,
  holdings_updated_at: holdingsRaw.updated_at ?? null,
  guard: gradesRaw["guard_state"] ?? null,
  tone_stale: gradesRaw["tone_stale"] ?? null,
  rows, decisions, grade_changes: gradeChanges, catalysts, holdings, positionHeaders,
  sources: [
    "h3-paper-trading/grades.json", "zones_trendlines.json", "current-holdings.json",
    "data/earnings_verified.json", "data/earnings_dates.json",
    "valuation-forward/rich-flag-log.csv", "tone_layer_deepseek/<TICKER>.json",
    "h3-paper-trading/grade_markers_daily.json", "h3-paper-trading/grade_actions_uniform.json",
    "scenario-calls-log.md", "yahoo chart/quote/quoteSummary (shared/compose)",
    "challenger-paper-trading/status.json+ledger.csv",
    "hybrid33-paper-trading/status.json+ledger.csv",
    "c5v3-paper-trading/status.json+ledger.csv",
    "deepmatter-tracking/latest.json+snapshots.jsonl+baseline",
    "risk-transfer-state.json", "h3-paper-trading/catalyst_calendar.json",
  ],
  parityNotes: {
    catalysts: "artifact catalysts are DB web-search rows (topic/title/source/url); no file source available to desk builder — honest empty",
    pricesCsv: "data/prices CSVs stale (last bar 2026-11-06 vs zones 2026-12-11); Yahoo chart bars used instead",
    qqqSettings: "seeded QQQ 400 sh row kept for artifact parity; holdings file carries QQQ kind none",
  },
  nullReasons,
  sourceNotes,
  dashboard,
  detailInputs,
  composeInputs: {
    heldTickers: [...held],
    zonesGeneratedAt: zonesFile?.generatedAt ?? null,
    zonesEntries: Object.fromEntries(ALL_TICKERS.map((t) => [t, zonesRaw.tickers[t] ?? null]).filter(([, v]) => v != null)),
    riskDoc,
    transfers: Object.fromEntries(transfers),
    vwapState,
    destinationFires,
    verifiedEarnings: [...verifiedEarnings.entries()],
    verifiedFull,
    macroCal,
    positionDetails: [...positionDetails.entries()],
    rotationPositions: [...positions.entries()],
    cash,
    qqqSma200,
    majorRows: MAJOR_EVENT_SEEDS,
    earnRows,
    nameBlocks: grades?.nameBlocks ?? {},
    scenarioCall: scenarioCall
      ? { tickers: [...scenarioCall.tickers], overridePrices: scenarioCall.overridePrices, checkpointLevel: scenarioCall.checkpointLevel, asOf: scenarioCall.asOf }
      : null,
    individualShares: Object.fromEntries(positions),
    buyPoints,
    regimeOn,
    destinationQuotes: [...destinationQuotes.entries()],
  },
};

await mkdir(OUT, { recursive: true });
await writeFile(CACHE_PATH, JSON.stringify(cache));
await writeFile(join(OUT, "snapshot.json"), JSON.stringify(snapshot));
const filled = snapshots.reduce((n, s) => n + Object.values(s).filter((v) => v != null && !(Array.isArray(v) && v.length === 0)).length, 0);
console.log(
  `desk snapshot v3 rows=${rows.length} holdings=${holdings.length} snapshots=${snapshots.length} ` +
    `filledFields=${filled} peerGroups=${peerGroups.length} buyCandidates=${buyCandidates.length} ` +
    `majorEvents=${dashboard.majorEvents.length} earnings=${earnings.length} guard=${guard.active}/${guard.eventActive} ` +
    `grades_as_of=${String(snapshot.grades_as_of)}`,
);
