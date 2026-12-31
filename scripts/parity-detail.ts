// Parity detail composition check: compose every ticker's detail
// payload from the published desk snapshot inputs with the SAME
// shared builders desk-api runs, asserting populated-or-honest-null
// for every field, all 67 tickers. Daily bars come from the builder
// cache (real Yahoo bars); weekly/monthly bars are aggregated from
// them for marker-containment assertions. Run by parity-check.py;
// also runnable directly: bun scripts/parity-detail.ts
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import {
  actionableLevelsFor,
  applyLiveValuation,
  buildActionable,
  buildAnalyst,
  buildChartLevels,
  buildDecisionStrip,
  buildEarningsBlock,
  buildLiveDowngrade,
  buildLiveGuard,
  buildNextCatalyst,
  buildPeerGroups,
  buildScenarioSim,
  buildZonesTrendlinesPayload,
  computeZonesTrendlines,
  dedupePeriodBars,
  intradayMarkerBarKey,
  levelsForTicker,
  mondayOf,
  peerGroupFor,
  repairPeriodTail,
  resolveMarkerBars,
  type Bar,
  type Snapshot,
} from "../dashboard/shared/compose";

const root = join(homedir(), "workspace/stock-system");
const snap = JSON.parse(readFileSync(join(root, "site/snapshot.json"), "utf8"));
const cache = JSON.parse(readFileSync(join(root, "site/.desk-cache.json"), "utf8"));
const dash = snap.dashboard;
const inputs = snap.composeInputs;
const fails: string[] = [];
const chk = (cond: unknown, msg: string) => { if (!cond) fails.push(msg); };

const allSnaps = dash.snapshots.map((s: Snapshot) => applyLiveValuation(s));
const byTicker = new Map(allSnaps.map((s: Snapshot) => [s.ticker, s]));
const peerGroups = buildPeerGroups(allSnaps);
const zonesFile = {
  generatedAt: inputs.zonesGeneratedAt,
  tickers: new Map(Object.entries(inputs.zonesEntries)),
};
const now = new Date(snap.generated_at);
const liveGuard = buildLiveGuard(inputs.majorRows, now);
const liveDowngrade = buildLiveDowngrade({
  vixyChangePercent: byTicker.get("VIXY")?.changePercent ?? null,
  qqqPrice: byTicker.get("QQQ")?.price ?? null,
  qqqSma200: byTicker.get("QQQ")?.sma200 ?? null,
});

function aggregate(points: Bar[], keyOf: (d: string) => string): Bar[] {
  const out = new Map<string, Bar>();
  for (const p of points) {
    const k = keyOf(p.date);
    const cur = out.get(k);
    if (!cur) out.set(k, { ...p, date: k });
    else {
      cur.high = Math.max(cur.high ?? -Infinity, p.high ?? -Infinity);
      cur.low = Math.min(cur.low ?? Infinity, p.low ?? Infinity);
      cur.close = p.close;
      cur.volume = (cur.volume ?? 0) + (p.volume ?? 0);
    }
  }
  return dedupePeriodBars([...out.values()].sort((a, b) => a.date.localeCompare(b.date)));
}

let scenarioHeld = 0;
let analystCount = 0;
let peerCount = 0;
let markerCounts = { daily: 0, weekly: 0, monthly: 0, intraday: 0, total: 0 };

for (const row of allSnaps) {
  const ticker = row.ticker;
  const input = snap.detailInputs[ticker];
  chk(input, `${ticker} detailInputs missing`);
  if (!input) continue;
  const points: Bar[] = cache.charts[ticker]?.data?.points ?? [];
  // Young listings cannot have 260 bars: DRAM (Roundhill Memory ETF)
  // first traded 2026-04-02, so its full history through the Dec 16
  // close is 179 bars. Assert it carries essentially that full
  // history from listing, never a truncated series; every other
  // name keeps the 260-bar rule.
  if (ticker === "DRAM") {
    chk(points.length >= 170 && (points[0]?.date ?? "") <= "2026-04-03",
      `${ticker} young-listing bars ${points.length} from ${points[0]?.date} (listed 2026-04-02)`);
  } else {
    chk(points.length >= 260, `${ticker} cached bars ${points.length} < 260`);
  }
  const bars = points.slice(-260);
  const weekly = aggregate(points, mondayOf);
  const monthly = aggregate(points, (d) => `${d.slice(0, 7)}-01`);
  // Current partial month candle (2026-12-13 SNDK/IREN Dec defect):
  // monthly series must include the daily series' current month with
  // full OHLC, even when the provider tail is missing that month or
  // carries it stamped last-session with null open/high/low.
  {
    const monthKey = (d: string) => `${d.slice(0, 7)}-01`;
    const curMonth = monthKey(points[points.length - 1]!.date);
    const lastClose = points[points.length - 1]!.close;
    chk(monthly[monthly.length - 1]?.date === curMonth, `${ticker} monthly last ${monthly[monthly.length - 1]?.date} != current month ${curMonth}`);
    const truncated = monthly.filter((b) => b.date < curMonth);
    const repaired = repairPeriodTail(truncated, points, monthKey);
    chk(repaired.length === truncated.length + 1, `${ticker} monthly count ${repaired.length} != ${truncated.length}+1 (current month)`);
    const tail = repaired[repaired.length - 1]!;
    chk(tail.date === curMonth && tail.open != null && tail.high != null && tail.low != null && tail.close === lastClose,
      `${ticker} current-month candle incomplete ${JSON.stringify(tail)}`);
    const nullTail = repairPeriodTail(
      [...truncated, { date: points[points.length - 1]!.date, open: null, high: null, low: null, close: lastClose, volume: null }],
      points, monthKey,
    );
    const nt = nullTail[nullTail.length - 1]!;
    chk(nullTail.length === repaired.length && nt.date === curMonth && nt.open != null && nt.high != null && nt.low != null,
      `${ticker} null-OHLC current-month bar not rebuilt ${JSON.stringify(nt)}`);
  }
  const zt = buildZonesTrendlinesPayload(ticker, bars.map((b) => ({ date: b.date, close: b.close })), zonesFile as never, {
    now,
    computedFallback: (pts) => computeZonesTrendlines(pts as Bar[]),
  });
  const settings = dash.settings.find((s: { ticker: string }) => s.ticker === ticker) ?? null;
  const { levels } = levelsForTicker(settings, row, bars);
  chk(levels.length > 0, `${ticker} levels empty`);
  chk(buildChartLevels(levels).length > 0, `${ticker} chartLevels empty`);
  const actionable = buildActionable(row, actionableLevelsFor(levels, zt), byTicker.get("QQQ") ?? null, (settings?.shares ?? 0) > 0, liveGuard, liveDowngrade);
  chk(actionable && actionable.headline, `${ticker} actionable missing/headline empty`);
  const peer = peerGroupFor(ticker, peerGroups);
  const etf = ["QQQ", "SPY", "XLE", "SCHD", "VIXY", "DRAM", "SMH", "VOO", "SCHG", "QUAL", "MOAT", "DGRO", "AVUV"].includes(ticker);
  if (etf) chk(peer == null, `${ticker} ETF must have honest-null peer group`);
  else { chk(peer != null, `${ticker} valuationPeerGroup missing`); if (peer) peerCount++; }
  const analyst = buildAnalyst({
    ticker,
    entry: input.grade?.grade ? { grade: input.grade.grade, vetoCap: input.grade.vetoCap } : null,
    snap: row, allSnaps, valuationPeerGroup: peer,
    toneRec: input.toneRec ?? null, toneStale: dash.grades?.toneStale ?? false,
  });
  chk(input.grade?.grade ? analyst != null : analyst == null, `${ticker} analyst ${input.grade?.grade ? "missing" : "must be honest-null (ungraded)"}`);
  if (analyst) {
    analystCount++;
    for (const k of ["fund", "value", "rot", "sent"] as const)
      chk(analyst.reasons[k]?.length > 0, `${ticker} analyst.${k} empty`);
    if (input.toneRec) chk(analyst.reasons.sentDate === input.toneRec.reaction_date, `${ticker} sentDate ${analyst.reasons.sentDate} != tone ${input.toneRec.reaction_date}`);
    else chk(analyst.reasons.sentDate == null, `${ticker} sentDate without tone record`);
  }
  const strip = dash.decisionStrips[ticker] ?? null;
  const position = new Map(inputs.positionDetails).get(ticker) as { kind: string | null } | undefined;
  const scenario = buildScenarioSim({
    ticker, kind: position?.kind ?? null,
    individualShares: inputs.individualShares[ticker] ?? 0,
    beta: row.beta, close: input.zonesEntry?.last_close ?? row.price,
    zonesAsOf: input.zonesEntry?.as_of ?? null,
    decisionStrip: strip, snap: row,
    call: inputs.scenarioCall ? { ...inputs.scenarioCall, tickers: new Set(inputs.scenarioCall.tickers) } : null,
    majorRows: inputs.majorRows, now,
  });
  const shouldScenario = position?.kind === "shares" && (inputs.individualShares[ticker] ?? 0) > 1;
  if (shouldScenario) {
    chk(scenario != null, `${ticker} held scenarioSim missing`);
    if (scenario) {
      scenarioHeld++;
      chk(scenario.beta === row.beta, `${ticker} scenario beta mismatch`);
      for (const p of scenario.paths)
        chk(Math.abs(p.price - Math.round(scenario.anchor * (1 + (scenario.beta * p.qqqMove) / 100) * 100) / 100) < 0.011, `${ticker} scenario path arithmetic`);
    }
  } else chk(scenario == null, `${ticker} scenarioSim must be null (not Individual holding >1)`);
  const next = buildNextCatalyst({ ticker, earnRows: inputs.earnRows, majorRows: inputs.majorRows, now });
  chk(next != null, `${ticker} nextCatalyst missing`);
  if (next) {
    const own = inputs.earnRows.filter((e: { ticker: string; eventDate: string }) => e.ticker === ticker && e.eventDate > snap.generated_at.slice(0, 10)).sort((a: never, b: never) => 0)[0];
    const major = inputs.majorRows.filter((m: { eventDate: string }) => m.eventDate > snap.generated_at.slice(0, 10)).sort((a: { eventDate: string }, b: { eventDate: string }) => a.eventDate.localeCompare(b.eventDate))[0];
    const expected = [own?.eventDate, major?.eventDate].filter(Boolean).sort()[0];
    chk(next.date === expected, `${ticker} nextCatalyst ${next.date} != expected ${expected}`);
  }
  const block = buildEarningsBlock({ ticker, nameBlocks: inputs.nameBlocks, earnRows: inputs.earnRows, now });
  const ownSoon = inputs.earnRows.some((e: { ticker: string; eventDate: string }) => {
    if (e.ticker !== ticker) return false;
    const d = Math.round((Date.parse(e.eventDate) - Date.parse(snap.generated_at.slice(0, 10))) / 86400000);
    return d >= 1 && d <= 5;
  });
  chk(ownSoon ? block != null : true, `${ticker} earningsBlock missing despite earnings within 5d`);
  // Markers: sleeve + uniform daily grade markers resolve on every
  // timeframe (Ani Dec 31: first grade and change dates only, new grade
  // only, no strip, no Desk overlay). Counts locked for three names.
  const _expChanges: Record<string, number> = { IREN: 4, CRDO: 36, NVDA: 18 };
  if (ticker in _expChanges)
    chk((input.historyMarkers ?? []).length === _expChanges[ticker],
      `${ticker} historyMarkers ${(input.historyMarkers ?? []).length} != ${_expChanges[ticker]} first grade and daily changes`);
  chk(!(input as { gradeTimeline?: unknown }).gradeTimeline, `${ticker} gradeTimeline strip payload still present`);
  const merged = [...(input.sleeveMarkers ?? []), ...(input.historyMarkers ?? [])]
    .sort((a, b) => a.date.localeCompare(b.date));
  const resolved = resolveMarkerBars(merged, bars, weekly, monthly);
  for (const m of resolved) {
    markerCounts.total++;
    if (m.barDate) markerCounts.daily++;
    if (m.weekBarDate) markerCounts.weekly++;
    if (m.monthBarDate) markerCounts.monthly++;
    // A transition inside the daily window must resolve weekly+monthly.
    if (m.date >= bars[0]!.date && m.date <= bars[bars.length - 1]!.date) {
      chk(m.weekBarDate != null, `${ticker} marker ${m.date} no weekly bar`);
      chk(m.monthBarDate != null, `${ticker} marker ${m.date} no monthly bar`);
    }
    if (m.weekBarDate) chk(mondayOf(m.date) === m.weekBarDate, `${ticker} marker ${m.date} week ${m.weekBarDate} != monday ${mondayOf(m.date)}`);
    if (m.monthBarDate) chk(m.monthBarDate === `${m.date.slice(0, 7)}-01`, `${ticker} marker ${m.date} month ${m.monthBarDate}`);
  }
  // 15m mapping against synthetic intraday bars of the last 5 sessions.
  const intraBars = bars.slice(-5).map((b) => ({ ts: `${b.date}T14:30:00.000Z` }));
  for (const m of resolved) {
    if (intradayMarkerBarKey(m.date, intraBars, (ts) => ts.slice(0, 10))) markerCounts.intraday++;
  }
  if (["IREN", "SNDK"].includes(ticker)) {
    chk((input.historyMarkers ?? []).length > 0, `${ticker} history markers missing`);
    const last = resolved.filter((m) => m.type === "GradeChange").pop();
    chk(last?.weekBarDate != null && last?.monthBarDate != null, `${ticker} latest transition not on weekly/monthly`);
  }
}

// Settings entry prices + guard composition.
const iren = dash.settings.find((s: { ticker: string }) => s.ticker === "IREN");
const sndk = dash.settings.find((s: { ticker: string }) => s.ticker === "SNDK");
chk(Math.abs((iren?.entryPrice ?? 0) - 19.204551486003208) < 1e-9, "IREN entryPrice != blended avg cost");
chk(sndk?.entryPrice === 82.85, "SNDK entryPrice != 82.85 (Dec 15 lot)");
chk(liveGuard == null || typeof liveGuard === "string", "liveGuard shape");

if (fails.length) {
  console.log(`PARITY-DETAIL FAIL (${fails.length}):`);
  for (const f of fails.slice(0, 40)) console.log(" -", f);
  process.exit(1);
}
console.log(
  `PARITY-DETAIL PASS tickers=${allSnaps.length} analyst=${analystCount} peerGroups=${peerCount} ` +
  `scenarioHeld=${scenarioHeld} markers=${JSON.stringify(markerCounts)} liveGuard=${liveGuard} liveDowngrade=${liveDowngrade}`,
);
