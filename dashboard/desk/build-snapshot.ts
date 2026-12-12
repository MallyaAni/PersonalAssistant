// Desk snapshot builder: reads the SAME source files the artifact
// server reads through its privileged layer, composes the dashboard
// payload with the SAME shared composition functions, and writes
// site/snapshot.json. Rendering is the shared DashboardApp; this file
// is data only. Holdings are included only because the desk sits
// behind Cloudflare Access (Ani-only); site/ is gitignored.

import { mkdir, readFile, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { join } from "node:path";
import {
  ALL_TICKERS,
  TIER_OF,
  buildActionQueue,
  buildBrakeOverride,
  buildCatalystTimeline,
  buildDecisionStrip,
  buildDeskDoc,
  buildRotation,
  buildStatusPill,
  buildToday,
  buildZonesTrendlinesPayload,
  daysUntil,
  parseC5v3Track,
  parseCatalystCalendar,
  parseDailyGrades,
  parseDestinationFires,
  parseGradesFile,
  parseHeldTickers,
  parseHoldingsPositions,
  parseHybrid33Track,
  parsePositionDetails,
  parseRiskTransferDoc,
  parseRiskTransfers,
  parseStrategyTrack,
  parseVerifiedEarnings,
  parseVerifiedEarningsFull,
  parseVwapHookState,
  parseZonesFile,
  todayET,
} from "../shared/compose";
import type { DashboardData } from "../shared/api";

const GOAL = join(homedir(), "workspace/goals/daily-end-of-day-stock-analysis");
const FILES = join(GOAL, "files");
const HIDDEN = join(GOAL, "hidden_files");
const OUT = join(homedir(), "workspace/stock-system/site");

async function readOptional(path: string): Promise<string | null> {
  try {
    return await readFile(path, "utf8");
  } catch {
    return null;
  }
}
async function readRequired(path: string): Promise<string> {
  return readFile(path, "utf8");
}

type Snap = DashboardData["snapshots"][number];

function emptySnapshot(ticker: string): Snap {
  return {
    ticker,
    name: ticker,
    tier: TIER_OF.get(ticker) ?? 3,
    price: null,
    change: null,
    changePercent: null,
    prevClose: null,
    dayHigh: null,
    dayLow: null,
    extPrice: null,
    extChangePercent: null,
    extSession: null,
    extAsOf: null,
    beta: null,
    marketCap: null,
    week52High: null,
    week52Low: null,
    ema9: null,
    ema21: null,
    ema50: null,
    ema9w: null,
    ema21w: null,
    bbUpper: null,
    bbMid: null,
    bbLower: null,
    atr14: null,
    rsi14: null,
    sma200: null,
    ret12m: null,
    ret3y: null,
    adx14: null,
    realisedVol: null,
    peTrailing: null,
    peForward: null,
    peg: null,
    priceSales: null,
    evSales: null,
    evEbitda: null,
    profitMargin: null,
    revenueGrowth: null,
    valuationAsOf: null,
    valuationBasePrice: null,
    sharesOutstanding: null,
    netDebt: null,
    totalRevenue: null,
    ebitda: null,
    epsTtm: null,
    epsForward: null,
    valuationLiveAt: null,
    evSalesForward: null,
    priceSalesForward: null,
    revenueForward: null,
    evHistAvg: null,
    evHistQuarters: null,
    evHistSeries: [],
    ret5d: null,
    ret1m: null,
    dist9: null,
    dist21: null,
    volRatio: null,
    candle: null,
    swingHigh20: null,
    swingLow20: null,
    score: 0,
    bullSignals: 0,
    closes: [],
    asOf: null,
  };
}

const now = new Date();
const gradesContent = await readRequired(join(FILES, "h3-paper-trading/grades.json"));
const zonesContent = await readRequired(join(FILES, "zones_trendlines.json"));
const holdingsContent = await readRequired(join(HIDDEN, "current-holdings.json"));
const earningsVerifiedContent = await readRequired(join(FILES, "data/earnings_verified.json"));

const gradesRaw = JSON.parse(gradesContent) as Record<string, unknown>;
const zonesRaw = JSON.parse(zonesContent) as {
  generated_at?: string;
  tickers: Record<string, Record<string, unknown>>;
};
const holdingsRaw = JSON.parse(holdingsContent) as {
  updated_at?: string;
  position_details?: Record<string, Record<string, unknown>>;
};
const dailyGrades = (gradesRaw["daily_grades"] as Array<Record<string, unknown>> | undefined) ?? [];
const gradeByTicker = new Map(dailyGrades.map((d) => [String(d["ticker"]).toUpperCase(), d]));

// --- Legacy parity fields (rows/decisions/holdings/catalysts) ---
const rows = [...dailyGrades]
  .sort((a, b) => Number(b["conviction"] ?? 0) - Number(a["conviction"] ?? 0))
  .map((d) => {
    const ticker = String(d["ticker"]);
    const t = zonesRaw.tickers[ticker] ?? {};
    return {
      ticker,
      grade: d["grade"] ?? null,
      prior_grade: d["prior_grade"] ?? null,
      conviction: d["conviction"] ?? null,
      action: d["action"] ?? null,
      stances: d["stances"] ?? null,
      veto_cap: d["veto_cap"] ?? null,
      reasons: d["reasons"] ?? null,
      close: t["last_close"] ?? null,
      close_as_of: t["as_of"] ?? null,
      atr14: t["atr14"] ?? null,
      support_zones: t["support_zones"] ?? [],
      resistance_zones: t["resistance_zones"] ?? [],
      pivots_day: t["pivots_day"] ?? null,
      targets: t["targets"] ?? null,
    };
  });

const today = todayET(now);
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
    holdings.push({
      ticker,
      kind: "shares",
      shares,
      accounts: p["accounts"] ?? null,
      close,
      value: close != null ? Math.round(shares * close * 100) / 100 : null,
    });
  } else {
    holdings.push({
      ticker,
      kind: p["kind"] ?? null,
      contracts: p["contracts"] ?? null,
      strike: p["strike"] ?? null,
      expiry: p["expiry"] ?? null,
      close,
    });
  }
}
const heldSet = new Set(holdings.map((h) => String(h["ticker"])));
const decisions = rows
  .filter((r) => heldSet.has(r.ticker) || (r.action != null && r.action !== "Wait"))
  .map((r) => r.ticker);
const gradeChanges = rows
  .filter((r) => r.prior_grade != null && r.prior_grade !== r.grade)
  .map((r) => ({ ticker: r.ticker, from: r.prior_grade, to: r.grade }));

// --- Shared composition inputs (same parsers as artifact server) ---
const zonesFile = parseZonesFile(zonesContent);
const grades = parseGradesFile(gradesContent);
const held = parseHeldTickers(holdingsContent);
const { individual: positions, cash } = parseHoldingsPositions(holdingsContent);
const positionDetails = parsePositionDetails(holdingsContent);

const riskContent = await readOptional(join(HIDDEN, "risk-transfer-state.json"));
const riskDoc = riskContent ? parseRiskTransferDoc(riskContent) : null;
const transfers = riskContent ? parseRiskTransfers(riskContent) : new Map();
const vwapContent = await readOptional(join(homedir(), "hooks/state/iren-vwap-fade-alerts.json"));
const vwapState = vwapContent ? parseVwapHookState(vwapContent) : null;
const destContent = await readOptional(join(homedir(), "hooks/state/risk-transfer-destination-alerts.json"));
const destinationFires = destContent ? parseDestinationFires(destContent, riskDoc?.asOf ?? null) : [];
const calendarContent = await readOptional(join(FILES, "h3-paper-trading/catalyst_calendar.json"));
const macroCal = calendarContent
  ? parseCatalystCalendar(calendarContent)
  : { fomc: [], cpi: [], jobs: [], ppi: [] };
const verifiedEarnings = parseVerifiedEarnings(earningsVerifiedContent);
const verifiedFull = parseVerifiedEarningsFull(earningsVerifiedContent);

const strategyStatus = await readOptional(join(FILES, "challenger-paper-trading/status.json"));
const strategyLedger = await readOptional(join(FILES, "challenger-paper-trading/ledger.csv"));
const h3Ledger = await readOptional(join(FILES, "h3-paper-trading/ledger.csv"));
const strategyTrack =
  strategyStatus && strategyLedger ? parseStrategyTrack(strategyStatus, strategyLedger, h3Ledger) : null;
const hybridStatus = await readOptional(join(FILES, "hybrid33-paper-trading/status.json"));
const hybridLedger = await readOptional(join(FILES, "hybrid33-paper-trading/ledger.csv"));
const hybrid33Track = hybridStatus && hybridLedger ? parseHybrid33Track(hybridStatus, hybridLedger) : null;
const c5Status = await readOptional(join(FILES, "c5v3-paper-trading/status.json"));
const c5Ledger = await readOptional(join(FILES, "c5v3-paper-trading/ledger.csv"));
const c5v3Track = c5Status && c5Ledger ? parseC5v3Track(c5Status, c5Ledger) : null;

const deskLatest = await readOptional(join(HIDDEN, "deepmatter-tracking/latest.json"));
const deskHistory = await readOptional(join(HIDDEN, "deepmatter-tracking/snapshots.jsonl"));
const deskBaseline = await readOptional(join(HIDDEN, "deepmatter-tracking/snapshots-baseline-2026-11-11.json"));
const desk = deskLatest
  ? buildDeskDoc(deskLatest, deskHistory, deskBaseline, parseDailyGrades(gradesContent))
  : null;

// --- Dashboard snapshots from zones closes + grades conviction ---
const snapshots: Snap[] = ALL_TICKERS.map((ticker) => {
  const snap = emptySnapshot(ticker);
  const entry = zonesFile?.tickers.get(ticker);
  if (entry) {
    snap.price = entry.last_close;
    snap.atr14 = entry.atr14 ?? null;
    snap.asOf = entry.as_of;
  }
  const rawEntry = zonesRaw.tickers[ticker];
  if (rawEntry && typeof rawEntry["ema21"] === "number") snap.ema21 = rawEntry["ema21"] as number;
  const grade = gradeByTicker.get(ticker);
  if (grade && typeof grade["conviction"] === "number") snap.score = grade["conviction"] as number;
  return snap;
});
const byTicker = new Map(snapshots.map((s) => [s.ticker, s]));
const guardRaw = (gradesRaw["guard_state"] as Record<string, unknown> | undefined) ?? {};
const qqqSma200 = typeof guardRaw["qqq_200d"] === "number" ? (guardRaw["qqq_200d"] as number) : null;
const qqqSnap = byTicker.get("QQQ");
if (qqqSnap && qqqSma200 != null) qqqSnap.sma200 = qqqSma200;

const settings = holdings
  .filter((h) => h["kind"] === "shares")
  .map((h) => ({
    ticker: String(h["ticker"]),
    shares: Number(h["shares"]),
    entryPrice: null,
    levels: [],
    note: null,
    noteUntil: null,
  }));
const irenShares = settings.find((s) => s.ticker === "IREN")?.shares ?? null;
const ireShares = settings.find((s) => s.ticker === "IRE")?.shares ?? null;

const decisionStrips: DashboardData["decisionStrips"] = {};
for (const ticker of held) {
  const snap = byTicker.get(ticker) ?? emptySnapshot(ticker);
  if (!byTicker.has(ticker)) {
    const entry = zonesFile?.tickers.get(ticker);
    if (entry) snap.price = entry.last_close;
  }
  const strip = buildDecisionStrip(buildZonesTrendlinesPayload(ticker, [], zonesFile, { now }), snap, now);
  if (strip) {
    const transfer = transfers.get(ticker);
    decisionStrips[ticker] = transfer ? { ...strip, transfer } : strip;
  }
}

const rotation = buildRotation({ positions, cash, byTicker, zonesFile, riskDoc, track: strategyTrack, now });
const brakeOverride = buildBrakeOverride(riskDoc, zonesFile?.tickers.get("QQQ") ?? null, qqqSma200);
const statusPill = buildStatusPill(riskDoc, vwapState, brakeOverride, now);
const catalystTimeline = buildCatalystTimeline(verifiedFull, macroCal, now);
const actionQueue = buildActionQueue({
  decisionStrips,
  riskDoc,
  vwap: vwapState,
  destinationFires,
  verifiedEarnings,
  held,
  positionDetails,
  zonesFile,
  now,
});
const earnings = verifiedFull
  .filter((e) => daysUntil(e.date, now) > 0)
  .map((e) => ({
    ticker: e.ticker,
    eventDate: e.date,
    label: `${e.ticker} earnings`,
    daysAway: daysUntil(e.date, now),
  }))
  .sort((a, b) => a.daysAway - b.daysAway);

const dashboard: DashboardData = {
  snapshots,
  catalysts: [],
  settings,
  earnings,
  catalystTimeline,
  refreshedAt: zonesRaw.generated_at ?? null,
  guard: {
    active: guardRaw["active"] === true,
    eventActive: guardRaw["entry_blocked"] === true,
    reasons: Array.isArray(guardRaw["reasons"]) ? (guardRaw["reasons"] as string[]) : [],
  },
  majorEvents: [],
  grades,
  strategyTrack,
  hybrid33Track,
  c5v3Track,
  desk,
  today: buildToday({
    desk,
    strategyTrack,
    irenSettings: irenShares != null ? { shares: irenShares, note: null, noteUntil: null } : null,
    now,
  }),
  buyCandidates: [],
  decisionStrips,
  rotation,
  statusPill,
  actionQueue,
  ireShares,
  peerGroups: [],
  sourcesCheckedAt: now.toISOString(),
};

// Detail inputs: every graded name plus held names, zones verbatim.
const detailTickers = new Set<string>([...gradeByTicker.keys(), ...held, ...ALL_TICKERS]);
const detailInputs: Record<string, unknown> = {};
for (const ticker of detailTickers) {
  const grade = gradeByTicker.get(ticker);
  detailInputs[ticker] = {
    zonesEntry: zonesRaw.tickers[ticker] ?? null,
    grade: grade
      ? {
          grade: grade["grade"] ?? null,
          priorGrade: grade["prior_grade"] ?? null,
          conviction: grade["conviction"] ?? null,
          vetoCap: grade["veto_cap"] ?? null,
          reasons: grade["reasons"] ?? null,
        }
      : null,
    shares: settings.find((s) => s.ticker === ticker)?.shares ?? null,
  };
}

const snapshot = {
  schemaVersion: 2,
  generated_at: now.toISOString(),
  grades_as_of: gradesRaw["latest_close"] ?? null,
  grades_generated_at: gradesRaw["generated_at"] ?? null,
  zones_generated_at: zonesRaw.generated_at ?? null,
  holdings_updated_at: holdingsRaw.updated_at ?? null,
  guard: gradesRaw["guard_state"] ?? null,
  tone_stale: gradesRaw["tone_stale"] ?? null,
  rows,
  decisions,
  grade_changes: gradeChanges,
  catalysts,
  holdings,
  sources: [
    "h3-paper-trading/grades.json",
    "zones_trendlines.json",
    "current-holdings.json",
    "data/earnings_verified.json",
    "challenger-paper-trading/status.json+ledger.csv",
    "hybrid33-paper-trading/status.json+ledger.csv",
    "c5v3-paper-trading/status.json+ledger.csv",
    "deepmatter-tracking/latest.json+snapshots.jsonl+baseline",
    "risk-transfer-state.json",
    "h3-paper-trading/catalyst_calendar.json",
  ],
  dashboard,
  detailInputs,
  composeInputs: {
    heldTickers: [...held],
    zonesGeneratedAt: zonesFile?.generatedAt ?? null,
    zonesEntries: Object.fromEntries(
      [...detailTickers].map((t) => [t, zonesRaw.tickers[t] ?? null]).filter(([, v]) => v != null),
    ),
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
    brakeOverride,
    qqqSma200,
  },
};

await mkdir(OUT, { recursive: true });
await writeFile(join(OUT, "snapshot.json"), JSON.stringify(snapshot));
console.log(
  `desk snapshot rows=${rows.length} holdings=${holdings.length} decisions=${decisions.length} ` +
    `grades_as_of=${String(snapshot.grades_as_of)} dashboard_snapshots=${snapshots.length}`,
);
