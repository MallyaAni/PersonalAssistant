// Shared composition tests: the artifact server and the desk run this
// exact code, so these fixtures pin both surfaces at once.
// Run: bun test shared/compose/compose.test.ts (from dashboard/)
import { describe, expect, test } from "bun:test";
import {
  buildBrakeOverride,
  buildCatalystTimeline,
  buildDecisionStrip,
  buildDeskDoc,
  buildRotation,
  buildRotationDonut,
  rankBuyCandidates,
  buildStatusPill,
  buildToday,
  buildZonesTrendlinesPayload,
  parseDailyGrades,
  parseStrategyTrack,
  parseZonesFile,
  dedupePeriodBars,
  deriveDeskTransitions,
  intradayMarkerBarKey,
  resolveMarkerBars,
  seededSettings,
  chartDomain,
  niceTicks,
  repairPeriodTail,
} from "./index";

const zonesContent = JSON.stringify({
  generated_at: "2026-12-11T21:00:00Z",
  tickers: {
    IREN: {
      as_of: "2026-12-11",
      targets: [21],
      last_close: 11.0,
      atr14: 1.8,
      support_zones: [{ lo: 11.21, hi: 11.34, touches: 7, last_touch: "2026-12-10" }],
      resistance_zones: [{ lo: 12.4, hi: 13.62, touches: 8, last_touch: "2026-12-09" }],
      inside_zone: [],
    },
    QQQ: {
      as_of: "2026-12-11",
      targets: [],
      last_close: 640.57,
      atr14: 18.23,
      support_zones: [{ lo: 605.59, hi: 614.71, touches: 3, last_touch: "2026-12-01" }],
      resistance_zones: [{ lo: 670.91, hi: 680.03, touches: 3, last_touch: "2026-12-01" }],
      inside_zone: [],
    },
  },
});

describe("decision strip", () => {
  test("confirmed close below support trims; intraday dip alone waits", () => {
    const zonesFile = parseZonesFile(zonesContent);
    const zt = buildZonesTrendlinesPayload("IREN", [], zonesFile, {
      now: new Date("2026-12-12T15:00:00Z"),
    });
    const snap = { ticker: "IREN", price: 11.0, extPrice: null, extSession: null, extAsOf: null };
    expect(buildDecisionStrip(zt, snap, new Date("2026-12-12T15:00:00Z"))?.classification).toBe(
      "TRIM_ON_CONFIRMED_CLOSE",
    );
    const ztAbove = { ...zt!, lastClose: 12.06 };
    expect(buildDecisionStrip(ztAbove, snap, new Date("2026-12-12T15:00:00Z"))?.classification).toBe("WAIT");
    const inStrength = { ...snap, price: 12.5 };
    expect(buildDecisionStrip(ztAbove, inStrength, new Date("2026-12-12T15:00:00Z"))?.classification).toBe(
      "TRIM_INTO_STRENGTH",
    );
  });
});

describe("status pill", () => {
  const now = new Date("2026-12-12T15:00:00Z"); // Sat Dec 12 ET
  test("transfer beats vwap beats brake beats wait", () => {
    const risk = { asOf: "2026-12-12", brakeOn: true, leader: null, gateOn: false, transfers: [{ source: "IREN", dest: "SNDK", pct: 15 }] };
    expect(buildStatusPill(risk, { date: "2026-12-12", fireTimes: ["10:00"] }, null, now).kind).toBe("transfer");
    expect(
      buildStatusPill({ ...risk, transfers: [] }, { date: "2026-12-12", fireTimes: ["10:00"] }, null, now).kind,
    ).toBe("vwap");
    expect(buildStatusPill({ ...risk, transfers: [] }, null, null, now).kind).toBe("brake");
    expect(buildStatusPill(null, null, null, now)).toEqual({ kind: "wait", label: "Wait", stale: false, asOf: null });
  });
  test("brake override only when QQQ close below 200d and state older", () => {
    const risk = { asOf: "2026-12-10", brakeOn: false, leader: null, gateOn: false, transfers: [] };
    expect(buildBrakeOverride(risk, { as_of: "2026-12-11", last_close: 640.57 }, 686.11)).toEqual({
      asOf: "2026-12-11",
    });
    expect(buildBrakeOverride(risk, { as_of: "2026-12-11", last_close: 700 }, 686.11)).toBeNull();
  });
});

describe("catalyst timeline", () => {
  test("future only, soonest first, capped at 8", () => {
    const now = new Date("2026-12-12T15:00:00Z");
    const timeline = buildCatalystTimeline(
      [
        { ticker: "ORCL", date: "2026-12-14", timing: "AMC", source: "oracle" },
        { ticker: "AVGO", date: "2026-12-09", timing: "AMC", source: "past" },
      ],
      { fomc: ["2027-01-27"], cpi: ["2027-01-13"], jobs: ["2027-01-08"], ppi: ["2026-12-15"] },
      now,
    );
    expect(timeline.map((c) => c.label)).toEqual(["ORCL earnings", "PPI", "Jobs", "CPI", "FOMC"]);
  });
});

describe("rotation", () => {
  test("excludes AVAV/one-share, folds small into Other, sums to 100", () => {
    const zonesFile = parseZonesFile(zonesContent);
    const byTicker = new Map([
      ["IREN", { ticker: "IREN", price: 10, extPrice: null, extSession: null, extAsOf: null }],
      ["SNDK", { ticker: "SNDK", price: 100, extPrice: null, extSession: null, extAsOf: null }],
      ["AVAV", { ticker: "AVAV", price: 100, extPrice: null, extSession: null, extAsOf: null }],
      ["MU", { ticker: "MU", price: 10, extPrice: null, extSession: null, extAsOf: null }],
    ]);
    const rotation = buildRotation({
      positions: new Map([
        ["IREN", 100],
        ["SNDK", 10],
        ["AVAV", 1],
        ["MU", 5],
      ]),
      cash: null,
      byTicker,
      zonesFile,
      riskDoc: null,
      track: null,
      now: new Date("2026-12-12T15:00:00Z"),
    });
    expect(rotation?.segments.map((s) => s.ticker)).toEqual(["IREN", "SNDK", "OTHER"]);
    expect(rotation?.segments.reduce((a, s) => a + s.pct, 0)).toBeCloseTo(100, 1);
  });
});

describe("today + desk doc + strategy", () => {
  test("today regime/position/rule changes", () => {
    const today = buildToday({
      desk: { latestChanges: [{ ticker: "IREN", from: "C", to: "B" }], deskAsOf: "2026-12-09" },
      strategyTrack: { lastRegime: "INDEX", lastW: 0 },
      irenSettings: { shares: 8514, note: null, noteUntil: null },
      now: new Date("2026-12-12T15:00:00Z"),
    });
    expect(today.regimeLine).toContain("RISK-OFF");
    expect(today.positionShares).toBe("IREN 8,514 sh");
    expect(today.ruleChanges.length).toBeGreaterThan(0);
  });
  test("desk doc completes grades from daily run", () => {
    const latest = JSON.stringify({
      captured_at: "2026-12-11T19:40:00",
      desk_as_of: "2026-12-11",
      grades: { IREN: "B" },
    });
    const daily = parseDailyGrades(
      JSON.stringify({
        latest_close: "2026-12-11",
        daily_grades: [
          { ticker: "IREN", grade: "B", prior_grade: "B" },
          { ticker: "CLS", grade: "A+", prior_grade: "A" },
        ],
      }),
    );
    const doc = buildDeskDoc(latest, null, null, daily);
    expect(doc?.grades).toEqual({ IREN: "B", CLS: "A+" });
    expect(doc?.lastChanges["CLS"]).toEqual({ from: "A", to: "A+", date: "2026-12-11" });
  });
  test("strategy track parses ledger risk state", () => {
    const track = parseStrategyTrack(
      JSON.stringify({
        total_value: 9517.35,
        cash: 0,
        peak_value: 10258,
        drawdown: -0.072149,
        last_regime: "INDEX",
        last_w: 0,
        sessions_since_start: 23,
        holdings: { QQQ: 14.86 },
      }),
      "date,session,regime,w,total_value,cum_return,drawdown,spy_cum_return,qqq_cum_return,riskon,notes\n" +
        "2026-12-11,23,INDEX,0,9517.35,-0.048265,-0.072149,-0.062956,-0.054579,false,risk-off\n",
      null,
    );
    expect(track?.series[0]?.basket).toBe("QQQ");
    expect(track?.holdings).toEqual([{ ticker: "QQQ", shares: 14.86 }]);
  });
});

describe("grade markers every timeframe", () => {
  const daily = [{ date: "2026-11-13" }, { date: "2026-11-24" }, { date: "2026-12-10" }, { date: "2026-12-11" }];
  // Yahoo weekly: Mondays + in-progress bar stamped Fri 2026-12-11,
  // converted to Monday 2026-12-07 (duplicate key). Monthly likewise.
  const weeklyRaw = [
    { date: "2026-11-09", close: 1 }, { date: "2026-11-16", close: 2 },
    { date: "2026-11-23", close: 3 }, { date: "2026-11-30", close: 4 },
    { date: "2026-12-07", close: 5 }, { date: "2026-12-07", close: 6 },
  ];
  const monthlyRaw = [
    { date: "2026-11-01", close: 1 }, { date: "2026-12-01", close: 2 }, { date: "2026-12-01", close: 3 },
  ];
  test("dedupe keeps last period bar, unique keys", () => {
    const w = dedupePeriodBars(weeklyRaw);
    expect(w.map((b) => b.date)).toEqual(["2026-11-09", "2026-11-16", "2026-11-23", "2026-11-30", "2026-12-07"]);
    expect(w[w.length - 1]!.close).toBe(6);
    expect(dedupePeriodBars(monthlyRaw).length).toBe(2);
  });
  test("desk transitions resolve daily/weekly/monthly by containment", () => {
    const markers = deriveDeskTransitions(
      [{ from: "C", to: "B", date: "2026-11-13" }, { from: "B", to: "C", date: "2026-11-24" }, { from: "C", to: "B", date: "2026-12-10" }],
      daily.map((d) => ({ ...d, close: 12 })),
    );
    const resolved = resolveMarkerBars(markers, daily, dedupePeriodBars(weeklyRaw), dedupePeriodBars(monthlyRaw));
    expect(resolved.map((m) => m.barDate)).toEqual(["2026-11-13", "2026-11-24", "2026-12-10"]);
    expect(resolved.map((m) => m.weekBarDate)).toEqual(["2026-11-09", "2026-11-23", "2026-12-07"]);
    expect(resolved.map((m) => m.monthBarDate)).toEqual(["2026-11-01", "2026-11-01", "2026-12-01"]);
    expect(markers[0]!.price).toBe(12);
  });
  test("15m placement: first bar of ET date, absent outside window", () => {
    const bars = [{ ts: "2026-12-10T14:30:00.000Z" }, { ts: "2026-12-10T14:45:00.000Z" }, { ts: "2026-12-11T14:30:00.000Z" }];
    const key = (ts: string) => ts.slice(0, 10);
    expect(intradayMarkerBarKey("2026-12-10", bars, key)).toBe("2026-12-10T14:30:00.000Z");
    expect(intradayMarkerBarKey("2026-11-13", bars, key)).toBeNull();
  });
  test("seeded settings never include AVAV/IRE, entry prices recorded", () => {
    const settings = seededSettings({ irenShares: 8514, sndkShares: 600 });
    expect(settings.map((x) => x.ticker)).toEqual(["IREN", "QQQ", "VIX", "SNDK"]);
    expect(settings[0]!.entryPrice).toBe(22.46);
    expect(settings[3]!.entryPrice).toBe(94.3867);
  });
});

describe("rotation donut (2026-12-13: #72 only, never holdings)", () => {
  const track = (over: Record<string, unknown>) =>
    ({
      totalValue: 10000, cash: 0, peakValue: 10000, drawdownPct: 0,
      lastRegime: "INDEX", lastW: 0, sessionsSinceStart: 23,
      firstSession: null, inceptionDate: null, judgementDate: null,
      dataStatus: null, lastProcessedDate: "2026-12-11",
      holdings: [{ ticker: "QQQ", shares: 14.86 }], nextLeader: null,
      series: [{ date: "2026-12-11", session: 23, regime: "INDEX", w: 0,
        totalValue: 9517, cumReturnPct: -4.8, drawdownPct: -7.2,
        spyCumReturnPct: -6.3, qqqCumReturnPct: -5.5, riskOn: false, basket: "QQQ" }],
      h3Series: [], ...over,
    }) as never;
  test("risk-off is one 100% QQQ slice", () => {
    expect(buildRotationDonut({ track: track({}) })).toEqual({
      regime: "RISK-OFF", basket: "QQQ",
      slices: [{ label: "QQQ", pct: 100, ticker: "QQQ" }], asOf: "2026-12-11",
    });
  });
  test("risk-on splits leader basket at w vs QQQ; w=1 is one slice", () => {
    const on = track({ lastRegime: "RISK-ON", lastW: 0.72,
      series: [{ date: "2026-12-11", session: 23, regime: "RISK-ON", w: 0.72,
        totalValue: 10000, cumReturnPct: 0, drawdownPct: 0, spyCumReturnPct: 0,
        qqqCumReturnPct: 0, riskOn: true, basket: "Chips" }] });
    expect(buildRotationDonut({ track: on })?.slices).toEqual([
      { label: "Chips", pct: 72, ticker: null }, { label: "QQQ", pct: 28, ticker: "QQQ" }]);
    const full = track({ lastRegime: "RISK-ON", lastW: 1,
      series: [{ date: "2026-12-11", session: 23, regime: "RISK-ON", w: 1,
        totalValue: 10000, cumReturnPct: 0, drawdownPct: 0, spyCumReturnPct: 0,
        qqqCumReturnPct: 0, riskOn: true, basket: "Builders" }] });
    expect(buildRotationDonut({ track: full })?.slices).toEqual([
      { label: "Builders", pct: 100, ticker: null }]);
  });
  test("unknown stance hides; holdings never become slices", () => {
    expect(buildRotationDonut({ track: null })).toBeNull();
    const labels = buildRotationDonut({ track: track({}) })!.slices.map((x) => x.label);
    expect(labels).not.toContain("IREN");
  });
});

describe("best-buys ranking (grade, conviction, distance, catalyst)", () => {
  const c = (ticker: string, grade: string, distPct: number) => ({
    ticker, grade, price: 100, changePercent: 0, triggerLabel: "Pivot",
    triggerPrice: 100 + distPct, distPct, rankDistPct: distPct, confirmed: distPct < 0,
    belowTrigger: false, state: "waiting" as const, blockers: [],
  });
  test("A+ before A, then conviction, |distance|, catalyst, ticker", () => {
    const ranked = rankBuyCandidates(
      [c("AAA", "A", 1), c("BBB", "A+", 30), c("CCC", "A+", 5), c("DDD", "A+", 5), c("EEE", "A+", 5)],
      new Map([["AAA", 9], ["BBB", 1], ["CCC", 2], ["DDD", 2], ["EEE", 2]]),
      new Map([["CCC", 20], ["DDD", 3]]),
    ).map((x) => x.ticker);
    // BBB: only A+ at conviction 1 -> after conviction-2 A+ names;
    // DDD before CCC on catalyst; EEE (no catalyst) last of the three.
    expect(ranked).toEqual(["DDD", "CCC", "EEE", "BBB", "AAA"]);
  });
  test("live distPct moves do not rerank (rankDistPct is close-based)", () => {
    const a = { ...c("AAA", "A+", 1), distPct: 40 };
    const b = { ...c("BBB", "A+", 5), distPct: -2 };
    expect(rankBuyCandidates([b, a], new Map(), new Map()).map((x) => x.ticker)).toEqual(["AAA", "BBB"]);
  });
});

describe("chart domain + nice ticks (2026-12-13 SNDK crush fix)", () => {
  test("domain fits every visible candle; none clipped off-chart", () => {
    // 60 visible bars: old spike to 238, recent 20 in 67–126, close ~86.
    const bars = [
      ...Array.from({ length: 40 }, () => ({ low: 150, high: 238 })),
      ...Array.from({ length: 20 }, () => ({ low: 67, high: 126 })),
    ];
    const bands = [{ lo: 64.62, hi: 69.82 }, { lo: 86.44, hi: 90.62 }, { lo: 22.88, hi: 24.94 }];
    const d = chartDomain({ bars, bands, anchorLast: 20 });
    expect(d[0]).toBeLessThanOrEqual(64.62);
    expect(d[1]).toBeGreaterThanOrEqual(238);
    expect(d[1]).toBeGreaterThanOrEqual(126);
    const ticks = niceTicks(d);
    expect(ticks.length).toBeGreaterThanOrEqual(4);
    expect(ticks.length).toBeLessThanOrEqual(6);
    expect(ticks.every((t) => Number.isInteger(t))).toBe(true);
  });
  test("far zone/target does not drag axis; near zone joins frame", () => {
    const bars = Array.from({ length: 20 }, () => ({ low: 11.34, high: 21.75 }));
    const d = chartDomain({ bars, bands: [{ lo: 9.52, hi: 9.97 }, { lo: 21, hi: 21 }, { lo: 60, hi: 63 }], anchorLast: 20 });
    expect(d[0]).toBeLessThanOrEqual(9.52);
    expect(d[1]).toBeGreaterThanOrEqual(21.75);
    expect(d[1]).toBeLessThan(30);
    expect(niceTicks(d).length).toBeGreaterThanOrEqual(5);
  });
});

describe("repairPeriodTail current partial month (2026-12-13 Dec candle)", () => {
  const monthKey = (d: string) => `${d.slice(0, 7)}-01`;
  const daily = [
    { date: "2026-12-01", open: 90, high: 95, low: 88, close: 92, volume: 10 },
    { date: "2026-12-10", open: 91, high: 96, low: 84, close: 85, volume: 20 },
    { date: "2026-12-11", open: 86, high: 88, low: 83, close: 85.59, volume: 30 },
  ];
  const nov = { date: "2026-11-28", open: 80, high: 99, low: 79, close: 89, volume: 100 };
  test("missing Dec bar is aggregated from daily bars", () => {
    const out = repairPeriodTail([nov], daily, monthKey);
    expect(out.map((b) => b.date)).toEqual(["2026-11-01", "2026-12-01"]);
    expect(out[1]).toMatchObject({ open: 90, high: 96, low: 83, close: 85.59, volume: 60 });
  });
  test("Dec bar stamped last session with null OHLC + matching close is rebuilt", () => {
    const dec = { date: "2026-12-11", open: null, high: null, low: null, close: 85.59, volume: null };
    const out = repairPeriodTail([nov, dec], daily, monthKey);
    expect(out.map((b) => b.date)).toEqual(["2026-11-01", "2026-12-01"]);
    expect(out[1]).toMatchObject({ open: 90, high: 96, low: 83, close: 85.59 });
  });
  test("Dec marker month equals Dec candle date", () => {
    const out = repairPeriodTail([nov], daily, monthKey);
    const resolved = resolveMarkerBars([{ date: "2026-12-10" }], daily, [], out);
    expect(resolved[0]!.monthBarDate).toBe("2026-12-01");
    expect(out[out.length - 1]!.date).toBe(resolved[0]!.monthBarDate);
  });
});
