// Desk data adapter: implements the shared DashboardApi against the
// published snapshot.json (schema v3 — same source files + same
// shared composition code as the artifact) and the Access-gated live
// worker (/api/live, /api/history, /api/intraday, /api/live-session —
// tickers only). Rendering is entirely the shared DashboardApp; this
// file is data. Detail composition mirrors artifact getTickerDetail
// through shared/compose builders — no hard-coded nulls.

import {
  actionableLevelsFor,
  applyLiveQuote,
  applyLiveValuation,
  buildActionQueue,
  buildActionable,
  buildAnalyst,
  buildBuyCandidates,
  buildCatalystTimeline,
  buildChartLevels,
  buildDecisionStrip,
  buildEarningsBlock,
  buildGuard,
  liveRiskTransfers,
  buildLiveDowngrade,
  buildLiveGuard,
  buildNextCatalyst,
  buildPeerGroups,
  buildRotation,
  buildToday,
  regimeOnOf,
  buildScenarioSim,
  buildStatusPill,
  buildZonesTrendlinesPayload,
  computeZonesTrendlines,
  dedupePeriodBars,
  deriveDeskTransitions,
  emaSeries,
  mergeGradeMarkers,
  levelsForTicker,
  peerGroupFor,
  repairPeriodTail,
  reconcileDeskDoc,
  resolveMarkerBars,
  todayET,
  type Bar,
  type ChartMarker,
  type EarningsRow,
  type MajorEventRow,
  type NameBlock,
  type Snapshot,
  type ToneRecord,
  type ZonesFileEntry,
} from "../../shared/compose";
import type {
  DashboardApi,
  DashboardData,
  IntradayData,
  LiveSessionData,
  TickerDetail,
} from "../../shared/api";

interface ComposeInputs {
  heldTickers: string[];
  zonesGeneratedAt: string | null;
  zonesEntries: Record<string, ZonesFileEntry>;
  riskDoc: Parameters<typeof buildStatusPill>[0];
  transfers: Record<string, { dest: string; pct: number }>;
  vwapState: { date: string; fireTimes: string[] } | null;
  destinationFires: string[];
  verifiedEarnings: [string, string[]][];
  verifiedFull: Parameters<typeof buildCatalystTimeline>[0];
  macroCal: Parameters<typeof buildCatalystTimeline>[1];
  positionDetails: [string, { kind: string | null; shares: number | null; expiry: string | null }][];
  rotationPositions: [string, number][];
  cash: number | null;
  majorRows: MajorEventRow[];
  earnRows: EarningsRow[];
  nameBlocks: Record<string, NameBlock[]>;
  scenarioCall: { tickers: string[]; overridePrices: [number, number] | null; checkpointLevel: number | null; asOf: string | null } | null;
  individualShares: Record<string, number>;
  buyPoints: Record<string, Bar[]>;
  regimeOn: boolean;
  // Destination extension gate inputs (2026-12-16); optional so a
  // snapshot published before this field still renders.
  destinationQuotes?: [string, { price: number | null; prevClose: number | null; vwap: number | null }][];
}

interface DetailInput {
  zonesEntry: ZonesFileEntry | null;
  grade: {
    grade: string | null;
    priorGrade: string | null;
    conviction: number | null;
    vetoCap: string | null;
    reasons: { fund: string; value: string; rot: string; sent: string } | null;
    // Look-through funds only; optional so an older snapshot renders.
    action?: string | null;
    lookthrough?: boolean;
  } | null;
  toneRec: ToneRecord | null;
  sleeveMarkers: ChartMarker[];
  // Historical grade-change chips (2026-12-15); optional so a
  // snapshot published before this field still renders.
  historyMarkers?: ChartMarker[];
  gradeTimeline?: { date: string; grade: string; origin: "history" | "desk" }[];
}

interface DeskSnapshot {
  schemaVersion: number;
  generated_at: string;
  // Last completed bar close per ticker (2026-12-16); optional so a
  // snapshot published before this field still renders.
  completedCloses?: Record<string, { date: string; close: number }>;
  dashboard: DashboardData;
  detailInputs: Record<string, DetailInput>;
  positionHeaders?: Record<string, unknown>;
  composeInputs: ComposeInputs;
}

interface LiveQuote {
  ticker: string;
  price: number;
  // Yahoo's own regular-session price: outside regular hours the last
  // print above is an extended trade, and this is the close.
  regular_price?: number | null;
  prev_close: number | null;
  pct: number | null;
  quote_time: string | null;
  name: string | null;
  day_high: number | null;
  day_low: number | null;
  week52_high: number | null;
  week52_low: number | null;
  market_state: string | null;
}

interface WorkerBar {
  ts: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  volume: number | null;
}

// Canonical entry is deep-matter.com/#desk: data lives gated under
// /desk/* on the same origin. On the internal desk subdomain, relative
// snapshot + /api/* (legacy internal route) still work.
const BASE =
  location.hash.startsWith("#desk") || location.pathname.startsWith("/desk")
    ? "/desk"
    : "";
let snapshotCache: DeskSnapshot | null = null;
let dashboardCache: DashboardData | null = null;

async function loadSnapshot(force = false): Promise<DeskSnapshot> {
  if (snapshotCache && !force) return snapshotCache;
  const res = await fetch(BASE ? `${BASE}/snapshot.json` : "./snapshot.json", { cache: "no-store" });
  if (!res.ok) throw new Error(`snapshot ${res.status}`);
  const snap = (await res.json()) as DeskSnapshot;
  if (snap.schemaVersion !== 3 || !snap.dashboard) throw new Error("snapshot schema mismatch");
  // Same reconciliation the artifact applies on load (2026-12-15
  // META fix): a published doc carrying a superseded same-day
  // provisional transition never serves it on the desk either.
  if (snap.dashboard.desk) snap.dashboard.desk = reconcileDeskDoc(snap.dashboard.desk);
  snapshotCache = snap;
  // D3 (2026-12-29 review): recompose after EVERY snapshot load,
  // including the first and every forced source refresh. Caching
  // the stored dashboard verbatim resurrected expired arms (the
  // stored pill/queue) until the next live-price refresh happened
  // to recompose.
  dashboardCache = recompose(snap, structuredClone(snap.dashboard));
  return snap;
}

function zonesFileOf(snap: DeskSnapshot) {
  return {
    generatedAt: snap.composeInputs.zonesGeneratedAt,
    tickers: new Map(Object.entries(snap.composeInputs.zonesEntries)),
  };
}

// Recompose the live-sensitive panels from current snapshot prices
// with the same shared functions the artifact server runs per serve:
// guard, peer groups, buy candidates, decision strips, rotation,
// status, timeline, action queue.
function recompose(snap: DeskSnapshot, dash: DashboardData): DashboardData {
  const now = new Date();
  const inputs = snap.composeInputs;
  const zonesFile = zonesFileOf(snap);
  const snapshots = dash.snapshots.map((s) => applyLiveValuation(s as Snapshot)) as DashboardData["snapshots"];
  const byTicker = new Map(snapshots.map((s) => [s.ticker, s]));
  const held = new Set(inputs.heldTickers);
  const guard = buildGuard({
    majorRows: inputs.majorRows,
    vixyChangePercent: byTicker.get("VIXY")?.changePercent ?? null,
    qqqPrice: byTicker.get("QQQ")?.price ?? null,
    qqqSma200: byTicker.get("QQQ")?.sma200 ?? null,
    now,
  });
  // Only a LIVE arm suffixes a chip (2026-12-29): trim-to-CASH is a
  // hold, expired/undated is not an instruction. Derived from the
  // risk doc at render time, never the stored transfers map, so a
  // snapshot published before the fix still renders one call.
  const liveTransfers = new Map(
    liveRiskTransfers(inputs.riskDoc, todayET(now), { guardActive: guard.eventActive, zonesFile }).map((t) => [t.source, { dest: t.dest, pct: t.pct }]),
  );
  const decisionStrips: DashboardData["decisionStrips"] = {};
  for (const ticker of held) {
    const row = byTicker.get(ticker);
    if (!row) continue;
    const cc = snap.completedCloses?.[ticker];
    const strip = buildDecisionStrip(
      buildZonesTrendlinesPayload(ticker, cc ? [{ date: cc.date, close: cc.close }] : [], zonesFile, { now }),
      row,
      now,
    );
    if (strip) {
      const transfer = liveTransfers.get(ticker);
      // D11/D3 regression (Dec 29, 2026): recompose must carry the
      // delta analyst (put-conversion) state through;
      // buildDecisionStrip sets analyst null and the stored strip
      // is the source.
      const analyst = dash.decisionStrips?.[ticker]?.analyst ?? null;
      decisionStrips[ticker] = { ...strip, analyst, ...(transfer ? { transfer } : {}) };
    }
  }
  // Destination gate quotes: live price/prevClose from the board
  // rows, VWAP from the snapshot / live-session refresh.
  const storedQuotes = new Map(inputs.destinationQuotes ?? []);
  const destinationQuotes = new Map<string, { price: number | null; prevClose: number | null; vwap: number | null }>();
  for (const t of liveRiskTransfers(inputs.riskDoc, todayET(now), { guardActive: guard.eventActive, zonesFile })) {
    const row = byTicker.get(t.dest);
    destinationQuotes.set(t.dest, {
      price: row?.price ?? storedQuotes.get(t.dest)?.price ?? null,
      prevClose: row?.prevClose ?? storedQuotes.get(t.dest)?.prevClose ?? null,
      vwap: storedQuotes.get(t.dest)?.vwap ?? null,
    });
  }
  return {
    ...dash,
    snapshots,
    guard,
    peerGroups: buildPeerGroups(snapshots as Snapshot[]),
    buyCandidates: buildBuyCandidates({
      deskGrades: dash.desk?.grades ?? null,
      byTicker: byTicker as Map<string, Snapshot>,
      pointsByTicker: new Map(Object.entries(inputs.buyPoints)),
      // Derive from the track itself so a snapshot composed before
      // the VOL fix still renders consistently; stored input is the
      // fallback only when the track stance is unknown.
      regimeOn: regimeOnOf(dash.strategyTrack) ?? inputs.regimeOn,
      guard,
      now,
    }),
    decisionStrips,
    // Regime line re-derived through shared buildToday so it can
    // never contradict the donut/candidates (VOL fix); the rest of
    // the stored Today strip (changes, position) stands.
    today: {
      ...dash.today,
      regimeLine: buildToday({
        desk: dash.desk, strategyTrack: dash.strategyTrack, irenSettings: null, now,
      }).regimeLine,
    },
    rotation: buildRotation({
      positions: new Map(inputs.rotationPositions),
      cash: inputs.cash,
      byTicker,
      zonesFile,
      riskDoc: inputs.riskDoc,
      track: dash.strategyTrack,
      guardActive: guard.eventActive,
      now,
    }),
    statusPill: buildStatusPill(inputs.riskDoc, inputs.vwapState, now, {
      destinationQuotes,
      zonesFile,
      irenClassification: decisionStrips["IREN"]?.classification ?? null,
      guardActive: guard.eventActive,
    }),
    catalystTimeline: buildCatalystTimeline(inputs.verifiedFull, inputs.macroCal, now),
    actionQueue: buildActionQueue({
      decisionStrips,
      riskDoc: inputs.riskDoc,
      vwap: inputs.vwapState,
      destinationFires: inputs.destinationFires,
      verifiedEarnings: new Map(inputs.verifiedEarnings),
      held,
      positionDetails: new Map(inputs.positionDetails),
      zonesFile,
      destinationQuotes,
      guardActive: guard.eventActive,
      now,
    }),
    sourcesCheckedAt: now.toISOString(),
  };
}

async function refreshLivePrices(): Promise<{ updated: number; failed: string[]; refreshedAt: string }> {
  const snap = await loadSnapshot();
  const dash = dashboardCache ?? structuredClone(snap.dashboard);
  const tickers = [...new Set([...dash.snapshots.map((s) => s.ticker), ...snap.composeInputs.heldTickers])];
  const res = await fetch(`${BASE}/api/live?tickers=${tickers.join(",")}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`live ${res.status}`);
  const body = (await res.json()) as { generated_at: string; quotes: Record<string, LiveQuote | null> };
  const failed: string[] = [];
  let updated = 0;
  for (const row of dash.snapshots) {
    const quote = body.quotes[row.ticker];
    if (!quote) {
      failed.push(row.ticker);
      continue;
    }
    Object.assign(row, applyLiveQuote(row, quote));
    if (quote.name) row.name = quote.name;
    if (quote.day_high != null) row.dayHigh = quote.day_high;
    if (quote.day_low != null) row.dayLow = quote.day_low;
    if (quote.week52_high != null) row.week52High = quote.week52_high;
    if (quote.week52_low != null) row.week52Low = quote.week52_low;
    row.asOf = quote.quote_time;
    updated++;
  }
  dash.refreshedAt = body.generated_at;
  // Destination VWAP refresh for the extension gate (2026-12-16).
  const refreshGuard = buildGuard({
    majorRows: snap.composeInputs.majorRows,
    vixyChangePercent: null, qqqPrice: null, qqqSma200: null,
  });
  for (const t of liveRiskTransfers(snap.composeInputs.riskDoc, todayET(), { guardActive: refreshGuard.eventActive, zonesFile: zonesFileOf(snap) })) {
    try {
      const live = await deskApi.getLiveSession({ ticker: t.dest });
      if (live.vwap != null) {
        const entries = new Map(snap.composeInputs.destinationQuotes ?? []);
        const prev = entries.get(t.dest) ?? { price: null, prevClose: null, vwap: null };
        entries.set(t.dest, { ...prev, vwap: live.vwap });
        snap.composeInputs.destinationQuotes = [...entries.entries()];
      }
    } catch { /* stored VWAP stands */ }
  }
  dashboardCache = recompose(snap, dash);
  return { updated, failed, refreshedAt: body.generated_at };
}

const ET_DATE = new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/New_York",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});
const ET_HM = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

function mondayOf(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
}

type DetailBar = TickerDetail["bars"][number];

function toDetailBars(bars: WorkerBar[], interval: "1d" | "1wk" | "1mo"): DetailBar[] {
  const dated = bars
    .filter((b) => b.close != null && b.open != null && b.high != null && b.low != null)
    .map((b) => {
      let date = ET_DATE.format(new Date(b.ts));
      if (interval === "1wk") date = mondayOf(date);
      else if (interval === "1mo") date = `${date.slice(0, 7)}-01`;
      return { ...b, date };
    })
    .sort((a, b) => a.date.localeCompare(b.date));
  // Yahoo stamps the in-progress weekly/monthly bar with the last
  // session's date; conversion collapses it onto the period key.
  // Duplicate categories break marker x-lookups (weekly/monthly
  // chips vanished, daily rendered) — keep the last bar per key.
  const deduped = dedupePeriodBars(dated);
  const closes = deduped.map((b) => b.close!);
  const e9 = emaSeries(closes, 9);
  const e21 = emaSeries(closes, 21);
  const e50 = emaSeries(closes, 50);
  const e200 = interval === "1wk" && closes.length >= 200 ? emaSeries(closes, 200) : closes.map(() => null);
  return deduped.map((b, i) => ({
    date: b.date,
    open: b.open,
    high: b.high,
    low: b.low,
    close: b.close,
    volume: b.volume,
    ema9: e9[i] ?? null,
    ema21: e21[i] ?? null,
    ema50: e50[i] ?? null,
    ema200: e200[i] ?? null,
  }));
}

// Weekly and monthly charts start where the dashboard's do. The worker
// sends ten years, which gave the 200-week line a different starting
// point here (typically 1.5% apart, over 5% for one name in ten).
const PERIOD_BARS_SINCE = "2021-01-01";
async function fetchHistory(ticker: string, interval: "1d" | "1wk" | "1mo") {
  const res = await fetch(`${BASE}/api/history?ticker=${ticker}&interval=${interval}`, { cache: "no-store" });
  if (!res.ok) return { name: null as string | null, bars: [] as WorkerBar[] };
  const body = (await res.json()) as { name: string | null; bars: WorkerBar[] };
  return interval === "1d" ? body : { ...body, bars: body.bars.filter((b) => b.ts >= PERIOD_BARS_SINCE) };
}

export const deskApi: DashboardApi = {
  async getDashboard() {
    const snap = await loadSnapshot();
    if (!dashboardCache) dashboardCache = recompose(snap, structuredClone(snap.dashboard));
    return dashboardCache;
  },

  async getTickerDetail({ ticker }) {
    const snap = await loadSnapshot();
    const dash = dashboardCache ?? snap.dashboard;
    const input = snap.detailInputs[ticker];
    const row = dash.snapshots.find((s) => s.ticker === ticker) ?? null;
    const deskGrade = dash.desk?.grades[ticker];
    const gradeSince = dash.desk?.gradeSince?.[ticker] ?? null;
    const tenureDays =
      gradeSince && dash.desk?.capturedAt
        ? Math.round((new Date(`${dash.desk.capturedAt.slice(0, 10)}T00:00:00Z`).getTime() - new Date(`${gradeSince}T00:00:00Z`).getTime()) / 86400000)
        : null;
    const deskInfo = deskGrade
      ? {
          grade: deskGrade,
          deskAsOf: dash.desk?.deskAsOf ?? null,
          change: dash.desk?.lastChanges[ticker] ?? null,
          gradeSince,
          tenureDays: tenureDays != null && tenureDays >= 0 ? tenureDays : null,
        }
      : null;
    // Artifact parity: no snapshot row = not a served ticker (IRE,
    // AVAV, ASTS have no detail view), desk/gradeState still served.
    if (!row) {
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
        gradeTimeline: [],
        gradeState: dash.grades ? { lastReset: dash.grades.lastReset, nextReset: dash.grades.nextReset } : null,
        valuationPeerGroup: null,
        chartLevels: [],
        desk: deskInfo,
        analyst: null,
        scenarioSim: null,
      positionHeader: null,
      } satisfies TickerDetail;
    }
    const now = new Date();
    const inputs = snap.composeInputs;
    const [daily, weekly, monthly] = await Promise.all([
      fetchHistory(ticker, "1d"),
      fetchHistory(ticker, "1wk"),
      fetchHistory(ticker, "1mo"),
    ]);
    const bars = toDetailBars(daily.bars, "1d").slice(-260);
    // Fill period gaps from daily bars so every marker month has a
    // candle (repairPeriodTail aggregates real daily OHLCV).
    const dailyPoints: Bar[] = bars.map((b) => ({ date: b.date, open: b.open, high: b.high, low: b.low, close: b.close, volume: b.volume }));
    const mondayKey = (d: string) => { const x = new Date(`${d}T12:00:00Z`); x.setUTCDate(x.getUTCDate() - ((x.getUTCDay() + 6) % 7)); return x.toISOString().slice(0, 10); };
    const weeklyBars = toDetailBars(
      repairPeriodTail(toDetailBars(weekly.bars, "1wk"), dailyPoints, mondayKey).map((b) => ({ ts: `${b.date}T12:00:00Z`, open: b.open, high: b.high, low: b.low, close: b.close, volume: b.volume })),
      "1wk",
    );
    const monthlyBars = toDetailBars(
      repairPeriodTail(toDetailBars(monthly.bars, "1mo"), dailyPoints, (d) => `${d.slice(0, 7)}-01`).map((b) => ({ ts: `${b.date}T12:00:00Z`, open: b.open, high: b.high, low: b.low, close: b.close, volume: b.volume })),
      "1mo",
    );
    const allSnaps = dash.snapshots.map((s) => applyLiveValuation(s as Snapshot)) as DashboardData["snapshots"];
    const snapshotRow = { ...(allSnaps.find((s) => s.ticker === ticker) ?? row), name: daily.name ?? row.name };
    const points: Bar[] = bars.map((b) => ({ date: b.date, open: b.open, high: b.high, low: b.low, close: b.close, volume: b.volume }));
    const zonesTrendlines = buildZonesTrendlinesPayload(
      ticker,
      bars.map((b) => ({ date: b.date, close: b.close })),
      zonesFileOf(snap),
      { now, computedFallback: (pts) => computeZonesTrendlines(pts as Bar[]) },
    );
    const held = new Set(inputs.heldTickers);
    let decisionStrip = held.has(ticker) ? buildDecisionStrip(zonesTrendlines, snapshotRow, now) : null;
    const transfer = liveRiskTransfers(inputs.riskDoc, todayET(now), {
      guardActive: buildLiveGuard(inputs.majorRows, now) != null,
      zonesFile: zonesFileOf(snap),
    }).find((t) => t.source === ticker);
    if (decisionStrip && transfer) decisionStrip = { ...decisionStrip, transfer: { dest: transfer.dest, pct: transfer.pct } };
    // The put-conversion watch, as on the board and the dashboard's detail.
    if (decisionStrip) decisionStrip = { ...decisionStrip, analyst: dash.decisionStrips?.[ticker]?.analyst ?? null };

    const settings = dash.settings.find((s) => s.ticker === ticker) ?? null;
    const { levels, levelsSource } = levelsForTicker(settings, snapshotRow as Snapshot, points);
    const liveGuard = buildLiveGuard(inputs.majorRows, now);
    const liveDowngrade = buildLiveDowngrade({
      vixyChangePercent: allSnaps.find((s) => s.ticker === "VIXY")?.changePercent ?? null,
      qqqPrice: allSnaps.find((s) => s.ticker === "QQQ")?.price ?? null,
      qqqSma200: allSnaps.find((s) => s.ticker === "QQQ")?.sma200 ?? null,
    });
    const actionable = buildActionable(
      snapshotRow as Snapshot,
      actionableLevelsFor(levels, zonesTrendlines),
      (allSnaps.find((s) => s.ticker === "QQQ") as Snapshot | undefined) ?? null,
      (settings?.shares ?? 0) > 0,
      liveGuard,
      liveDowngrade,
    );
    const valuationPeerGroup = peerGroupFor(ticker, buildPeerGroups(allSnaps as Snapshot[]));
    const analyst = buildAnalyst({
      ticker,
      entry: input?.grade?.grade
        ? {
            grade: input.grade.grade,
            vetoCap: input.grade.vetoCap,
            action: input.grade.lookthrough ? (input.grade.action ?? null) : null,
            lookthroughReasons: input.grade.lookthrough ? input.grade.reasons : null,
          }
        : null,
      snap: snapshotRow as Snapshot,
      allSnaps: allSnaps as Snapshot[],
      valuationPeerGroup,
      toneRec: input?.toneRec ?? null,
      toneStale: dash.grades?.toneStale ?? false,
    });
    const position = new Map(inputs.positionDetails).get(ticker);
    const scenarioSim = buildScenarioSim({
      ticker,
      kind: position?.kind ?? null,
      individualShares: inputs.individualShares[ticker] ?? 0,
      beta: snapshotRow.beta,
      close:
        snap.completedCloses?.[ticker] &&
        (!input?.zonesEntry || snap.completedCloses[ticker]!.date >= input.zonesEntry.as_of)
          ? snap.completedCloses[ticker]!.close
          : (input?.zonesEntry?.last_close ?? snapshotRow.price),
      zonesAsOf: input?.zonesEntry?.as_of ?? null,
      decisionStrip,
      snap: snapshotRow,
      call: inputs.scenarioCall
        ? { ...inputs.scenarioCall, tickers: new Set(inputs.scenarioCall.tickers) }
        : null,
      majorRows: inputs.majorRows,
      now,
    });
    const mergedMarkers: ChartMarker[] = mergeGradeMarkers(
      input?.sleeveMarkers ?? [],
      deriveDeskTransitions(dash.desk?.transitions?.[ticker] ?? [], bars),
      input?.historyMarkers ?? [],
    );
    const gradeMarkers = resolveMarkerBars(mergedMarkers, bars, weeklyBars, monthlyBars);
    return {
      found: true,
      snapshot: snapshotRow,
      bars,
      weeklyBars,
      monthlyBars,
      zonesTrendlines,
      decisionStrip,
      ireShares: ticker === "IREN" ? dash.ireShares : null,
      nextCatalyst: buildNextCatalyst({ ticker, earnRows: inputs.earnRows, majorRows: inputs.majorRows, now }),
      levels,
      levelsSource,
      actionable,
      settings,
      liveGuard,
      liveDowngrade,
      earningsBlock: buildEarningsBlock({ ticker, nameBlocks: inputs.nameBlocks, earnRows: inputs.earnRows, now }),
      gradeMarkers,
      gradeTimeline: input?.gradeTimeline ?? [],
      gradeState: dash.grades ? { lastReset: dash.grades.lastReset, nextReset: dash.grades.nextReset } : null,
      valuationPeerGroup,
      chartLevels: buildChartLevels(levels),
      desk: deskInfo,
      analyst,
      scenarioSim,
      positionHeader: snap.positionHeaders?.[ticker] ?? null,
    } as TickerDetail;
  },

  async getIntraday({ ticker }): Promise<IntradayData> {
    const res = await fetch(`${BASE}/api/intraday?ticker=${ticker}`, { cache: "no-store" });
    if (!res.ok) return { available: false, interval: null, note: null, bars: [] };
    const body = (await res.json()) as { bars15: WorkerBar[]; bars1: WorkerBar[] };
    // Regular session only, like the dashboard: the worker's bars carry
    // pre-market and after-hours too, which drew extra candles here.
    const bars15 = body.bars15.filter((b) => {
      const hm = ET_HM.format(new Date(b.ts));
      return b.close != null && hm >= "09:30" && hm < "16:00";
    });
    if (bars15.length < 2) return { available: false, interval: null, note: null, bars: [] };
    const closes = bars15.map((b) => b.close!);
    const e9 = emaSeries(closes, 9);
    const e21 = emaSeries(closes, 21);
    // Regular-session VWAP per ET session from 1-minute bars.
    const vwapPoints: { t: number; session: string; vwap: number }[] = [];
    let session = "";
    let cumPV = 0;
    let cumV = 0;
    for (const b of body.bars1) {
      if (b.close == null || b.volume == null) continue;
      const d = new Date(b.ts);
      const hm = ET_HM.format(d);
      if (hm < "09:30" || hm >= "16:00") continue;
      const s = ET_DATE.format(d);
      if (s !== session) {
        session = s;
        cumPV = 0;
        cumV = 0;
      }
      const typical = ((b.high ?? b.close) + (b.low ?? b.close) + b.close) / 3;
      cumPV += typical * b.volume;
      cumV += b.volume;
      if (cumV > 0) vwapPoints.push({ t: d.getTime(), session: s, vwap: cumPV / cumV });
    }
    return {
      available: true,
      interval: "15m",
      note: null,
      bars: bars15.map((b, i) => {
        const end = new Date(b.ts).getTime() + 15 * 60 * 1000;
        const s = ET_DATE.format(new Date(b.ts));
        let vwap: number | null = null;
        for (const p of vwapPoints) {
          if (p.t >= end) break;
          if (p.session === s) vwap = p.vwap;
        }
        return {
          ts: b.ts,
          open: b.open,
          high: b.high,
          low: b.low,
          close: b.close,
          volume: b.volume,
          ema9: e9[i] ?? null,
          ema21: e21[i] ?? null,
          vwap,
        };
      }),
    };
  },

  async getLiveSession({ ticker }): Promise<LiveSessionData> {
    const res = await fetch(`${BASE}/api/live-session?ticker=${ticker}`, { cache: "no-store" });
    if (!res.ok) return { available: false, price: null, vwap: null, bar: null, asOf: null };
    const body = (await res.json()) as { bars: WorkerBar[] };
    const today = todayET();
    const regular = body.bars.filter((b) => {
      if (b.close == null) return false;
      const d = new Date(b.ts);
      const hm = ET_HM.format(d);
      return ET_DATE.format(d) === today && hm >= "09:30" && hm < "16:00";
    });
    const last = regular[regular.length - 1];
    if (!last || last.close == null) return { available: false, price: null, vwap: null, bar: null, asOf: null };
    let cumPV = 0;
    let cumV = 0;
    let high = -Infinity;
    let low = Infinity;
    let volume = 0;
    for (const b of regular) {
      const typical = ((b.high ?? b.close!) + (b.low ?? b.close!) + b.close!) / 3;
      if (b.volume != null) {
        cumPV += typical * b.volume;
        cumV += b.volume;
        volume += b.volume;
      }
      high = Math.max(high, b.high ?? b.close!);
      low = Math.min(low, b.low ?? b.close!);
    }
    return {
      available: true,
      price: last.close,
      vwap: cumV > 0 ? cumPV / cumV : null,
      bar: {
        date: today,
        open: regular[0]?.open ?? last.close,
        high,
        low,
        close: last.close,
        volume,
      },
      asOf: last.ts,
    };
  },

  async updateSettings() {
    throw new Error("DeepMatter desk is read-only; edit levels in the stock dashboard");
  },

  // Branch + backtest gate is artifact-only (approvals cannot live on
  // a static snapshot); the panel is hidden on the desk.
  async getChangeGate() {
    return { proposals: [] };
  },
  async registerChangeProposal(): Promise<{ id: number }> {
    throw new Error("DeepMatter desk is read-only; register branch changes in the stock dashboard");
  },
  async recordBacktestResult(): Promise<{ ok: true; status: string; headline: string }> {
    throw new Error("DeepMatter desk is read-only; record backtests in the stock dashboard");
  },
  async approveChangeProposal(): Promise<{ ok: true }> {
    throw new Error("DeepMatter desk is read-only; approve in the stock dashboard");
  },
  async markChangeMerged(): Promise<{ ok: true }> {
    throw new Error("DeepMatter desk is read-only; record merges in the stock dashboard");
  },

  async refreshDashboard() {
    await loadSnapshot(true);
    const live = await refreshLivePrices();
    return { ok: true, updated: live.updated, failed: live.failed, refreshedAt: live.refreshedAt };
  },

  async refreshPrices() {
    const live = await refreshLivePrices();
    return { ok: true, updated: live.updated, failed: live.failed, refreshedAt: live.refreshedAt };
  },

  async refreshSources() {
    const snap = await loadSnapshot(true);
    return {
      ok: true as const,
      refreshedAt: new Date().toISOString(),
      deskCapturedAt: snap.dashboard.desk?.capturedAt ?? null,
    };
  },
};
