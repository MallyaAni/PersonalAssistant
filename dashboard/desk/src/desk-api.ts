// Desk data adapter: implements the shared DashboardApi against the
// published snapshot.json (same source files + same composition code
// as the artifact) and the Access-gated live worker (/api/live,
// /api/history, /api/intraday, /api/live-session — tickers only).
// Rendering is entirely the shared DashboardApp; this file is data.

import {
  buildActionQueue,
  buildCatalystTimeline,
  buildDecisionStrip,
  buildRotation,
  buildStatusPill,
  buildZonesTrendlinesPayload,
  emaSeries,
  todayET,
  tradingDaysUntil,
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
  brakeOverride: { asOf: string } | null;
}

interface DetailInput {
  zonesEntry: ZonesFileEntry | null;
  grade: {
    grade: string | null;
    priorGrade: string | null;
    conviction: number | null;
    vetoCap: string | null;
    reasons: { fund: string; value: string; rot: string; sent: string } | null;
  } | null;
  shares: number | null;
}

interface DeskSnapshot {
  schemaVersion: number;
  generated_at: string;
  dashboard: DashboardData;
  detailInputs: Record<string, DetailInput>;
  composeInputs: ComposeInputs;
}

interface LiveQuote {
  ticker: string;
  price: number;
  prev_close: number | null;
  pct: number | null;
  quote_time: string | null;
  name: string | null;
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
  if (snap.schemaVersion !== 2 || !snap.dashboard) throw new Error("snapshot schema mismatch");
  snapshotCache = snap;
  dashboardCache = structuredClone(snap.dashboard);
  return snap;
}

function zonesFileOf(snap: DeskSnapshot) {
  return {
    generatedAt: snap.composeInputs.zonesGeneratedAt,
    tickers: new Map(Object.entries(snap.composeInputs.zonesEntries)),
  };
}

// Recompose the live-sensitive panels from current snapshot prices
// with the same shared functions the artifact server runs per serve.
function recompose(snap: DeskSnapshot, dash: DashboardData): DashboardData {
  const now = new Date();
  const inputs = snap.composeInputs;
  const zonesFile = zonesFileOf(snap);
  const byTicker = new Map(dash.snapshots.map((s) => [s.ticker, s]));
  const held = new Set(inputs.heldTickers);
  const decisionStrips: DashboardData["decisionStrips"] = {};
  for (const ticker of held) {
    const row = byTicker.get(ticker);
    const priceSnap = row ?? {
      ticker,
      price: inputs.zonesEntries[ticker]?.last_close ?? null,
      extPrice: null,
      extSession: null,
      extAsOf: null,
    };
    const strip = buildDecisionStrip(
      buildZonesTrendlinesPayload(ticker, [], zonesFile, { now }),
      priceSnap,
      now,
    );
    if (strip) {
      const transfer = inputs.transfers[ticker];
      decisionStrips[ticker] = transfer ? { ...strip, transfer } : strip;
    }
  }
  return {
    ...dash,
    decisionStrips,
    rotation: buildRotation({
      positions: new Map(inputs.rotationPositions),
      cash: inputs.cash,
      byTicker,
      zonesFile,
      riskDoc: inputs.riskDoc,
      track: dash.strategyTrack,
      now,
    }),
    statusPill: buildStatusPill(inputs.riskDoc, inputs.vwapState, inputs.brakeOverride, now),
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
    row.price = quote.price;
    row.prevClose = quote.prev_close;
    row.change = quote.prev_close != null ? quote.price - quote.prev_close : null;
    row.changePercent = quote.pct;
    if (quote.name) row.name = quote.name;
    row.asOf = quote.quote_time;
    updated++;
  }
  dash.refreshedAt = body.generated_at;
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
    .filter((b) => b.close != null)
    .map((b) => {
      let date = ET_DATE.format(new Date(b.ts));
      if (interval === "1wk") date = mondayOf(date);
      else if (interval === "1mo") date = `${date.slice(0, 7)}-01`;
      return { ...b, date };
    })
    .sort((a, b) => a.date.localeCompare(b.date));
  const closes = dated.map((b) => b.close!);
  const e9 = emaSeries(closes, 9);
  const e21 = emaSeries(closes, 21);
  const e50 = emaSeries(closes, 50);
  const e200 = interval === "1wk" && closes.length >= 200 ? emaSeries(closes, 200) : closes.map(() => null);
  return dated.map((b, i) => ({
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

async function fetchHistory(ticker: string, interval: "1d" | "1wk" | "1mo") {
  const res = await fetch(`${BASE}/api/history?ticker=${ticker}&interval=${interval}`, { cache: "no-store" });
  if (!res.ok) return { name: null as string | null, bars: [] as WorkerBar[] };
  return (await res.json()) as { name: string | null; bars: WorkerBar[] };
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
    if (!input && !row) {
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
        gradeState: null,
        valuationPeerGroup: null,
        chartLevels: [],
        desk: null,
        analyst: null,
        scenarioSim: null,
      } satisfies TickerDetail;
    }
    const [daily, weekly, monthly] = await Promise.all([
      fetchHistory(ticker, "1d"),
      fetchHistory(ticker, "1wk"),
      fetchHistory(ticker, "1mo"),
    ]);
    const bars = toDetailBars(daily.bars, "1d").slice(-260);
    const weeklyBars = toDetailBars(weekly.bars, "1wk");
    const monthlyBars = toDetailBars(monthly.bars, "1mo");
    const snapshotRow = row
      ? { ...row, name: daily.name ?? row.name }
      : {
          ...structuredClone(dash.snapshots[0]!),
          ticker,
          name: daily.name ?? ticker,
          price: input?.zonesEntry?.last_close ?? null,
          atr14: input?.zonesEntry?.atr14 ?? null,
        };
    const zonesTrendlines = buildZonesTrendlinesPayload(
      ticker,
      bars.map((b) => ({ date: b.date, close: b.close })),
      zonesFileOf(snap),
    );
    const held = new Set(snap.composeInputs.heldTickers);
    let decisionStrip = held.has(ticker) ? buildDecisionStrip(zonesTrendlines, snapshotRow) : null;
    const transfer = snap.composeInputs.transfers[ticker];
    if (decisionStrip && transfer) decisionStrip = { ...decisionStrip, transfer };
    const deskGrade = dash.desk?.grades[ticker];
    const gradeSince = dash.desk?.gradeSince?.[ticker] ?? null;
    const tenureDays =
      gradeSince && dash.desk?.capturedAt
        ? Math.round(
            (new Date(`${dash.desk.capturedAt.slice(0, 10)}T00:00:00Z`).getTime() -
              new Date(`${gradeSince}T00:00:00Z`).getTime()) /
              86400000,
          )
        : null;
    const transitions = dash.desk?.transitions?.[ticker] ?? [];
    const resolveBarDate = (date: string, series: DetailBar[]) => {
      let found: string | null = null;
      for (const b of series) if (b.date <= date) found = b.date;
      return found;
    };
    const gradeMarkers: TickerDetail["gradeMarkers"] = transitions.map((t) => ({
      date: t.date,
      type: "GradeChange" as const,
      price: 0,
      sharesBefore: null,
      sharesAfter: null,
      pctBefore: 0,
      pctAfter: 0,
      reason: `Desk grade changed to ${t.to} — Desk snapshot ${t.date}`,
      source: "desk",
      barDate: resolveBarDate(t.date, bars),
      weekBarDate: resolveBarDate(mondayOf(t.date), weeklyBars),
      monthBarDate: resolveBarDate(`${t.date.slice(0, 7)}-01`, monthlyBars),
      origin: "desk" as const,
      grade: t.to,
      conviction: null,
      gradeLabel: t.to,
    }));
    const next = dash.catalystTimeline.find((c) => c.date > todayET());
    const levels: TickerDetail["levels"] = [];
    if (zonesTrendlines) {
      for (const z of zonesTrendlines.supportZones)
        levels.push({ label: `Support zone ${z.lo}–${z.hi}`, price: z.lo, kind: "support", priceHi: z.hi });
      for (const z of zonesTrendlines.resistanceZones)
        levels.push({ label: `Resistance zone ${z.lo}–${z.hi}`, price: z.lo, kind: "resistance", priceHi: z.hi });
      for (const target of zonesTrendlines.targets)
        levels.push({ label: "Sell target", price: target, kind: "target" });
    }
    return {
      found: true,
      snapshot: snapshotRow,
      bars,
      weeklyBars,
      monthlyBars,
      zonesTrendlines,
      decisionStrip,
      ireShares: ticker === "IREN" ? dash.ireShares : null,
      nextCatalyst: next
        ? { label: next.label, date: next.date, tradingDays: tradingDaysUntil(next.date) }
        : null,
      levels,
      levelsSource: zonesTrendlines?.source ?? "none",
      actionable: null,
      settings:
        input?.shares != null
          ? { ticker, shares: input.shares, entryPrice: null, levels, note: null, noteUntil: null }
          : null,
      liveGuard: null,
      liveDowngrade: null,
      earningsBlock: null,
      gradeMarkers,
      gradeState: dash.grades
        ? { lastReset: dash.grades.lastReset, nextReset: dash.grades.nextReset }
        : null,
      valuationPeerGroup: null,
      chartLevels: levels,
      desk: deskGrade
        ? {
            grade: deskGrade,
            deskAsOf: dash.desk?.deskAsOf ?? null,
            change: dash.desk?.lastChanges[ticker] ?? null,
            gradeSince,
            tenureDays: tenureDays != null && tenureDays >= 0 ? tenureDays : null,
          }
        : null,
      analyst:
        input?.grade?.grade && input.grade.reasons
          ? {
              grade: input.grade.grade,
              vetoCap: input.grade.vetoCap,
              toneStale: dash.grades?.toneStale ?? false,
              reasons: { ...input.grade.reasons, sentDate: null },
            }
          : null,
      scenarioSim: null,
    } satisfies TickerDetail;
  },

  async getIntraday({ ticker }): Promise<IntradayData> {
    const res = await fetch(`${BASE}/api/intraday?ticker=${ticker}`, { cache: "no-store" });
    if (!res.ok) return { available: false, interval: null, note: null, bars: [] };
    const body = (await res.json()) as { bars15: WorkerBar[]; bars1: WorkerBar[] };
    const bars15 = body.bars15.filter((b) => b.close != null);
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
          if (p.session === s && p.t <= end) vwap = p.vwap;
          else if (p.t > end) break;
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
