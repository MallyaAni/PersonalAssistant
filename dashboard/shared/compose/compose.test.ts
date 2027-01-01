// Shared composition tests: the artifact server and the desk run this
// exact code, so these fixtures pin both surfaces at once.
// Run: bun test shared/compose/compose.test.ts (from dashboard/)
import { describe, expect, test } from "bun:test";
import { existsSync, readFileSync } from "node:fs";
import { barAtOrNext, barEnd, foldSteps, gradeOn, gradeRank, gradeStepsByBar, layoutGradeChips, newGradeOf } from "./marker-place";
import { parseGradeActionsHistoryFile } from "./markers";
import { isNyseSession } from "./time";
import { buildPositionHeaders, dailySwing } from "./position";
import {
  buildCatalystTimeline,
  buildDecisionStrip,
  buildDeskDoc,
  buildRotation,
  buildRotationDonut,
  rankBuyCandidates,
  lastUpgradeDates,
  buyTriggerLine,
  buyPillText,
  buildBuyCandidates,
  recentPriceMove,
  gradePriceDropLine,
  NOT_PROVEN_BLOCKER,
  buildStatusPill,
  buildActionQueue,
  liveRiskTransfers,
  heldTransferReason,
  destinationAtPriceFloor,
  cashArmInForce,
  destinationGate,
  guardArmedWindow,
  guardWindowArmed,
  missingMajorEventSeeds,
  VWAP_TAKE_PROFIT_ENABLED,
  buildToday,
  buildZonesTrendlinesPayload,
  downsideReferences,
  downsideLine,
  actionableLevelsFor,
  buildActionable,
  parseDailyGrades,
  parseStrategyTrack,
  regimeOnOf,
  parseZonesFile,
  dedupePeriodBars,
  deriveDeskTransitions,
  deriveHistoryGradeChanges,
  mergeDeskHistory,
  displayGradeChangeWhy,
  mergeGradeMarkers,
  reconcileDeskDoc,
  buildPeerGroups,
  peerGroupFor,
  valueReason,
  fundReason,
  rotReason,
  sentReason,
  compressLookthrough,
  PEER_GROUPS,
  isCompletedGradeRun,
  ALL_TICKERS,
  intradayMarkerBarKey,
  resolveMarkerBars,
  seededSettings,
  chartDomain,
  axisLabel,
  niceTicks,
  repairPeriodTail,
  resolveRegularPrice,
  dailySeriesBases,
  extSessionOf,
  tradingDaysUntil,
  nextNyseSession,
  parseGradesFile,
  buildAnalyst,
  ACTION_COLORS,
  ACTION_INK,
  actionKindOf,
  actionPillStyle,
  adjustSharesForSplits,
  applyLiveValuation,
  liveValuationPatch,
  reconciledMarketCap,
  type Snapshot,
  MAJOR_EVENT_SEEDS,
  buildGuard,
  buildMajorEvents,
  buildLiveGuard,
  evaluateChangeGate,
  changeProposalSchema,
  BEST_BUYS_ENABLED,
  BUY_SIGNAL_OFF_UNTIL_PROVEN,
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
  test("confirmed close below support is information only, never a trim (test #142)", () => {
    const zonesFile = parseZonesFile(zonesContent);
    const zt = buildZonesTrendlinesPayload("IREN", [], zonesFile, {
      now: new Date("2026-12-12T15:00:00Z"),
    });
    const snap = { ticker: "IREN", price: 11.0, extPrice: null, extSession: null, extAsOf: null };
    const strip = buildDecisionStrip(zt, snap, new Date("2026-12-12T15:00:00Z"));
    expect(strip?.classification).toBe("WAIT");
    expect(strip?.brokenClose).toEqual({ close: 11.0, lo: 11.21, hi: 11.34 });
    const ztAbove = { ...zt!, lastClose: 12.06 };
    expect(buildDecisionStrip(ztAbove, snap, new Date("2026-12-12T15:00:00Z"))?.classification).toBe("WAIT");
    const inStrength = { ...snap, price: 12.5 };
    expect(buildDecisionStrip(ztAbove, inStrength, new Date("2026-12-12T15:00:00Z"))?.classification).toBe(
      "TRIM_INTO_STRENGTH",
    );
  });
});

describe("prior-session zones + split adjustment (2026-12-29 review)", () => {
  test("confirmed close judged vs prior support, not rebuilt file", () => {
    // Rebuilt Dec 11 file: close 12.06, broken 12.40-13.62 support
    // relabelled resistance. Without prior zones this reads WAIT;
    // with prior_support_zones it is a confirmed-close break.
    const content = JSON.stringify({
      generated_at: "2026-12-11T21:00:00Z",
      tickers: { IREN: {
        as_of: "2026-12-11", targets: [21], last_close: 12.06, atr14: 1.79,
        support_zones: [{ lo: 11.21, hi: 11.34, touches: 7, last_touch: "2026-11-25" }],
        prior_support_zones: [{ lo: 12.4, hi: 13.62, touches: 8, last_touch: "2026-12-10" }],
        resistance_zones: [{ lo: 12.4, hi: 13.62, touches: 8, last_touch: "2026-12-11" }],
        inside_zone: [],
      } },
    });
    const zt = buildZonesTrendlinesPayload("IREN", [], parseZonesFile(content), {
      now: new Date("2026-12-12T15:00:00Z"),
    });
    const snap = { ticker: "IREN", price: 12.06, extPrice: null, extSession: null, extAsOf: null };
    const strip = buildDecisionStrip(zt, snap, new Date("2026-12-12T15:00:00Z"));
    // Information only since test #142: break recorded, call is WAIT.
    expect(strip?.classification).toBe("WAIT");
    expect(strip?.brokenClose?.lo).toBe(12.4);
  });

  test("share counts split-adjusted to price scale", () => {
    const splits = [{ ms: Date.parse("2024-10-25T00:00:00Z"), numerator: 10, denominator: 1 }];
    // AVGO-style: 465M as filed June 2024 -> 4.65B on today's scale.
    expect(adjustSharesForSplits(465e6, Date.parse("2024-06-30T00:00:00Z"), splits)).toBe(4.65e9);
    // Count stated after the split is already on today's scale.
    expect(adjustSharesForSplits(4.67e9, Date.parse("2024-12-31T00:00:00Z"), splits)).toBe(4.67e9);
    // Reverse split divides.
    const rev = [{ ms: Date.parse("2026-12-22T00:00:00Z"), numerator: 1, denominator: 30 }];
    expect(adjustSharesForSplits(45600, Date.parse("2026-12-01T00:00:00Z"), rev)).toBe(1520);
    // Weighted-count fallback keys off the FILED date (2026-12-29):
    // AVGO's CY2024Q2 framed count 4.663B was filed 2025-09-10 as a
    // split-restated comparative — already on today's scale, never
    // multiplied again. The same count keyed to its period end
    // (2024-08-04, pre-split) would wrongly become 46.6B.
    expect(adjustSharesForSplits(4.663e9, Date.parse("2025-09-10T00:00:00Z"), splits)).toBe(4.663e9);
  });
});

describe("market cap reconciles to the validated share count (2026-12-29 IREN issuance)", () => {
  // IREN Dec 29 close shape: validated count 424.36M (real issuance
  // after September), price $14.12 → cap $5.99B. The primary
  // provider's stored cap was $5.83B, implying a stale ~412.9M
  // count, while every multiple already ran on the 424.36M basis.
  const shares = 424_357_385;
  const staleCap = 5_830_670_000;
  const trueCap = Math.round(shares * 14.12);

  test("reconciledMarketCap: count × price wins, provider cap is fallback only", () => {
    expect(reconciledMarketCap(shares, 14.12, staleCap)).toBe(trueCap);
    expect(trueCap).toBeGreaterThan(5.99e9);
    expect(reconciledMarketCap(null, 14.12, staleCap)).toBe(staleCap);
    expect(reconciledMarketCap(shares, null, staleCap)).toBe(staleCap);
    expect(reconciledMarketCap(0, 14.12, staleCap)).toBe(staleCap);
  });

  test("applyLiveValuation reconciles at the anchor and with no anchor", () => {
    const base = {
      ticker: "IREN",
      price: 14.12,
      marketCap: staleCap,
      sharesOutstanding: shares,
      week52High: null,
      week52Low: null,
      netDebt: null,
      totalRevenue: null,
      revenueForward: null,
      evSales: null,
      evEbitda: null,
      evSalesForward: null,
      priceSales: null,
      priceSalesForward: null,
      valuationLiveAt: "2026-12-29T21:11:36.000Z",
      asOf: "2026-12-29T21:11:36.000Z",
    };
    const atAnchor = applyLiveValuation({ ...base, valuationBasePrice: 14.12 } as unknown as Snapshot);
    expect(atAnchor.marketCap).toBe(trueCap);
    const noAnchor = applyLiveValuation({ ...base, valuationBasePrice: null } as unknown as Snapshot);
    expect(noAnchor.marketCap).toBe(trueCap);
  });

  test("liveValuationPatch reconciles even when the price has not moved", () => {
    const payload = {
      price: 14.12,
      marketCap: staleCap,
      sharesOutstanding: shares,
      valuationBasePrice: 14.12,
    };
    const patch = liveValuationPatch(payload, 14.12, "2026-12-29T21:12:00.000Z");
    expect(patch.marketCap).toBe(trueCap);
    const noAnchor = liveValuationPatch(
      { price: 14.12, marketCap: staleCap, sharesOutstanding: shares },
      14.12,
      "2026-12-29T21:12:00.000Z",
    );
    expect(noAnchor.marketCap).toBe(trueCap);
  });
});

describe("congestion-support gap downside framing (2026-12-17 SNDK)", () => {
  // Real zones-file values as of the Dec 16, 2026 close.
  const gapZones = parseZonesFile(JSON.stringify({
    generated_at: "2026-12-17T14:09:42Z",
    tickers: {
      SNDK: {
        as_of: "2026-12-16", targets: [], last_close: 92.01, atr14: 9.41,
        support_zones: [
          { lo: 64.62, hi: 69.82, touches: 3, last_touch: "2026-11-25" },
          { lo: 22.88, hi: 24.94, touches: 1, last_touch: "2025-12-18" },
        ],
        resistance_zones: [{ lo: 94.85, hi: 99.55, touches: 3, last_touch: "2026-12-16" }],
        inside_zone: [],
        zones_weekly: {
          support: [{ lo: 57.79, hi: 71.46, touches: 3, last_touch: "2026-11-25" }],
          resistance: [],
          inside: [{ lo: 83.79, hi: 97.46, touches: 2, last_touch: "2026-12-16" }],
        },
        pivots_day: { p: 90.48, r1: 94.1, s1: 88.38, r2: 96.2, s2: 84.76, date: "2026-12-16" },
      },
      IREN: {
        as_of: "2026-12-16", targets: [21], last_close: 12.29, atr14: 1.46,
        support_zones: [{ lo: 11.21, hi: 11.34, touches: 8, last_touch: "2026-12-16" }],
        resistance_zones: [{ lo: 12.4, hi: 13.62, touches: 8, last_touch: "2026-12-16" }],
        inside_zone: [],
        zones_weekly: { support: [], resistance: [], inside: [] },
        pivots_day: { p: 12.09, r1: 12.93, s1: 11.46, r2: 13.56, s2: 10.62, date: "2026-12-16" },
      },
    },
  }));
  const now = new Date("2026-12-17T20:00:00Z");
  const sndk = buildZonesTrendlinesPayload("SNDK", [], gapZones, { now })!;
  const iren = buildZonesTrendlinesPayload("IREN", [], gapZones, { now })!;

  test("SNDK: nearer levels first, far zone is the deeper floor only", () => {
    expect(sndk.pivotsDay).toEqual({ p: 90.48, s1: 88.38, s2: 84.76, date: "2026-12-16" });
    const refs = downsideReferences(sndk);
    // $84.76 (calculated second floor) is the same shelf as the
    // $83.79 weekly low — stated once, as the traded level.
    expect(refs?.near).toEqual([90.48, 88.38, 83.79]);
    expect(refs?.deeper).toMatchObject({ lo: 64.62, hi: 69.82 });
    expect(downsideLine(sndk)).toBe(
      "First downside: $90.48, then $88.38, then $83.79. Deeper floor $64.62–$69.82.",
    );
  });

  test("SNDK actionable rungs lead with the nearer downside, never $64.62", () => {
    const levels = actionableLevelsFor([], sndk);
    const supports = levels.filter((l) => l.kind === "support");
    expect(supports.map((l) => l.price)).toEqual([90.48, 88.38, 83.79, 64.62, 22.88]);
    expect(supports[0]?.label).toContain("First downside");
    expect(supports[3]?.label).toContain("Deeper floor");
    const snap = { price: 92.01, swingLow20: null, ema9: null, ema21: null, ret5d: null, volRatio: null } as never;
    const box = buildActionable(snap, levels, null, false);
    expect(box.lines.join("\n")).toContain("Falls below 90.48 — weak · next floor 88.38");
    expect(box.lines.join("\n")).not.toContain("Falls below 64.62");
  });

  test("actionable verb: WAIT for non-holders above the pivot, HOLD only when held", () => {
    const snap = { price: 110, swingLow20: null, ema9: null, ema21: null, ret5d: null, volRatio: null } as never;
    const levels = [
      { label: "Middle price line (calculated)", price: 100, kind: "pivot" as const },
      { label: "First price ceiling (calculated)", price: 120, kind: "resistance" as const },
    ];
    expect(buildActionable(snap, levels, null, false).headline).toStartWith("WAIT — above the middle price line");
    expect(buildActionable(snap, levels, null, true).headline).toStartWith("HOLD — above the middle price line");
  });

  test("IREN (normal name, floor ~8% below close) is unchanged", () => {
    expect(downsideReferences(iren)).toBeNull();
    expect(downsideLine(iren)).toBeNull();
    const supports = actionableLevelsFor([], iren).filter((l) => l.kind === "support");
    expect(supports.map((l) => l.price)).toEqual([11.21]);
    expect(supports[0]?.label).toContain("Price floor");
  });

  test("boundaries: exactly 10% below, no nearer refs, inside a daily zone", () => {
    const at10 = { ...sndk, lastClose: 69.82 / 0.9 };
    expect(downsideReferences(at10)).toBeNull();
    const noNear = { ...sndk, pivotsDay: null, weeklyZones: null };
    expect(downsideReferences(noNear)).toBeNull();
    const inside = { ...sndk, insideZone: { lo: 88, hi: 95, touches: 2, lastTouch: "2026-12-16", kind: "inside" as const } };
    expect(downsideReferences(inside)).toBeNull();
    expect(downsideReferences(null)).toBeNull();
  });
});

describe("status pill", () => {
  const now = new Date("2026-12-12T15:00:00Z"); // Sat Dec 12 ET
  test("transfer beats vwap beats wait (brake removed 2026-12-14)", () => {
    const risk = { asOf: "2026-12-12", leader: null, gateOn: false, transfers: [{ source: "IREN", dest: "SNDK", pct: 15 }] };
    const sndkFloor = parseZonesFile(JSON.stringify({ tickers: { SNDK: {
      as_of: "2026-12-11", targets: [], last_close: 92, atr14: 9,
      support_zones: [{ lo: 88, hi: 94, touches: 3 }], resistance_zones: [], inside_zone: [],
    } } }));
    expect(buildStatusPill(risk, { date: "2026-12-12", fireTimes: ["10:00"] }, now, { zonesFile: sndkFloor, destinationsOff: false, destinationQuotes: new Map([["SNDK", { price: 92, prevClose: 92 }]]) }).kind).toBe("transfer");
    expect(
      buildStatusPill({ ...risk, transfers: [] }, { date: "2026-12-12", fireTimes: ["10:00"] }, now, { irenClassification: "TRIM_INTO_STRENGTH" }).kind,
    ).toBe("vwap");
    expect(buildStatusPill({ ...risk, transfers: [] }, null, now).kind).toBe("wait");
    expect(buildStatusPill(null, null, now)).toEqual({ kind: "wait", label: "Wait — no action", stale: false, asOf: null });
  });
});

describe("conflicting signals (2026-12-29: Move to CASH + TRIM + TAKE PROFIT vs WAIT)", () => {
  // The exact Dec 29 shape: Dec 28 EOD arm IREN trim-to-CASH 15%
  // (no eligible destination), VWAP hook fired Dec 29 09:36, IREN
  // decision strip WAIT. One call must render: Hold / WAIT, no
  // Move, no TRIM row, no TAKE PROFIT row, no live transfer suffix.
  const dec29 = new Date("2026-12-29T21:00:00Z"); // 4pm ET
  const cashRisk = { asOf: "2026-12-28", leader: "Memory", gateOn: true, transfers: [{ source: "IREN", dest: "CASH", pct: 15 }] };
  const vwapFired = { date: "2026-12-29", fireTimes: ["09:36"] };
  const waitStrip = { IREN: { classification: "WAIT" } as never };
  const muFloor = parseZonesFile(JSON.stringify({ tickers: { MU: {
    as_of: "2026-12-28", targets: [], last_close: 100, atr14: 5,
    support_zones: [{ lo: 96, hi: 102, touches: 4 }], resistance_zones: [], inside_zone: [],
  } } }));
  const queueOf = (riskDoc: never, strips: Record<string, never>, extra: Record<string, unknown> = {}) =>
    buildActionQueue({
      decisionStrips: strips, riskDoc, vwap: vwapFired, destinationFires: [],
      verifiedEarnings: new Map(), held: new Set(["IREN"]), positionDetails: new Map(),
      zonesFile: muFloor, now: dec29, destinationsOff: false,
      destinationQuotes: new Map([["MU", { price: 100, prevClose: 100 }]]), ...extra,
    } as never);

  test("trim-to-CASH arm is a hold: pill, queue, and live list agree", () => {
    expect(liveRiskTransfers(cashRisk, "2026-12-29")).toEqual([]);
    expect(cashArmInForce(cashRisk, "2026-12-29")).toBe(true);
    const pill = buildStatusPill(cashRisk, vwapFired, dec29, { irenClassification: "WAIT" });
    expect(pill).toEqual({ kind: "wait", label: "Hold — no eligible destination", stale: true, asOf: "2026-12-28" });
    expect(queueOf(cashRisk as never, waitStrip)).toEqual([]);
  });

  test("a same-day cash arm is still never a move", () => {
    const fresh = { ...cashRisk, asOf: "2026-12-29" };
    expect(buildStatusPill(fresh, null, dec29).label).toBe("Hold — no eligible destination");
    expect(queueOf(fresh as never, {}, { vwap: null })).toEqual([]);
  });

  test("prior-close destination arm is in force next session; WATCH still yields to WAIT", () => {
    const destRisk = { asOf: "2026-12-28", leader: "Memory", gateOn: true, transfers: [{ source: "IREN", dest: "MU", pct: 15 }] };
    expect(liveRiskTransfers(destRisk, "2026-12-29", { zonesFile: muFloor, destinationsOff: false })).toEqual(destRisk.transfers);
    const pill = buildStatusPill(destRisk, vwapFired, dec29, { irenClassification: "WAIT", zonesFile: muFloor, destinationsOff: false, destinationQuotes: new Map([["MU", { price: 100, prevClose: 100 }]]) });
    expect(pill.kind).toBe("transfer");
    expect(pill.label).toBe("Move 15% to MU");
    const rows = queueOf(destRisk as never, waitStrip);
    expect(rows.map((r) => `${r.verb} ${r.ticker} ${r.detail}`)).toEqual(["TRIM IREN → MU 15%"]);
  });

  test("expired and undated arms render nowhere and never hide a strip trim", () => {
    const expired = { asOf: "2026-12-21", leader: null, gateOn: true, transfers: [{ source: "IREN", dest: "MU", pct: 15 }] };
    const undated = { ...expired, asOf: null };
    for (const risk of [expired, undated]) {
      expect(liveRiskTransfers(risk, "2026-12-29")).toEqual([]);
      expect(buildStatusPill(risk, null, dec29).label).toBe("Wait — no action");
    }
    const trimStrip = { IREN: { classification: "TRIM_INTO_STRENGTH" } as never };
    const rows = queueOf(expired as never, trimStrip, { vwap: null });
    expect(rows.map((r) => r.kind)).toEqual(["strength_trim"]);
    // Holiday + weekend gap stays in force: Thu Dec 24 close → Mon Dec 28.
    expect(liveRiskTransfers({ ...expired, asOf: "2026-12-24" }, "2026-12-28", { zonesFile: muFloor, destinationsOff: false })).toHaveLength(1);
  });

  test("WATCH info-only row and VWAP pill show only on a strength trim (Dec 29 lead decision)", () => {
    const trimStrip = { IREN: { classification: "TRIM_INTO_STRENGTH" } as never };
    expect(VWAP_TAKE_PROFIT_ENABLED).toBe(false);
    const watchRows = queueOf(null as never, trimStrip);
    expect(watchRows.map((r) => r.verb)).toEqual(["TRIM", "WATCH"]);
    expect(watchRows[1]!.detail).toContain("info only, no trim");
    expect(queueOf(null as never, waitStrip)).toEqual([]);
    expect(buildStatusPill(null, vwapFired, dec29, { irenClassification: "WAIT" }).label).toBe("Wait — no action");
    const vwapPill = buildStatusPill(null, vwapFired, dec29, { irenClassification: "TRIM_INTO_STRENGTH" });
    expect(vwapPill.kind).toBe("vwap");
    expect(vwapPill.label).toContain("Watch");
    expect(vwapPill.label).toContain("info only");
  });

  test("destination-at-support queues only for a live arm's destination", () => {
    const destRisk = { asOf: "2026-12-28", leader: "Memory", gateOn: true, transfers: [{ source: "IREN", dest: "MU", pct: 15 }] };
    const live = queueOf(destRisk as never, {}, { vwap: null, destinationFires: ["MU", "LRCX"] });
    expect(live.map((r) => `${r.verb} ${r.ticker}`)).toEqual(["TRIM IREN", "BUY MU"]);
    const orphan = queueOf(cashRisk as never, {}, { vwap: null, destinationFires: ["MU"] });
    expect(orphan).toEqual([]);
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
    expect(timeline.map((c) => c.label)).toEqual(["ORCL earnings", "Producer prices (PPI)", "Jobs", "Inflation (CPI)", "Fed rate decision"]);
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
      irenSettings: { shares: 1000, note: null, noteUntil: null },
      now: new Date("2026-12-12T15:00:00Z"),
    });
    expect(today.regimeLine).toBe("Market weak — rotation paused · 100% QQQ");
    expect(today.positionShares).toBe("IREN 1,000 shares");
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
  test("grade-change why rides latest/last changes and Today (2026-12-22)", () => {
    const latest = JSON.stringify({
      captured_at: "2026-12-21T19:40:00",
      desk_as_of: "2026-12-21",
      grades: { WDC: "A" },
    });
    const daily = parseDailyGrades(
      JSON.stringify({
        latest_close: "2026-12-21",
        generated_at: "2026-12-21T16:11:00-05:00",
        daily_grades: [
          { ticker: "WDC", grade: "C", prior_grade: "A", grade_change_why: "value turned negative" },
          { ticker: "CLS", grade: "A+", prior_grade: "A" },
        ],
      }),
    );
    const doc = buildDeskDoc(latest, null, null, daily)!;
    expect(doc.latestChanges).toEqual([
      { ticker: "CLS", from: "A", to: "A+" },
      { ticker: "WDC", from: "A", to: "C", why: "value turned negative" },
    ]);
    expect(doc.lastChanges["WDC"]).toEqual({
      from: "A", to: "C", date: "2026-12-21", why: "value turned negative",
    });
    const today = buildToday({ desk: doc, strategyTrack: null, irenSettings: null });
    expect(today.deskChanges).toEqual(doc.latestChanges);
    // The why survives the next day's rebuild via history merge.
    const next = buildDeskDoc(
      JSON.stringify({ captured_at: "2026-12-22T19:40:00", desk_as_of: "2026-12-22", grades: { WDC: "C" } }),
      null, null,
      parseDailyGrades(JSON.stringify({
        latest_close: "2026-12-22",
        generated_at: "2026-12-22T16:11:00-05:00",
        daily_grades: [{ ticker: "WDC", grade: "C", prior_grade: "C" }],
      })),
    )!;
    const merged = mergeDeskHistory(doc, next);
    expect(merged.lastChanges["WDC"]?.why).toBe("value turned negative");
  });
  test("tracker frozen rows carry why when builder prior was revised (2026-12-24 MU)", () => {
    // MU captured A on Dec 23 (letters-only tracker), A+ on Dec 24.
    // The Dec 24 builder row recomputed its prior as A+ with no why
    // (EDGAR refresh backfilled the Dec 18 10-Q); the tracker
    // rows-upgrade line recorded the frozen-prior why. The board must
    // show "value turned positive", never why-unavailable.
    const history = [
      JSON.stringify({
        captured_at: "2026-12-23T19:40:12-05:00", desk_as_of: "2026-12-23",
        grades: { MU: "A" },
      }),
      JSON.stringify({
        captured_at: "2026-12-24T19:40:12-05:00", desk_as_of: "2026-12-24",
        grades: { MU: "A+" },
      }),
    ].join("\n");
    const latest = JSON.stringify({
      captured_at: "2026-12-24T21:33:44-05:00", desk_as_of: "2026-12-24",
      grades: { MU: "A+" },
      rows: {
        MU: {
          grade: "A+", prior_grade: "A",
          grade_change_why: "value turned positive",
        },
      },
      changes: [
        { ticker: "MU", from: "A", to: "A+", why: "value turned positive" },
      ],
    });
    const daily = parseDailyGrades(
      JSON.stringify({
        latest_close: "2026-12-24",
        generated_at: "2026-12-24T16:12:21-05:00",
        daily_grades: [
          { ticker: "MU", grade: "A+", prior_grade: "A+", grade_change_why: null },
        ],
      }),
    );
    const doc = buildDeskDoc(latest, history, null, daily)!;
    expect(doc.grades["MU"]).toBe("A+");
    expect(doc.latestChanges).toEqual([
      { ticker: "MU", from: "A", to: "A+", why: "value turned positive" },
    ]);
    expect(doc.lastChanges["MU"]).toEqual({
      from: "A", to: "A+", date: "2026-12-24", why: "value turned positive",
    });
    expect(doc.transitions?.["MU"]).toEqual([
      { from: "A", to: "A+", date: "2026-12-24", why: "value turned positive" },
    ]);
  });
  test("legacy change: unavailable wording suppressed, documented why annotated (2026-12-25)", () => {
    // IREN's Dec 10 C -> B predates stored factor data, but it is a
    // documented rule-change crossing (technical analyst removed,
    // Dec 9 close), so compose annotates that why. The legacy
    // unavailable wording itself must never survive anywhere, and
    // a real why (MU) is untouched.
    const legacy = "why unavailable \u2014 prior factor data wasn't stored";
    expect(displayGradeChangeWhy(legacy)).toBeNull();
    expect(displayGradeChangeWhy(null)).toBeNull();
    expect(displayGradeChangeWhy("value turned positive")).toBe("value turned positive");
    const stored = {
      capturedAt: "2026-12-24T19:40:00-05:00",
      deskAsOf: "2026-12-24",
      deskDisplay: null,
      grades: { IREN: "B", MU: "A+" },
      lastChanges: {
        IREN: { from: "C", to: "B", date: "2026-12-10", why: legacy },
        MU: { from: "A", to: "A+", date: "2026-12-24", why: "value turned positive" },
      },
      latestChanges: [
        { ticker: "IREN", from: "C", to: "B", why: legacy },
        { ticker: "MU", from: "A", to: "A+", why: "value turned positive" },
      ],
      transitions: {
        IREN: [{ from: "C", to: "B", date: "2026-12-10", why: legacy }],
        MU: [{ from: "A", to: "A+", date: "2026-12-24", why: "value turned positive" }],
      },
      gradeSince: { IREN: "2026-12-10", MU: "2026-12-24" },
      tracked: ["IREN", "MU"],
    };
    const doc = reconcileDeskDoc(stored);
    expect(doc.lastChanges["IREN"]).toEqual({ from: "C", to: "B", date: "2026-12-10", why: "grading rule changed" });
    expect(doc.transitions?.["IREN"]).toEqual([{ from: "C", to: "B", date: "2026-12-10", why: "grading rule changed" }]);
    expect(doc.lastChanges["MU"]?.why).toBe("value turned positive");
    const today = buildToday({ desk: doc, strategyTrack: null, irenSettings: null });
    expect(today.deskChanges).toEqual([
      { ticker: "IREN", from: "C", to: "B" },
      { ticker: "MU", from: "A", to: "A+", why: "value turned positive" },
    ]);
    const markers = deriveDeskTransitions(doc.transitions?.["IREN"] ?? [], []);
    expect(markers[0]!.why).toBe("grading rule changed");
    expect(markers[0]!.reason).toBe("Grade changed C \u2192 B on 2026-12-10 — grading rule changed");
    // Even fed the legacy string directly, the marker suppresses it.
    const direct = deriveDeskTransitions(
      [{ from: "C", to: "B", date: "2026-12-10", why: legacy }],
      [],
    );
    expect(direct[0]!.why).toBeNull();
    expect(direct[0]!.reason).not.toContain("unavailable");
    expect(JSON.stringify(doc)).not.toContain("unavailable");
    expect(JSON.stringify(today)).not.toContain("unavailable");
  });
  test("legacy why from documented evidence only (2026-12-25 NVDA)", () => {
    const stored = {
      capturedAt: "2026-12-24T19:40:00-05:00",
      deskAsOf: "2026-12-24",
      deskDisplay: null,
      grades: { NVDA: "A+", META: "B", ASML: "C", DRAM: "A" },
      lastChanges: {
        NVDA: { from: "A", to: "A+", date: "2026-12-15" },
        META: { from: "A+", to: "B", date: "2026-12-15" },
        ASML: { from: "B", to: "C", date: "2026-11-24" },
        DRAM: { from: "C", to: "A", date: "2026-12-16" },
      },
      latestChanges: [],
      transitions: {
        NVDA: [{ from: "A", to: "A+", date: "2026-12-15" }],
        META: [{ from: "A+", to: "B", date: "2026-12-15" }],
        ASML: [{ from: "B", to: "C", date: "2026-11-24" }],
        DRAM: [{ from: "C", to: "A", date: "2026-12-16" }],
      },
      gradeSince: { NVDA: "2026-12-15", META: "2026-12-15", ASML: "2026-11-24", DRAM: "2026-12-16" },
      tracked: ["NVDA", "META", "ASML", "DRAM"],
    };
    const doc = reconcileDeskDoc(stored);
    // Dec 15 right-metric valuation went live: honest basis why.
    expect(doc.lastChanges["NVDA"]?.why).toBe("valuation measure changed");
    expect(doc.lastChanges["META"]?.why).toBe("valuation measure changed");
    expect(doc.transitions?.["NVDA"]?.[0]?.why).toBe("valuation measure changed");
    expect(doc.lastChanges["DRAM"]?.why).toBe("look-through grading adopted");
    // No documented evidence: transition + date only, no invented why.
    expect(doc.lastChanges["ASML"]).toEqual({ from: "B", to: "C", date: "2026-11-24" });
    expect(JSON.stringify(doc)).not.toContain("unavailable");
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
    // The recorded why rides the marker (tap panel); absent = null.
    const withWhy = deriveDeskTransitions(
      [{ from: "A", to: "C", date: "2026-12-21", why: "value turned negative" }],
      [],
    );
    expect(withWhy[0]!.why).toBe("value turned negative");
    expect(withWhy[0]!.reason).toContain("value turned negative");
    expect(markers[0]!.why).toBeNull();
  });
  test("history grade markers: first grade and every change, new grade label only", () => {
    const entry = (resetDate: string, grade: string) => ({
      resetDate, grade, conviction: 1, action: "Wait" as const, actionOccupancy: "Wait" as const, resetCloseAdj: 10,
    });
    const entries = [
      entry("2026-08-06", "A"), entry("2026-08-07", "A+"),
      entry("2026-11-13", "A+"), entry("2026-11-24", "B"),
    ];
    // Optional bound still works (tests only); both surfaces pass none.
    expect(deriveHistoryGradeChanges(entries, "2026-11-11").map((m) => [m.date, m.fromGrade, m.gradeLabel]))
      .toEqual([["2026-08-06", null, "A"], ["2026-08-07", "A", "A+"]]);
    // Unchanged entries never mark; label is new grade only. The first
    // grade marks too: IREN's C of October 3, 2022 stood nowhere before.
    expect(deriveHistoryGradeChanges(entries).map((m) => [m.date, m.gradeLabel]))
      .toEqual([["2026-08-06", "A"], ["2026-08-07", "A+"], ["2026-11-24", "B"]]);
    expect(deriveHistoryGradeChanges(entries)[0]!.reason).toStartWith("First grade A on 2026-08-06");
    expect(deriveHistoryGradeChanges(entries)[0]!.source).toBe("Uniform daily current-formula backfill");
    expect(deriveHistoryGradeChanges(entries)[0]!.reason).toContain("uniform daily current-formula backfill");
    // A change recorded by both draws once, as the Desk chip.
    const desk = deriveDeskTransitions([{ from: "A+", to: "B", date: "2026-11-24" }], []);
    const merged = mergeGradeMarkers([], desk, deriveHistoryGradeChanges(entries));
    expect(merged.map((m) => [m.date, m.origin])).toEqual([["2026-08-06", "history"], ["2026-08-07", "history"], ["2026-11-24", "desk"]]);
  });

  const step = (date: string, grade: string, fromGrade: string | null = null) => ({ date, type: "GradeChange", grade, gradeLabel: grade, fromGrade });
  test("a bar with several changes shows its last grade and a lower or higher one on the way", () => {
    const shown = (before: string | null, ...g: string[]) => foldSteps(before, g.map((x) => step("2026-01-01", x))).map((s) => s.grade).join(" ");
    expect(shown("A", "B", "C")).toBe("C"); //            falling through B: C says it
    expect(shown("A", "C", "B")).toBe("C B"); //          the low is never swallowed
    expect(shown("A", "C", "A")).toBe("C A"); //          a dip that was bought back
    expect(shown("C", "A+", "B")).toBe("A+ B");
    expect(shown("A+", "A", "A+", "A")).toBe("A"); //     nothing outside the two ends
    expect(shown("B", "A", "C", "A+", "B")).toBe("C A+ B");
    expect(shown(null, "C")).toBe("C");
  });
  test("a chart carries the grade in force on its first bar, also for a name that never changed", () => {
    const bars = [{ date: "2023-01-01" }, { date: "2023-02-01" }, { date: "2023-03-01" }];
    const none = gradeStepsByBar([{ ...step("2022-10-03", "C"), barDate: null }], bars);
    expect(none.map((b) => [b.barDate, b.shown[0]!.grade, b.opening])).toEqual([["2023-01-01", "C", true]]);
    const later = gradeStepsByBar([{ ...step("2022-10-03", "C"), barDate: null }, { ...step("2022-12-01", "B", "C"), barDate: null }, { ...step("2023-02-10", "A", "B"), barDate: "2023-02-01" }], bars);
    expect(later.map((b) => [b.barDate, b.before, b.shown.map((s) => s.grade).join(" "), b.opening])).toEqual([["2023-01-01", null, "B", true], ["2023-02-01", "B", "A", false]]);
    // Before the first grade there is none, and the caption says so.
    const all = [step("2022-10-03", "C"), step("2025-11-11", "B", "C")];
    expect([gradeOn(all, "2022-09-30"), gradeOn(all, barEnd("2022-10-01", "1mo")), gradeOn(all, "2025-11-10"), gradeOn(all, "2026-01-01")]).toEqual([null, "C", "C", "B"]);
  });
  const HISTORY = new URL("../../../desk/uniform-grade-history.json", import.meta.url).pathname;
  test.skipIf(!existsSync(HISTORY))("every name, timeframe, range, year and width: a grade in view, nothing overlaps, no drop is swallowed", () => {
    const names = parseGradeActionsHistoryFile(readFileSync(HISTORY, "utf8"))!.actionsByTicker;
    const iso = (d: Date) => d.toISOString().slice(0, 10);
    const run = (from: string, to: string, next: (d: Date) => void) => {
      const out: { date: string }[] = [];
      for (const d = new Date(`${from}T12:00:00Z`); iso(d) <= to; next(d)) out.push({ date: iso(d) });
      return out;
    };
    const daily = run("2025-12-18", "2026-12-30", (d) => d.setUTCDate(d.getUTCDate() + 1)).filter((b) => isNyseSession(b.date));
    const weekly = run("2021-01-04", "2026-12-28", (d) => d.setUTCDate(d.getUTCDate() + 7));
    const monthly = run("2021-01-01", "2026-12-01", (d) => d.setUTCMonth(d.getUTCMonth() + 1));
    let windows = 0;
    const hiddenDrops: Record<string, number> = {};
    for (const [, entries] of Object.entries(names)) {
      const r = resolveMarkerBars(deriveHistoryGradeChanges(entries), daily, weekly, monthly);
      for (const [tf, bars, ranges] of [["1d", daily, [22, 60, 132, 252]], ["1w", weekly, [26, 52, 156, weekly.length]], ["1mo", monthly, [12, 36, monthly.length]]] as const) {
        const steps = gradeStepsByBar(r.map((m) => ({ ...m, barDate: (tf === "1w" ? m.weekBarDate : tf === "1mo" ? m.monthBarDate : m.barDate) ?? barAtOrNext(m.date, bars) })), [...bars]);
        // Every change sits in exactly one bar, and that bar ends on the grade in force.
        expect(steps.filter((b) => !b.opening).flatMap((b) => b.steps).length).toBe(r.filter((m) => m.date >= bars[0]!.date).length);
        for (const b of steps) if (!b.opening) expect(newGradeOf(b.shown[b.shown.length - 1]!)).toBe(gradeOn(r, barEnd(b.barDate, tf))!);
        const views = [...ranges.map((n) => bars.slice(-n)), ...["2022", "2023", "2024", "2025", "2026"].map((y) => bars.filter((b) => b.date.startsWith(y)))].filter((w) => w.length > 0);
        for (const [i, view] of views.entries())
          for (const width of [270, 330, 640, 1100]) {
            windows++;
            const l = layoutGradeChips(steps, view.map((b) => b.date), width);
            const boxes = l.chips.flatMap((c) => c.bar.shown.map((_s, k) => ({ row: c.level + k, a: c.cx - Math.max(...c.bar.shown.map((x) => l.size.width(newGradeOf(x)))) / 2, w: Math.max(...c.bar.shown.map((x) => l.size.width(newGradeOf(x)))) })));
            for (const [x, p] of boxes.entries()) for (const q of boxes.slice(x + 1)) if (p.row === q.row) expect(p.a + p.w <= q.a || q.a + q.w <= p.a).toBe(true);
            for (const b of boxes) expect(b.a >= 0 && b.a + b.w <= width).toBe(true);
            // Nothing vanishes unsaid, and the newest grade always stands.
            const due = steps.filter((b) => view.some((v) => v.date === b.barDate));
            const pale = view[0]!.date >= "2022-10-03" && !due.some((b) => b.barDate === view[0]!.date) ? 1 : 0;
            expect(l.chips.length + l.hidden.length).toBe(due.length + pale);
            expect(l.chips.length).toBeGreaterThan(0);
            expect(l.chips.filter((c) => c.bar.opening && c.bar.barDate === view[0]!.date).length).toBe(pale || (due[0]?.opening ? 1 : 0));
            const newest = steps[steps.length - 1]!;
            if (due.includes(newest)) expect(l.chips.some((c) => c.bar === newest)).toBe(true);
            // After October 3, 2022 every window names a grade at both ends.
            if (view[0]!.date >= "2022-10-03") expect(gradeOn(r, barEnd(view[0]!.date, tf))).not.toBeNull();
            expect(gradeOn(r, barEnd(view[view.length - 1]!.date, tf))).not.toBeNull();
            const lost = l.hidden.filter((b) => b.shown.some((s) => gradeRank(newGradeOf(s)) < Math.min(2, gradeRank(b.before)))).length;
            if (lost) hiddenDrops[`${tf} ${i < ranges.length ? ranges[i] : view[0]!.date.slice(0, 4)} ${width}`] = (hiddenDrops[`${tf} ${i < ranges.length ? ranges[i] : view[0]!.date.slice(0, 4)} ${width}`] ?? 0) + lost;
          }
      }
    }
    expect(windows).toBeGreaterThan(5000);
    // A drop to B or C finds room everywhere but on "All" and three years of weeks on a phone, and is counted there.
    for (const k of Object.keys(hiddenDrops)) expect(k).toMatch(/^(1w (156|313)|1mo 72) (270|330|640)$/);
    if (process.env.SHOW) console.log(windows, "windows", hiddenDrops);
  });
  test("desk history accumulates across syncs; fresh grades always win", () => {
    const latest = (grades: Record<string, string>, asOf: string) =>
      JSON.stringify({ captured_at: `${asOf}T19:40:00`, desk_as_of: asOf, grades });
    const daily = (rows: [string, string, string][], asOf: string) =>
      parseDailyGrades(JSON.stringify({
        latest_close: asOf,
        daily_grades: rows.map(([ticker, grade, prior]) => ({ ticker, grade, prior_grade: prior })),
      }));
    // Day 1: CLS (merged) changes A -> A+ on the daily run.
    const day1 = buildDeskDoc(latest({ IREN: "B" }, "2026-12-11"), null, null,
      daily([["IREN", "B", "B"], ["CLS", "A+", "A"]], "2026-12-11"))!;
    expect(day1.transitions?.["CLS"]).toEqual([{ from: "A", to: "A+", date: "2026-12-11" }]);
    expect(day1.tracked).toEqual(["IREN"]);
    // Day 2: prior now equals grade — a stateless rebuild drops the
    // transition and tenure; the merge keeps both.
    const day2 = buildDeskDoc(latest({ IREN: "B" }, "2026-12-14"), null, null,
      daily([["IREN", "B", "B"], ["CLS", "A+", "A+"]], "2026-12-14"))!;
    expect(day2.transitions?.["CLS"]).toBeUndefined();
    const merged = mergeDeskHistory(day1, day2);
    expect(merged.transitions?.["CLS"]).toEqual([{ from: "A", to: "A+", date: "2026-12-11" }]);
    expect(merged.gradeSince?.["CLS"]).toBe("2026-12-11");
    expect(merged.lastChanges["CLS"]).toEqual({ from: "A", to: "A+", date: "2026-12-11" });
    expect(merged.grades["CLS"]).toBe("A+");
    expect(merged.deskAsOf).toBe("2026-12-14");
  });
  test("graded universe is in the watchlist universe (AMZN/NFLX)", () => {
    expect(ALL_TICKERS).toContain("AMZN");
    expect(ALL_TICKERS).toContain("NFLX");
    expect(ALL_TICKERS).toContain("DRAM");
    expect(ALL_TICKERS).toContain("SMH");
    expect(ALL_TICKERS).toContain("GLW");
    for (const t of ["VOO", "SCHG", "QUAL", "MOAT", "DGRO", "AVUV"])
      expect(ALL_TICKERS).toContain(t);
    expect(new Set(ALL_TICKERS).size).toBe(ALL_TICKERS.length);
  });
  test("15m placement: first bar of ET date, absent outside window", () => {
    const bars = [{ ts: "2026-12-10T14:30:00.000Z" }, { ts: "2026-12-10T14:45:00.000Z" }, { ts: "2026-12-11T14:30:00.000Z" }];
    const key = (ts: string) => ts.slice(0, 10);
    expect(intradayMarkerBarKey("2026-12-10", bars, key)).toBe("2026-12-10T14:30:00.000Z");
    expect(intradayMarkerBarKey("2026-11-13", bars, key)).toBeNull();
  });
  test("seeded settings never include AVAV/IRE, entry prices recorded", () => {
    const settings = seededSettings({ irenShares: 100, sndkShares: 50, irenEntryPrice: 10, sndkEntryPrice: 20 });
    expect(settings.map((x) => x.ticker)).toEqual(["IREN", "QQQ", "VIX", "SNDK"]);
    // Dec 16, 2026: IREN avg-cost blended after Dec 14 buy; SNDK is
    // the Dec 15 re-entry lot; QQQ not held (shares null).
    expect(settings[0]!.entryPrice).toBe(10);
    expect(settings[1]!.shares).toBeNull();
    expect(settings[3]!.entryPrice).toBe(20);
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
  // Dec 21 2026: challenger track's first risk-on day recorded
  // lastRegime VOL with ledger riskOn=true. Donut read Builders
  // 100% while label-only gates said market weak; regimeOnOf is
  // now the one derivation every surface uses.
  const volRow = (riskOn: boolean) => [{ date: "2026-12-21", session: 29, regime: "VOL", w: 1,
    totalValue: 9463, cumReturnPct: -5.4, drawdownPct: -7.7,
    spyCumReturnPct: -2.8, qqqCumReturnPct: 0.1, riskOn,
    basket: riskOn ? "Builders" : "QQQ" }];
  test("VOL + ledger riskOn=true is risk-on everywhere", () => {
    const vol = track({ lastRegime: "VOL", lastW: 1, series: volRow(true) });
    expect(regimeOnOf(vol)).toBe(true);
    expect(buildRotationDonut({ track: vol })).toEqual({
      regime: "RISK-ON", basket: "Builders",
      slices: [{ label: "Builders", pct: 100, ticker: null }], asOf: "2026-12-11",
    });
    expect(buildToday({ desk: null, strategyTrack: vol, irenSettings: null }).regimeLine)
      .toBe("Market strong — rotation on · 100% in the leading group");
  });
  test("VOL + ledger riskOn=false stays risk-off", () => {
    const vol = track({ lastRegime: "VOL", lastW: 0, series: volRow(false) });
    expect(regimeOnOf(vol)).toBe(false);
    expect(buildRotationDonut({ track: vol })?.regime).toBe("RISK-OFF");
    expect(buildToday({ desk: null, strategyTrack: vol, irenSettings: null }).regimeLine)
      .toBe("Market weak — rotation paused · 100% QQQ");
  });
  test("unknown/missing label: ledger row wins, no row is unknown", () => {
    expect(regimeOnOf({ lastRegime: "SOMETHING", series: [{ riskOn: true }] })).toBe(true);
    expect(regimeOnOf({ lastRegime: null, series: [{ riskOn: false }] })).toBe(false);
    expect(regimeOnOf({ lastRegime: "VOL", series: [] })).toBeNull();
    expect(regimeOnOf({ lastRegime: "VOL" })).toBeNull();
    expect(regimeOnOf(null)).toBeNull();
    // Explicit labels always win over a stale ledger row.
    expect(regimeOnOf({ lastRegime: "INDEX", series: [{ riskOn: true }] })).toBe(false);
    expect(regimeOnOf({ lastRegime: "RISK-ON", series: [{ riskOn: false }] })).toBe(true);
    // Caller fallback only when track stance is unknown.
    expect(regimeOnOf({ lastRegime: "VOL", series: [] }, true)).toBe(true);
    expect(regimeOnOf({ lastRegime: "VOL", series: [{ riskOn: false }] }, true)).toBe(false);
    expect(buildRotationDonut({ track: track({ lastRegime: "VOL", series: [] }) })).toBeNull();
  });
  // Parse level: VOL must survive parseStrategyTrack RAW. Rewriting
  // it to RISK-ON at parse time would make regimeOnOf's explicit-
  // label branch win over a risk-off ledger — the ledger row's
  // riskon flag is the only thing that may decide a VOL day.
  const volStatus = (w: number) => JSON.stringify({
    total_value: 9463, cash: 0, peak_value: 10224.58, drawdown: -0.077,
    last_regime: "VOL", last_w: w, sessions_since_start: 29,
    last_processed_date: "2026-12-21",
  });
  const volLedger = (riskon: boolean, w: number) => [
    "date,session,regime,w,total_value,cum_return,drawdown,spy_cum_return,qqq_cum_return,riskon,notes",
    `2026-12-21,29,VOL,${w},9463,-0.054,-0.077,-0.028,0.001,${riskon},Rotation leader at prior close: Builders`,
  ].join("\n");
  test("parse: VOL stays VOL; ledger riskon=true reads risk-on everywhere", () => {
    const parsed = parseStrategyTrack(volStatus(1), volLedger(true, 1), null)!;
    expect(parsed.lastRegime).toBe("VOL");
    expect(parsed.series[0]?.regime).toBe("VOL");
    expect(parsed.series[0]?.riskOn).toBe(true);
    expect(regimeOnOf(parsed)).toBe(true);
    expect(buildRotationDonut({ track: parsed })).toEqual({
      regime: "RISK-ON", basket: "Builders",
      slices: [{ label: "Builders", pct: 100, ticker: null }], asOf: "2026-12-21",
    });
    expect(buildToday({ desk: null, strategyTrack: parsed, irenSettings: null }).regimeLine)
      .toBe("Market strong — rotation on · 100% in the leading group");
  });
  test("parse: VOL stays VOL; ledger riskon=false reads risk-off everywhere", () => {
    const parsed = parseStrategyTrack(volStatus(0), volLedger(false, 0), null)!;
    expect(parsed.lastRegime).toBe("VOL");
    expect(parsed.series[0]?.regime).toBe("VOL");
    expect(parsed.series[0]?.riskOn).toBe(false);
    expect(regimeOnOf(parsed)).toBe(false);
    expect(buildRotationDonut({ track: parsed })).toEqual({
      regime: "RISK-OFF", basket: "QQQ",
      slices: [{ label: "QQQ", pct: 100, ticker: "QQQ" }], asOf: "2026-12-21",
    });
    expect(buildToday({ desk: null, strategyTrack: parsed, irenSettings: null }).regimeLine)
      .toBe("Market weak — rotation paused · 100% QQQ");
  });
  test("parse: VOL with no ledger row is unknown, buy gate off", () => {
    const parsed = parseStrategyTrack(volStatus(1), "date,regime,riskon", null)!;
    expect(parsed.lastRegime).toBe("VOL");
    expect(parsed.series).toEqual([]);
    expect(regimeOnOf(parsed)).toBeNull();
    // The buy gate's exact read in actions.ts / build-snapshot.ts.
    expect(regimeOnOf(parsed) ?? false).toBe(false);
    expect(buildRotationDonut({ track: parsed })).toBeNull();
    expect(buildToday({ desk: null, strategyTrack: parsed, irenSettings: null }).regimeLine)
      .toBe("Market state: VOL");
  });
});

describe("best-buys ranking (newest upgrades first, Ani 2026-12-25)", () => {
  const c = (ticker: string, grade: string, distPct: number) => ({
    ticker, grade, price: 100, changePercent: 0, ret5d: null, downStreak: 0, triggerLabel: "Pivot",
    triggerPrice: 100 + distPct, distPct, rankDistPct: distPct, confirmed: distPct < 0,
    belowTrigger: false, state: "waiting" as const, blockers: [],
  });
  test("newest upgrade first: fresh A above older A+, undated last", () => {
    const ranked = rankBuyCandidates(
      [c("OLD", "A+", 1), c("NEW", "A", 30), c("MID", "A+", 5), c("NON", "A+", 1)],
      new Map([["OLD", 9], ["NEW", 1], ["MID", 5], ["NON", 9]]),
      new Map(),
      new Map([["OLD", "2026-12-15"], ["NEW", "2026-12-24"], ["MID", "2026-12-20"]]),
    ).map((x) => x.ticker);
    // Freshness beats grade and conviction; NON has no recorded
    // upgrade date, so it ranks after every dated name.
    expect(ranked).toEqual(["NEW", "MID", "OLD", "NON"]);
  });
  test("same upgrade date (and undated): grade, conviction, |distance|, catalyst, ticker", () => {
    const ranked = rankBuyCandidates(
      [c("AAA", "A", 1), c("BBB", "A+", 30), c("CCC", "A+", 5), c("DDD", "A+", 5), c("EEE", "A+", 5)],
      new Map([["AAA", 9], ["BBB", 1], ["CCC", 2], ["DDD", 2], ["EEE", 2]]),
      new Map([["CCC", 20], ["DDD", 3]]),
      new Map(),
    ).map((x) => x.ticker);
    // All undated -> old importance order: BBB only A+ at conviction
    // 1, after conviction-2 A+ names; DDD before CCC on catalyst;
    // EEE (no catalyst) last of the three; AAA (A) last overall.
    expect(ranked).toEqual(["DDD", "CCC", "EEE", "BBB", "AAA"]);
    const sameDay = rankBuyCandidates(
      [c("AAA", "A", 1), c("BBB", "A+", 30)],
      new Map([["AAA", 9], ["BBB", 1]]),
      new Map(),
      new Map([["AAA", "2026-12-24"], ["BBB", "2026-12-24"]]),
    ).map((x) => x.ticker);
    expect(sameDay).toEqual(["BBB", "AAA"]);
  });
  test("upgrade dates come only from an upward last change into the current grade", () => {
    const dates = lastUpgradeDates(
      [c("MU", "A+", 1), c("DWN", "A", 1), c("STALE", "A+", 1), c("NONE", "A", 1)],
      {
        MU: { from: "A", to: "A+", date: "2026-12-24" },
        DWN: { from: "A+", to: "A", date: "2026-12-24" },
        STALE: { from: "B", to: "A", date: "2026-12-20" },
      },
    );
    expect([...dates.entries()]).toEqual([["MU", "2026-12-24"]]);
    expect(lastUpgradeDates([c("MU", "A+", 1)], null).size).toBe(0);
  });
  test("row wording is plain: level + what must happen, no trigger label (Ani 2026-12-25)", () => {
    expect(buyTriggerLine({ confirmed: false, triggerPrice: 181.15, dispPrice: 179.05, dispDistPct: 1.2, belowTrigger: false }))
      .toBe("Needs close above $181.15 · 1.2% away");
    expect(buyTriggerLine({ confirmed: false, triggerPrice: 181.15, dispPrice: 182.4, dispDistPct: -0.7, belowTrigger: false }))
      .toBe("Above $181.15 intraday — needs a close above it");
    expect(buyTriggerLine({ confirmed: true, triggerPrice: 181.15, dispPrice: 183, dispDistPct: -1, belowTrigger: false }))
      .toBe("Closed above $181.15 ✓");
    expect(buyTriggerLine({ confirmed: true, triggerPrice: 181.15, dispPrice: 180, dispDistPct: 0.6, belowTrigger: true }))
      .toBe("Closed above $181.15 ✓ · now back below it");
  });
  test("pill: BUY, or WAIT + short non-trigger blockers, trigger never repeated", () => {
    expect(buyPillText("buy", [])).toBe("BUY");
    expect(buyPillText("waiting", ["Wait — buy only if it closes above $181.15"])).toBe("WAIT");
    expect(buyPillText("waiting", ["Wait — buy only if it closes above $181.15", "Market weak — rotation paused"]))
      .toBe("WAIT · Market weak");
    expect(buyPillText("waiting", ["Big event window — wait to buy"])).toBe("WAIT · Big event window");
    // Not proven is binding and stands alone, even beside the guard:
    // never "buy once the event passes".
    expect(buyPillText("waiting", [NOT_PROVEN_BLOCKER, "Big event window — wait to buy"]))
      .toBe("WAIT · Not proven");
    // Not-proven rows keep the plain Dec 25 wording — no "buy line".
    expect(buyTriggerLine({ confirmed: true, triggerPrice: 181.15, dispPrice: 183, dispDistPct: -1, belowTrigger: false, notProven: true }))
      .toBe("Closed above $181.15 ✓ · not a buy yet");
    expect(buyTriggerLine({ confirmed: false, triggerPrice: 181.15, dispPrice: 179.05, dispDistPct: 1.2, belowTrigger: false, notProven: true }))
      .toBe("Needs close above $181.15 · 1.2% away · not a buy yet");
  });
  test("grade vs price: MU-shaped A+ drop is stated, calm names stay quiet", () => {
    // MU Dec 2026 shape: A+ while falling hard into Dec 29.
    const bars = [
      { date: "2026-12-18", close: 820 },
      { date: "2026-12-21", close: 806 },
      { date: "2026-12-22", close: 790 },
      { date: "2026-12-23", close: 778 },
      { date: "2026-12-24", close: 760 },
      { date: "2026-12-28", close: 746 },
      { date: "2026-12-29", close: 712.35 },
    ];
    const move = recentPriceMove(bars, new Date("2026-12-29T22:00:00Z"));
    expect(move?.pct5).toBe(-11.6);
    expect(move?.downStreak).toBe(6);
    expect(gradePriceDropLine("A+", move))
      .toBe("Price is dropping: -11.6% in 5 sessions · 6 straight down closes. A+ is a business/value grade, not a buy signal.");
    // Below-A grades and calm A names get no line.
    expect(gradePriceDropLine("B", move)).toBeNull();
    expect(gradePriceDropLine("A+", { pct5: -1.2, downStreak: 1, fromDate: "2026-12-22", asOf: "2026-12-29" })).toBeNull();
    // Intraday: today's unfinished bar never counts as a close.
    const intraday = recentPriceMove(
      [...bars.slice(0, -1), { date: "2026-12-29", close: 600 }],
      new Date("2026-12-29T15:00:00Z"), // 10:00 ET
    );
    expect(intraday?.asOf).toBe("2026-12-28");
    // Too few closes: no partial-window percentage.
    expect(recentPriceMove(bars.slice(0, 5), new Date("2026-12-29T22:00:00Z"))).toBeNull();
  });
  test("live distPct moves do not rerank (rankDistPct is close-based)", () => {
    const a = { ...c("AAA", "A+", 1), distPct: 40 };
    const b = { ...c("BBB", "A+", 5), distPct: -2 };
    expect(rankBuyCandidates([b, a], new Map(), new Map(), new Map()).map((x) => x.ticker)).toEqual(["AAA", "BBB"]);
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
    expect(out[out.length - 1]!.date).toBe(resolved[0]!.monthBarDate ?? "");
  });
});

describe("completed grades only; META provisional B never sticks (2026-12-15)", () => {
  const latest = (grades: Record<string, string>, asOf: string, captured = `${asOf}T19:40:00-05:00`) =>
    JSON.stringify({ captured_at: captured, desk_as_of: asOf, grades });
  const daily = (rows: [string, string, string][], asOf: string, generatedAt: string) =>
    parseDailyGrades(JSON.stringify({
      latest_close: asOf,
      generated_at: generatedAt,
      daily_grades: rows.map(([ticker, grade, prior]) => ({ ticker, grade, prior_grade: prior })),
    }));
  const regression = (doc: { grades: Record<string, string>; lastChanges: Record<string, { to: string }> }) => {
    for (const [ticker, change] of Object.entries(doc.lastChanges)) {
      expect(change.to).toBe(doc.grades[ticker] ?? "");
    }
  };

  test("completed-run clock: intraday partial is provisional, EOD/morning completed", () => {
    expect(isCompletedGradeRun("2026-12-15T11:00:00-05:00", "2026-12-15")).toBe(false);
    expect(isCompletedGradeRun("2026-12-15T16:11:01-05:00", "2026-12-15")).toBe(true);
    expect(isCompletedGradeRun("2026-12-16T07:39:00-05:00", "2026-12-15")).toBe(true);
    expect(isCompletedGradeRun("2026-12-15T09:34:00-05:00", "2026-12-15")).toBe(false);
  });

  test("provisional intraday B sets no grade and records no transition", () => {
    const doc = buildDeskDoc(latest({ META: "A+" }, "2026-12-14"), null, null,
      daily([["META", "B", "A+"]], "2026-12-15", "2026-12-15T11:00:00-05:00"))!;
    expect(doc.grades["META"]).toBe("A+");
    expect(doc.deskAsOf).toBe("2026-12-14");
    expect(doc.transitions?.["META"]).toBeUndefined();
    expect(doc.lastChanges["META"]).toBeUndefined();
    regression(doc);
  });

  test("provisional tracker capture is ignored for the completed snapshot", () => {
    const history = latest({ META: "A+" }, "2026-12-14");
    const doc = buildDeskDoc(
      latest({ META: "B" }, "2026-12-15", "2026-12-15T11:00:00-05:00"),
      history, null, null)!;
    expect(doc.grades["META"]).toBe("A+");
    expect(doc.transitions?.["META"]).toBeUndefined();
    regression(doc);
  });

  test("completed EOD A+ reconciles away the recorded same-day A+ -> B", () => {
    // Stored doc as the bug left it: current A+ everywhere, but the
    // provisional transition survived as last change + marker.
    const stored = {
      capturedAt: "2026-12-15T16:11:01-05:00",
      deskAsOf: "2026-12-15",
      deskDisplay: null,
      grades: { META: "A+", CLS: "A+" },
      lastChanges: {
        META: { from: "A+", to: "B", date: "2026-12-15" },
        CLS: { from: "A", to: "A+", date: "2026-12-11" },
      },
      latestChanges: [{ ticker: "META", from: "A+", to: "B" }],
      transitions: {
        META: [{ from: "A+", to: "B", date: "2026-12-15" }],
        CLS: [{ from: "A", to: "A+", date: "2026-12-11" }],
      },
      gradeSince: { META: "2026-11-11", CLS: "2026-12-11" },
      tracked: ["META"],
    };
    const fixed = reconcileDeskDoc(stored);
    expect(fixed.grades["META"]).toBe("A+");
    expect(fixed.transitions?.["META"]).toBeUndefined();
    expect(fixed.lastChanges["META"]).toBeUndefined();
    expect(fixed.latestChanges).toEqual([]);
    expect(fixed.gradeSince?.["META"]).toBe("2026-11-11");
    expect(fixed.lastChanges["CLS"]).toEqual({ from: "A", to: "A+", date: "2026-12-11" });
    regression(fixed);

    // Same through the merge path: prev provisional doc (grade B on
    // Dec 15) + fresh completed doc (A+, prior A+) accumulates no B.
    const prev = { ...stored, grades: { META: "B", CLS: "A+" } };
    const fresh = buildDeskDoc(latest({ META: "A+" }, "2026-12-14"), null, null,
      daily([["META", "A+", "A+"], ["CLS", "A+", "A+"]], "2026-12-15", "2026-12-15T16:11:01-05:00"))!;
    const merged = mergeDeskHistory(prev, fresh);
    expect(merged.grades["META"]).toBe("A+");
    expect(merged.transitions?.["META"]).toBeUndefined();
    expect(merged.lastChanges["META"]).toBeUndefined();
    expect(merged.lastChanges["CLS"]).toEqual({ from: "A", to: "A+", date: "2026-12-11" });
    regression(merged);
  });

  test("genuine completed downgrade still records; morning run grades yesterday", () => {
    const doc = buildDeskDoc(latest({ META: "A+" }, "2026-12-14"), null, null,
      daily([["META", "B", "A+"]], "2026-12-15", "2026-12-16T07:39:00-05:00"))!;
    expect(doc.grades["META"]).toBe("B");
    // Dec 15 flip carries the documented basis-change why.
    expect(doc.transitions?.["META"]).toEqual([{ from: "A+", to: "B", date: "2026-12-15", why: "valuation measure changed" }]);
    expect(doc.lastChanges["META"]).toEqual({ from: "A+", to: "B", date: "2026-12-15", why: "valuation measure changed" });
    regression(doc);
  });
});

describe("per-ticker valuation metric + peer groups (2026-12-15 audit)", () => {
  const snap = (ticker: string, over: Record<string, number | null> = {}) =>
    ({
      ticker, peForward: 20, peTrailing: 25, evSales: 5, evEbitda: 12,
      priceSales: 4, priceBook: 2, evSalesForward: 3, evHistAvg: 4, ...over,
    }) as never;
  const all = [
    snap("IREN", { evSalesForward: 3 }), snap("CRWV", { evSalesForward: 9 }),
    snap("META", { peForward: 18.5 }), snap("MSFT", { peForward: 28 }), snap("GOOGL", { peForward: 24 }),
    snap("AAPL", { peForward: 32 }), snap("AMZN", { peForward: 23 }), snap("NFLX", { peForward: 15.6 }),
    snap("PLTR", { peForward: 70 }), snap("ORCL", { peForward: 10 }),
    snap("SNPS", { peForward: 19 }), snap("CDNS", { peForward: 40 }),
    snap("NVDA", { peForward: 7.2 }), snap("COP", { evEbitda: 5.4 }), snap("XOM", { evEbitda: 6 }),
    snap("CVX", { evEbitda: 7 }), snap("EOG", { evEbitda: 6.5 }), snap("SLB", { evEbitda: 9.9 }),
    snap("JPM", { peForward: 11.3, priceBook: 2.1 }), snap("NEE", { peForward: 18.1 }),
    snap("UNH", { peForward: 14.4 }), snap("HD", { peForward: 21 }), snap("WMT", { peForward: 37 }),
    snap("COST", { peForward: 40 }), snap("PG", { peForward: 23 }), snap("KO", { peForward: 26 }),
    snap("ANET", { peForward: 31.6 }), snap("CLS", { peForward: 9.1 }), snap("ETN", { peForward: 18.7 }),
    snap("MU", { peForward: 3.7, evEbitda: 7.3 }), snap("SNDK", { peForward: 2.3, evEbitda: 4.4 }),
    snap("WDC", { peForward: 8 }), snap("STX", { peForward: 9 }),
  ];
  const groups = buildPeerGroups(all as never[]);

  test("defective groups split; PLTR/ORCL out of big-tech; JPM/NEE out of industrials", () => {
    const byId = new Map(PEER_GROUPS.map((g) => [g.id, g]));
    expect(byId.get("big-tech")!.tickers).not.toContain("PLTR");
    expect(byId.get("big-tech")!.tickers).not.toContain("ORCL");
    expect(byId.get("software")!.tickers).toEqual(["PLTR", "ORCL"]);
    expect(byId.get("eda")!.tickers).toEqual(["SNPS", "CDNS"]);
    expect(byId.get("semis")!.tickers).not.toContain("SNPS");
    expect(byId.get("networking")!.tickers).toEqual(["ANET"]);
    expect(byId.get("ems")!.tickers).toEqual(["CLS"]);
    expect(byId.get("electrical")!.tickers).toEqual(["ETN"]);
    expect(byId.get("staples")!.tickers).toEqual(["PG", "KO"]);
    expect(byId.get("retail")!.tickers).toEqual(["WMT", "COST", "HD"]);
    expect(byId.get("pharma")!.tickers).toEqual(["JNJ", "LLY"]);
    expect(byId.get("payer")!.tickers).toEqual(["UNH"]);
    expect(byId.get("industrials")!.tickers).toEqual(["GE", "CAT", "LIN"]);
    expect(byId.get("bank")!.tickers).toEqual(["JPM"]);
    expect(byId.get("utility")!.tickers).toEqual(["NEE"]);
    expect(byId.get("energy")!.metric).toBe("evEbitda");
    expect(byId.get("neoclouds")!.metric).toBe("evSalesForward");
  });

  test("median not mean; anchors labelled; singletons have no median", () => {
    const meta = peerGroupFor("META", groups)!;
    // big-tech peForward: 15.6,18.5,23,24,28,32 -> median 23.5 (mean 23.5 too here; PLTR excluded is the point)
    expect(meta.median).toBe(23.5);
    expect(meta.peers.map((x) => x.ticker)).not.toContain("PLTR");
    const snps = peerGroupFor("SNPS", groups)!;
    expect(snps.anchorLabel).toBe("Software middle value");
    expect(snps.median).toBe(40); // software anchor median of 70/10
    const pltr = peerGroupFor("PLTR", groups)!;
    expect(pltr.median).toBe(23.5); // big-tech anchor
    for (const t of ["JPM", "NEE", "UNH", "ANET", "CLS", "ETN"]) {
      const g = peerGroupFor(t, groups)!;
      expect(g.noPeers).toBe(true);
      expect(g.median).toBeNull();
    }
    expect(peerGroupFor("QQQ", groups)).toBeNull();
  });

  test("value reason is verdict only (multiples live in the strip); JPM neutral; memory caveat; n/a honest", () => {
    const metaSnap = all.find((x) => (x as { ticker: string }).ticker === "META") as never;
    const metaReason = valueReason(metaSnap, peerGroupFor("META", groups));
    expect(metaReason).toMatch(/cheaper|in line|pricier/i);
    expect(metaReason).not.toContain("×"); // no duplicated multiple
    const jpmSnap = all.find((x) => (x as { ticker: string }).ticker === "JPM") as never;
    expect(valueReason(jpmSnap, peerGroupFor("JPM", groups))).toContain("No peer banks");
    const muSnap = all.find((x) => (x as { ticker: string }).ticker === "MU") as never;
    expect(valueReason(muSnap, peerGroupFor("MU", groups))).toContain("peak earnings");
    const copSnap = all.find((x) => (x as { ticker: string }).ticker === "COP") as never;
    expect(valueReason(copSnap, peerGroupFor("COP", groups))).toMatch(/cheaper|in line|pricier/i);
    const missing = snap("NVDA", { peForward: null }) as never;
    expect(valueReason(missing, peerGroupFor("NVDA", groups))).toContain("unavailable");
    expect(valueReason(snap("QQQ") as never, null)).toContain("Fund");
  });
});

describe("destination extension gate (2026-12-16 CRWV)", () => {
  const zones = parseZonesFile(JSON.stringify({
    generated_at: "2026-12-16T00:00:00Z",
    tickers: {
      CRWV: {
        as_of: "2026-12-15", targets: [], last_close: 41.24, atr14: 4.7,
        support_zones: [{ lo: 36.23, hi: 38.57, touches: 3, last_touch: "2026-12-14" }],
        resistance_zones: [{ lo: 55.76, hi: 58.1, touches: 4, last_touch: "2026-12-03" }],
        inside_zone: [{ lo: 39.41, hi: 41.75, touches: 3, last_touch: "2026-12-14" }],
      },
    },
  }));
  const entry = zones!.tickers.get("CRWV");
  const risk = { asOf: "2026-12-16", leader: null, gateOn: false, transfers: [{ source: "IREN", dest: "CRWV", pct: 15 }] };
  const queue = (quote: { price: number; prevClose: number; vwap: number | null }, now: Date, asOf = "2026-12-16") =>
    buildActionQueue({
      decisionStrips: {}, riskDoc: { ...risk, asOf }, vwap: null, destinationFires: [],
      verifiedEarnings: new Map(), held: new Set(["IREN"]), positionDetails: new Map(),
      zonesFile: zones, destinationQuotes: new Map([["CRWV", quote]]), now, destinationsOff: false,
    });

  test("extended destination reads WAIT + pullback, never TRIM move-now", () => {
    // Dec 16 live shape: $46.09, prev $41.24, VWAP $44.40 (+3.8%, +1.03 ATR day).
    const rows = queue({ price: 46.09, prevClose: 41.24, vwap: 44.4 }, new Date("2026-12-16T19:20:00Z"));
    expect(rows[0]?.verb).toBe("WAIT");
    expect(rows[0]?.detail).toContain("→ CRWV 15%");
    expect(rows[0]?.detail).toContain("wait for $41.75 or lower");
    const pill = buildStatusPill(risk, null, new Date("2026-12-16T19:20:00Z"), {
      destinationQuotes: new Map([["CRWV", { price: 46.09, prevClose: 41.24, vwap: 44.4 }]]),
      zonesFile: zones, destinationsOff: false,
    });
    expect(pill.label).toBe("Wait for CRWV at $41.75 or lower");
  });

  test("index-removal window alone gates; after it, calm destination trims", () => {
    const calm = { price: 42.5, prevClose: 41.24, vwap: 42.2 };
    expect(destinationGate("CRWV", calm, entry, "2026-12-16").extended).toBe(true);
    expect(destinationGate("CRWV", calm, entry, "2026-12-16").reason).toContain("leaves the Nasdaq-100");
    const rows = queue(calm, new Date("2026-12-22T19:20:00Z"), "2026-12-22");
    expect(rows[0]?.verb).toBe("TRIM");
    expect(rows[0]?.detail).toBe("→ CRWV 15%");
  });

  test("near resistance gates even on a calm day", () => {
    const gate = destinationGate("CRWV", { price: 54.5, prevClose: 54.0, vwap: 54.2 }, entry, "2027-01-05");
    expect(gate.extended).toBe(true);
    expect(gate.reason).toBe("at a price ceiling");
  });
});

describe("resolveRegularPrice (2026-12-16 CLS parity failure)", () => {
  const bar = (date: string, close: number) =>
    ({ date, open: close, high: close, low: close, close, volume: 1 }) as never;
  const clsBars = [bar("2026-12-14", 201.17), bar("2026-12-15", 203.42), bar("2026-12-16", 229.98)];
  const staleZones = { as_of: "2026-12-14", last_close: 201.17 };

  test("post-close: completed Dec 16 close beats stale Dec 14 zones close", () => {
    const r = resolveRegularPrice({
      points: clsBars, quotePrice: 229.98, zonesEntry: staleZones,
      now: new Date("2026-12-16T21:02:00Z"), // 16:02 ET
    });
    expect(r.price).toBe(229.98);
    expect(r.source).toBe("completed-bar");
    expect(r.completedDate).toBe("2026-12-16");
  });

  // Wed evening, the series complete: the bar's close is the price.
  // (Dated Sat Dec 19 until 2026-12-30, with Thursday's and Friday's
  // bars missing: that is a lagging series, covered below.)
  test("closed market: completed bar close beats drifting provider print", () => {
    const r = resolveRegularPrice({
      points: clsBars, quotePrice: 230.41, zonesEntry: staleZones,
      now: new Date("2026-12-17T03:00:00Z"), // Wed 22:00 ET
    });
    expect(r.price).toBe(229.98);
  });

  test("a quiet day's close shows the same evening, not the day before's", () => {
    // Day +0.3%, today's bar not stored yet, 16:30 ET.
    const points = clsBars.slice(0, 2);
    const now = new Date("2026-12-16T21:30:00Z");
    const r = resolveRegularPrice({ points, quotePrice: 204.03, now });
    expect(r.price).toBe(204.03);
    expect(dailySeriesBases(points, r.price, now)?.changeBase).toBe(203.42);
  });

  test("regular session: live quote wins, completed is prior bar", () => {
    const r = resolveRegularPrice({
      points: clsBars, quotePrice: 228.5, zonesEntry: staleZones,
      now: new Date("2026-12-16T19:00:00Z"), // 14:00 ET
    });
    expect(r.price).toBe(228.5);
    expect(r.completedDate).toBe("2026-12-15");
  });

  test("pre-market: prior completed close, not stale zones", () => {
    const r = resolveRegularPrice({
      points: clsBars.slice(0, 2), quotePrice: 203.9, zonesEntry: staleZones,
      now: new Date("2026-12-16T13:00:00Z"), // 08:00 ET
    });
    expect(r.price).toBe(203.42);
    expect(r.completedDate).toBe("2026-12-15");
  });

  test("evening poll with lagging stored bars: fresh quote is the close", () => {
    const r = resolveRegularPrice({
      points: clsBars.slice(0, 2), quotePrice: 229.98, zonesEntry: null,
      now: new Date("2026-12-16T21:02:00Z"),
    });
    expect(r.price).toBe(229.98);
    expect(r.source).toBe("live-quote");
  });

  test("zones newer than bar series: verified zones close stands", () => {
    const r = resolveRegularPrice({
      points: clsBars.slice(0, 1), quotePrice: 203.45,
      zonesEntry: { as_of: "2026-12-15", last_close: 203.42 },
      now: new Date("2026-12-16T13:00:00Z"),
    });
    expect(r.price).toBe(203.42);
    expect(r.source).toBe("zones-close");
  });
});

describe("plain-language labels (Ani, 2026-12-16)", () => {
  test("buy blockers say what to wait for, no regime/trigger jargon", () => {
    const bars = [{ date: "2026-12-15", open: 90, high: 100, low: 80, close: 85, volume: 1 }] as never[];
    const snap = { ticker: "NVDA", price: 90, changePercent: 0, swingHigh20: null, swingLow20: null, ema21: null } as never;
    const out = buildBuyCandidates({
      deskGrades: { NVDA: "A+" },
      byTicker: new Map([["NVDA", snap]]),
      pointsByTicker: new Map([["NVDA", bars]]),
      regimeOn: false,
      guard: { active: true, eventActive: true },
    });
    // No descending trendline = no real trigger: not listed at
    // all (Dec 29, 2026 coin-flip pivot fallback removed).
    expect(out).toEqual([]);
  });
});

describe("look-through fund grading display (DRAM / SMH, 2026-12-17)", () => {
  const reasons = {
    fund: "Graded by what it holds: Micron 30% (A). 88% of the fund is graded.",
    value: "No single valuation multiple for a fund.",
    rot: "Rotation read comes from its graded holdings.",
    sent: "Earnings read is the weighted earnings stance of its graded holdings.",
  };
  const file = JSON.stringify({
    daily_grades: [
      { ticker: "DRAM", grade: "A", conviction: 0.884, action: "Hold", reasons, lookthrough: { coverage_pct: 88.2 } },
      { ticker: "QQQ", grade: "C", conviction: 0, action: "Wait", reasons },
    ],
    names_at_last_reset: [],
    a_list_at_last_reset: [],
  });

  test("parseGradesFile carries reasons/action only for look-through funds", () => {
    const snap = parseGradesFile(file);
    const dram = snap?.dailyGrades.find((g) => g.ticker === "DRAM");
    const qqq = snap?.dailyGrades.find((g) => g.ticker === "QQQ");
    expect(dram?.action).toBe("Hold");
    expect(dram?.lookthroughReasons?.fund).toContain("88% of the fund is graded");
    expect(qqq?.action).toBeNull();
    expect(qqq?.lookthroughReasons).toBeNull();
  });

  test("buildAnalyst shows compressed look-through reasons, not neutral fund wording", () => {
    const entry = parseGradesFile(file)?.dailyGrades.find((g) => g.ticker === "DRAM") ?? null;
    const out = buildAnalyst({
      ticker: "DRAM",
      entry,
      snap: { ticker: "DRAM" } as never,
      allSnaps: [],
      valuationPeerGroup: null,
      toneRec: null,
      toneStale: false,
    });
    expect(out?.action).toBe("Hold");
    expect(out?.reasons.fund).toContain("Holdings: Micron 30% (A)");
    expect(out?.reasons.fund).toContain("88% of the fund is graded");
  });

  test("compressed detail lines (Ani 2026-12-25): short clauses, no duplication", () => {
    const rec = {
      revenue_usd_m: 228, net_income_usd_m: -263, gross_margin_pct: null,
      summary: "Outlook positive: >$4B ARR target fully contracted and funded, now targeted for January 2027 (slipped from year-end on a customer design change and supplier timing); backlog up 22% to $20.3B and contracted pricing power across the book.",
      reaction_date: "2026-11-06",
    } as never;
    expect(fundReason({} as never, rec)).toBe("$228M revenue, $263M loss last quarter");
    const sent = sentReason(rec);
    expect(sent.text).toContain("Outlook positive");
    expect(sent.text).toContain("backlog up 22% to $20.3B");
    expect(sent.text).not.toContain("customer design change");
    expect(sent.text.length).toBeLessThanOrEqual(176);
    expect(sentReason(null).text).toBe("No release scored yet");
    const snaps = [
      { ticker: "IREN", ret1m: 6 }, { ticker: "CRWV", ret1m: 7 },
      { ticker: "NBIS", ret1m: 8 }, { ticker: "APLD", ret1m: 7 },
    ] as never[];
    expect(rotReason("IREN", snaps[0] as never, snaps)).toBe("+6% past month vs +7% peers — moving with peers");
    const lt = compressLookthrough({
      fund: "Graded by what it holds (Roundhill daily holdings file, 2026-12-17): Micron 30% (A+), Samsung Electronics 24%, SK hynix 23%, CXMT 6%. 88% of the fund is graded; the other 12% counts as neutral, not assumed good or bad.",
      value: "No single valuation multiple for a fund — the value read is the weighted value stance of its graded holdings.",
      rot: "Rotation read comes from its graded holdings, weighted by fund weight.",
      sent: "Earnings read is the weighted earnings stance of its graded holdings; Samsung and SK hynix count positive on record Q3 2026 results (Oct 28-29).",
    });
    expect(lt.fund).toBe("Holdings: Micron 30% (A+), Samsung Electronics 24%, SK hynix 23%, CXMT 6%. 88% graded, rest neutral");
    expect(lt.value).toBe("From graded holdings, by weight");
    expect(lt.sent).toContain("Samsung and SK hynix count positive");
  });
});

describe("action pill colors (Ani 2026-12-25: buy green, wait yellow, sell red)", () => {
  test("buy green, wait yellow, sell red, trim orange, hold neutral", () => {
    expect(ACTION_COLORS.buy.background).toBe("#2fbf71");
    expect(ACTION_COLORS.wait.background).toBe("#f2c94c");
    expect(ACTION_COLORS.sell.background).toBe("#c92a2a");
    expect(ACTION_COLORS.trim.background).toBe("#f08c00");
    // Hold is neutral theme surface, never Buy green.
    expect(ACTION_COLORS.hold.background).toBe("var(--surface2)");
    expect(ACTION_COLORS.hold.background).not.toBe(ACTION_COLORS.buy.background);
    // Every family is visually distinct.
    const bgs = Object.values(ACTION_COLORS).map((c) => c.background);
    expect(new Set(bgs).size).toBe(bgs.length);
    // Chart ink matches the pill hues.
    expect(ACTION_INK.buy).toBe(ACTION_COLORS.buy.background);
    expect(ACTION_INK.wait).toBe(ACTION_COLORS.wait.background);
    expect(ACTION_INK.trim).toBe(ACTION_COLORS.trim.background);
  });

  test("labels classify by leading verb; unknown stays neutral", () => {
    expect(actionKindOf("BUY")).toBe("buy");
    expect(actionKindOf("WAIT")).toBe("wait");
    expect(actionKindOf("WAIT · Market weak")).toBe("wait");
    expect(actionKindOf("Wait — no action")).toBe("wait");
    expect(actionKindOf("SELL")).toBe("sell");
    expect(actionKindOf("TRIM — CLOSE CONFIRMED THE BREAK")).toBe("trim");
    expect(actionKindOf("TRIM INTO STRENGTH")).toBe("trim");
    expect(actionKindOf("TAKE PROFIT")).toBe("trim");
    expect(actionKindOf("Move 15% to LRCX")).toBe("trim");
    expect(actionKindOf("DECIDE")).toBe("wait");
    expect(actionKindOf("Hold")).toBe("hold");
    expect(actionKindOf("something else")).toBe("hold");
    expect(actionPillStyle("BUY")).toEqual(ACTION_COLORS.buy);
    expect(actionPillStyle("WAIT")).toEqual(ACTION_COLORS.wait);
    expect(actionPillStyle("SELL")).toEqual(ACTION_COLORS.sell);
  });
});

describe("catalyst guard seeds (finding 5: guard could not arm past Nov 2026)", () => {
  const guardAt = (iso: string) =>
    buildGuard({ majorRows: MAJOR_EVENT_SEEDS, vixyChangePercent: null, qqqPrice: null, qqqSma200: null, now: new Date(iso) });

  test("chip law Jan 1 2027 is a seeded guard event (scope all)", () => {
    const chip = MAJOR_EVENT_SEEDS.find((m) => m.eventDate === "2027-01-01");
    expect(chip?.scope).toBe("all");
    expect(chip?.label).toContain("Chip law");
  });

  test("guard arms in the chip-law window and clears after it", () => {
    // Dec 29, 2026 (3 trading days before Jan 1): armed, chip named.
    const armed = guardAt("2026-12-29T17:00:00Z");
    expect(armed.active).toBe(true);
    expect(armed.eventActive).toBe(true);
    expect(armed.reasons.join(" ")).toContain("Chip law");
    expect(buildLiveGuard(MAJOR_EVENT_SEEDS, new Date("2026-12-29T17:00:00Z"))).toContain("Chip law");
    // Dec 21 is more than 5 trading days out: not yet armed.
    expect(guardAt("2026-12-21T17:00:00Z").active).toBe(false);
    // Mon Jan 4, 2027 — the trading day after — still armed.
    expect(guardAt("2027-01-04T17:00:00Z").active).toBe(true);
    // Jan 5, 2027 is past the trading day after: cleared.
    expect(guardAt("2027-01-05T17:00:00Z").active).toBe(false);
  });

  test("guard event stays listed through its armed window, event day included", () => {
    // Jan 1, 2027: the chip law is today and the guard is armed —
    // Upcoming events must still name it (2027-01-01 audit).
    const jan1 = buildMajorEvents(MAJOR_EVENT_SEEDS, new Date("2027-01-01T17:00:00Z"));
    expect(jan1[0]?.eventDate).toBe("2027-01-01");
    expect(jan1[0]?.guardEvent).toBe(true);
    expect(jan1[0]?.daysAway).toBe(0);
    // Jan 4 (trading day after, still armed): still listed.
    const jan4 = buildMajorEvents(MAJOR_EVENT_SEEDS, new Date("2027-01-04T17:00:00Z"));
    expect(jan4.some((m) => m.eventDate === "2027-01-01")).toBe(true);
    // Jan 5 (window closed): gone; future FOMC context rows remain.
    const jan5 = buildMajorEvents(MAJOR_EVENT_SEEDS, new Date("2027-01-05T17:00:00Z"));
    expect(jan5.some((m) => m.eventDate === "2027-01-01")).toBe(false);
    expect(jan5[0]?.eventDate).toBe("2027-01-27");
    // Past context rows never list.
    const jan28 = buildMajorEvents(MAJOR_EVENT_SEEDS, new Date("2027-01-28T17:00:00Z"));
    expect(jan28.some((m) => m.eventDate === "2027-01-27")).toBe(false);
  });

  test("FOMC context rows still never arm the guard (test #89)", () => {
    // Jan 26, 2027 is inside 5 trading days of the Jan 27 FOMC row.
    expect(guardAt("2027-01-26T17:00:00Z").active).toBe(false);
  });

  test("malformed guard row fails closed, never silently drops the event", () => {
    const bad = (rows: never[]) =>
      buildGuard({ majorRows: rows, vixyChangePercent: null, qqqPrice: null, qqqSma200: null, now: new Date("2027-02-01T17:00:00Z") });
    // Mistyped scope on the chip-law row, long after its window.
    const mistyped = MAJOR_EVENT_SEEDS.map((m) => m.eventDate === "2027-01-01" ? { ...m, scope: "al" } : m);
    expect(bad(mistyped as never[]).eventActive).toBe(true);
    expect(buildLiveGuard(mistyped, new Date("2027-02-01T17:00:00Z"))).toContain("failing closed");
    // Blank label / bad date on a guard row also arm it.
    expect(bad([{ eventDate: "2027-06-01", endDate: null, label: " ", scope: "all" }] as never[]).active).toBe(true);
    expect(bad([{ eventDate: "not-a-date", endDate: null, label: "Policy", scope: "all" }] as never[]).active).toBe(true);
    // Valid seeds after the window stay clear.
    expect(bad(MAJOR_EVENT_SEEDS as never[]).active).toBe(false);
  });
});

describe("best calls 2026-12-29: guard holds rotation, breakout destinations off", () => {
  const dec29 = new Date("2026-12-29T21:00:00Z");
  const destRisk = { asOf: "2026-12-28", leader: "Memory", gateOn: true, transfers: [{ source: "IREN", dest: "MU", pct: 15 }] };
  const floorZones = parseZonesFile(JSON.stringify({ tickers: { MU: {
    as_of: "2026-12-28", targets: [], last_close: 100, atr14: 5,
    support_zones: [{ lo: 96, hi: 102, touches: 4 }], resistance_zones: [], inside_zone: [],
  } } }));
  // Same name after a breakout: close far above its floor.
  const breakoutZones = parseZonesFile(JSON.stringify({ tickers: { MU: {
    as_of: "2026-12-28", targets: [], last_close: 130, atr14: 5,
    support_zones: [{ lo: 96, hi: 102, touches: 4 }], resistance_zones: [], inside_zone: [],
  } } }));
  const queue = (extra: Record<string, unknown>) => buildActionQueue({
    decisionStrips: { IREN: { classification: "TRIM_INTO_STRENGTH" } as never },
    riskDoc: destRisk, vwap: null, destinationFires: ["MU"],
    verifiedEarnings: new Map(), held: new Set(["IREN"]), positionDetails: new Map(),
    zonesFile: floorZones, now: dec29, ...extra,
  } as never);

  test("at a price floor + guard off: destination live only when destinations are on", () => {
    expect(destinationAtPriceFloor("MU", floorZones)).toBe(true);
    expect(liveRiskTransfers(destRisk, "2026-12-29", { zonesFile: floorZones, destinationsOff: false })).toHaveLength(1);
    expect(heldTransferReason(destRisk, "2026-12-29", { zonesFile: floorZones, destinationsOff: false })).toBeNull();
  });

  test("destinations off until Test #143: even an at-floor arm holds, guard lifted or not", () => {
    // Default (no opt): Test #144 failed both destination rules
    // vs holding, so the page names no destination and reads
    // Hold — including after the chip-law guard lifts Jan 5.
    expect(liveRiskTransfers(destRisk, "2026-12-29", { zonesFile: floorZones })).toEqual([]);
    expect(heldTransferReason(destRisk, "2026-12-29", { zonesFile: floorZones })).toBe("destinations-off");
    const pill = buildStatusPill(destRisk, null, dec29, { zonesFile: floorZones });
    expect(pill.label).toBe("Hold — no proven destination yet");
    // No queue row, no destination BUY, no bare strip TRIM beside it.
    expect(queue({})).toEqual([]);
    // Guard still names itself first while it is armed.
    expect(heldTransferReason(destRisk, "2026-12-29", { zonesFile: floorZones, guardActive: true })).toBe("guard");
  });

  test("catalyst guard holds the whole transfer: no move, no queue row, no destination BUY", () => {
    const opts = { guardActive: true, zonesFile: floorZones };
    expect(liveRiskTransfers(destRisk, "2026-12-29", opts)).toEqual([]);
    expect(heldTransferReason(destRisk, "2026-12-29", opts)).toBe("guard");
    const pill = buildStatusPill(destRisk, null, dec29, { zonesFile: floorZones, guardActive: true });
    expect(pill.label).toBe("Hold — big event window, wait to buy");
    // Even a strength strip on the source queues nothing beside the hold.
    expect(queue({ guardActive: true })).toEqual([]);
  });

  test("breakout destination is off until tested; unverifiable is not permission", () => {
    expect(destinationAtPriceFloor("MU", breakoutZones)).toBe(false);
    expect(destinationAtPriceFloor("MU", null)).toBe(false);
    expect(liveRiskTransfers(destRisk, "2026-12-29", { zonesFile: breakoutZones })).toEqual([]);
    expect(liveRiskTransfers(destRisk, "2026-12-29")).toEqual([]);
    const pill = buildStatusPill(destRisk, null, dec29, { zonesFile: breakoutZones, destinationsOff: false });
    expect(pill.label).toBe("Hold — destination not at a price floor");
    expect(queue({ zonesFile: breakoutZones })).toEqual([]);
  });

  test("confirmed-close break never queues a trim, even from a stale snapshot", () => {
    const rows = buildActionQueue({
      decisionStrips: { IREN: { classification: "TRIM_ON_CONFIRMED_CLOSE" } as never },
      riskDoc: null, vwap: null, destinationFires: [],
      verifiedEarnings: new Map(), held: new Set(["IREN"]), positionDetails: new Map(),
      zonesFile: null, now: dec29,
    });
    expect(rows).toEqual([]);
  });

  test("Best Buys: no descending trendline = no listing, never coin-flip BUY", () => {
    const bars = [
      { date: "2026-12-28", open: 85, high: 100, low: 80, close: 85, volume: 1 },
      // In-progress Dec 29 bar printing well above the pivot.
      { date: "2026-12-29", open: 90, high: 96, low: 89, close: 95, volume: 1 },
    ] as never[];
    const snap = { ticker: "NVDA", price: 95, changePercent: 0, swingHigh20: null, swingLow20: null, ema21: null } as never;
    const out = buildBuyCandidates({
      deskGrades: { NVDA: "A+" },
      byTicker: new Map([["NVDA", snap]]),
      pointsByTicker: new Map([["NVDA", bars]]),
      regimeOn: true,
      guard: { active: false, eventActive: false },
      now: new Date("2026-12-29T15:00:00Z"), // 10:00 ET, regular session
    });
    // Pivot fallback removed Dec 29, 2026: close above its own
    // day average confirmed ~49% on random prices. Intraday or
    // closed, a name with no real trigger is not a buy candidate.
    expect(out).toEqual([]);
  });

  test("Best Buys: confirmed trigger + guard lifted still WAIT · Not proven (Test #143 failed)", () => {
    // Two descending swing highs (120, then 110), then a close back
    // above the line: the exact shape that used to print BUY once
    // the regime was on and the catalyst guard lifted.
    const closes = [
      ...Array.from({ length: 21 }, (_, i) => 100 + i),
      ...Array.from({ length: 15 }, (_, i) => 119 - (19 / 14) * i),
      ...Array.from({ length: 15 }, (_, i) => 101 + (9 / 14) * i),
      ...Array.from({ length: 10 }, (_, i) => 109 - i),
      ...Array.from({ length: 19 }, (_, i) => 101 + (15 / 18) * i),
    ];
    const bars = closes.map((close, i) => {
      const d = new Date(Date.UTC(2026, 9, 1 + i));
      return {
        date: d.toISOString().slice(0, 10),
        open: close, high: close + 0.5, low: close - 0.5, close, volume: 1,
      };
    }) as never[];
    const snap = { ticker: "MU", price: 116, changePercent: 0, swingHigh20: null, swingLow20: null, ema21: null } as never;
    const base = {
      deskGrades: { MU: "A+" },
      byTicker: new Map([["MU", snap]]),
      pointsByTicker: new Map([["MU", bars]]),
      regimeOn: true,
      guard: { active: false, eventActive: false },
      now: new Date("2026-12-29T22:00:00Z"),
    };
    const out = buildBuyCandidates(base);
    expect(out).toHaveLength(1);
    expect(out[0]?.confirmed).toBe(true);
    expect(out[0]?.state).toBe("waiting");
    expect(out[0]?.blockers[0]).toBe(NOT_PROVEN_BLOCKER);
    expect(buyPillText(out[0]!.state, out[0]!.blockers)).toBe("WAIT · Not proven");
    // Mechanics stay covered for the day a passed gate re-enables it.
    const proven = buildBuyCandidates({ ...base, buySignalOff: false });
    expect(proven[0]?.state).toBe("buy");
    expect(proven[0]?.blockers).toEqual([]);
  });
});

describe("branch + backtest gate (2026-12-29)", () => {
  const base = {
    id: 1,
    title: "Trim on confirmed close",
    branch: "claude/confirmed-close-trim",
    author: "Claude" as const,
    kind: "signal" as const,
    activatesSignal: false,
    hypothesis: "Confirmed support break predicts further downside",
    baseline: "Hold — do nothing",
    metric: "20-session return after costs",
    requiredEdgePp: 0.5,
    sample: "416 unseen S&P names, frozen closes",
    minSample: 200,
    killCriteria: "Edge below bar or unseen repeat fails",
    registeredAt: "2026-12-29T20:00:00.000Z",
    result: null,
    approvedAt: null,
    mergedAt: null,
    mergeCommit: null,
  };
  const result = {
    candidatePct: 2.0,
    baselinePct: 1.0,
    unseenCandidatePct: 1.4,
    unseenBaselinePct: 1.0,
    costsIncluded: true,
    frozenData: true,
    sampleSize: 416,
    tStat: 2.4,
    testsPass: true,
    parityPass: true,
    secretScanPass: true,
    note: "test report",
    runAt: "2026-12-29T21:00:00.000Z",
  };

  test("registered proposal is on branch, not live, cannot approve", () => {
    const v = evaluateChangeGate(base);
    expect(v.status).toBe("registered");
    expect(v.canApprove).toBe(false);
    expect(v.canMerge).toBe(false);
  });

  test("losing to holding fails the gate (test #142 shape)", () => {
    const v = evaluateChangeGate({
      ...base,
      result: { ...result, candidatePct: -1.12, baselinePct: 0, unseenCandidatePct: -1.12, unseenBaselinePct: 0 },
    });
    expect(v.status).toBe("failed");
    expect(v.edgePp).toBeCloseTo(-1.12);
    expect(v.canApprove).toBe(false);
  });

  test("beating the bar without unseen repeat or costs still fails", () => {
    expect(
      evaluateChangeGate({ ...base, result: { ...result, unseenCandidatePct: null, unseenBaselinePct: null } }).status,
    ).toBe("failed");
    expect(evaluateChangeGate({ ...base, result: { ...result, costsIncluded: false } }).status).toBe("failed");
    expect(evaluateChangeGate({ ...base, result: { ...result, sampleSize: 50 } }).status).toBe("failed");
    expect(evaluateChangeGate({ ...base, result: { ...result, parityPass: false } }).status).toBe("failed");
  });

  test("an edge that could be luck fails, and so does one with no t value", () => {
    expect(evaluateChangeGate({ ...base, result: { ...result, tStat: 1.3 } }).status).toBe("failed");
    expect(evaluateChangeGate({ ...base, result: { ...result, tStat: null } }).status).toBe("failed");
    // A result stored before the field existed still parses, and fails.
    const { tStat: _t, ...old } = result;
    const stored = changeProposalSchema.parse({ ...base, result: old });
    expect(stored.result?.tStat).toBeNull();
    expect(evaluateChangeGate(stored).status).toBe("failed");
    // Repairs are judged on correctness, so they need none.
    expect(evaluateChangeGate({ ...base, kind: "repair", requiredEdgePp: 0, result: { ...result, tStat: null } }).status).toBe("passed");
  });

  test("Best Buys has one switch", () => {
    expect(BUY_SIGNAL_OFF_UNTIL_PROVEN).toBe(!BEST_BUYS_ENABLED);
  });

  test("proper pass waits for Ani, then approval clears merge", () => {
    const passed = evaluateChangeGate({ ...base, result });
    expect(passed.status).toBe("passed");
    expect(passed.canApprove).toBe(true);
    expect(passed.canMerge).toBe(false);
    const approved = evaluateChangeGate({ ...base, result, approvedAt: "2026-12-29T22:00:00.000Z" });
    expect(approved.status).toBe("approved");
    expect(approved.canMerge).toBe(true);
    const merged = evaluateChangeGate({
      ...base, result, approvedAt: "2026-12-29T22:00:00.000Z",
      mergedAt: "2026-12-29T23:00:00.000Z", mergeCommit: "abc1234",
    });
    expect(merged.status).toBe("merged");
  });

  test("repair judged on checks; activating repair becomes a signal", () => {
    const repair = { ...base, kind: "repair" as const, requiredEdgePp: 0 };
    expect(evaluateChangeGate({ ...repair, result }).status).toBe("passed");
    expect(evaluateChangeGate({ ...repair, result: { ...result, testsPass: false } }).status).toBe("failed");
    const activating = evaluateChangeGate({
      ...repair, activatesSignal: true, requiredEdgePp: 0.5,
      result: { ...result, candidatePct: 0.2, baselinePct: 1.0 },
    });
    expect(activating.effectiveKind).toBe("signal");
    expect(activating.status).toBe("failed");
  });
});

describe("8913e313 sync: guard window, seeds, D5/D6 (2026-12-29)", () => {
  test("chip-law guard arms Dec 24, 2026 through Jan 4, 2027 (NYSE sessions)", () => {
    expect(guardArmedWindow("2027-01-01", "2027-01-01")).toEqual({ start: "2026-12-24", end: "2027-01-04" });
    expect(guardWindowArmed("2027-01-01", "2027-01-01", new Date("2026-12-29T21:00:00Z"))).toBe(true);
    expect(guardWindowArmed("2027-01-01", "2027-01-01", new Date("2026-12-23T21:00:00Z"))).toBe(false);
    expect(guardWindowArmed("2027-01-01", "2027-01-01", new Date("2027-01-05T21:00:00Z"))).toBe(false);
  });

  test("guard seed comes from guard-events.json; missing seeds keyed date+label+scope", () => {
    const chip = MAJOR_EVENT_SEEDS.find((m) => m.eventDate === "2027-01-01");
    expect(chip?.scope).toBe("all");
    expect(chip?.label).toContain("Chip law");
    // A same-date context row does not hide the guard seed.
    const existing = [{ eventDate: "2027-01-01", endDate: null, label: "Fed rate decision", scope: "context" }];
    expect(missingMajorEventSeeds(existing).some((m) => m.scope === "all")).toBe(true);
    expect(missingMajorEventSeeds(MAJOR_EVENT_SEEDS)).toEqual([]);
  });

  test("D6: missing destination quote/zones reads WAIT with reason, never a move", () => {
    const gate = destinationGate("MU", undefined, null, "2026-12-29");
    expect(gate.extended).toBe(true);
    expect(gate.missing).toBe(true);
    expect(gate.reason).toContain("no current price");
  });

  test("D5: cash-arm source with strength trim queues HOLD, never TRIM/WATCH", () => {
    const dec29 = new Date("2026-12-29T21:00:00Z");
    const cashRisk = { asOf: "2026-12-28", leader: "Memory", gateOn: true, transfers: [{ source: "IREN", dest: "CASH", pct: 15 }] };
    const rows = buildActionQueue({
      decisionStrips: { IREN: { classification: "TRIM_INTO_STRENGTH" } as never },
      riskDoc: cashRisk as never,
      vwap: { date: "2026-12-29", fireTimes: ["09:36"] },
      destinationFires: [], verifiedEarnings: new Map(), held: new Set(["IREN"]),
      positionDetails: new Map(), zonesFile: null, now: dec29,
    } as never);
    expect(rows.map((r) => r.verb)).toEqual(["HOLD"]);
  });

  test("#146 equal-risk size: the tested swing, one base, leveraged fund inside its stock", () => {
    // 60-session standard deviation of daily log returns, completed closes only.
    const day = (k: number) => new Date(Date.UTC(2026, 6, 1) + k * 864e5).toISOString().slice(0, 10);
    const bars = Array.from({ length: 90 }, (_, k) => ({ date: day(k), close: 100 * Math.exp(k % 2 ? 0.03 : 0) }));
    const late = new Date("2026-12-29T22:00:00Z");
    expect(dailySwing(bars, late)!).toBeCloseTo(0.03 * Math.sqrt(60 / 59), 6);
    expect(dailySwing(bars.slice(0, 50), late)).toBeNull();
    expect(dailySwing([...bars, { date: "2099-01-01", close: 1 }], late)).toBeCloseTo(dailySwing(bars, late)!, 9);

    const holdings = JSON.stringify({ position_details: {
      AAA: { kind: "shares", shares: 100 }, IREN: { kind: "shares", shares: 100 }, IRE: { kind: "shares", shares: 100 },
      CCC: { kind: "short_puts", contracts: 1 },
    }});
    const closes = new Map([["AAA", 20], ["IREN", 20], ["IRE", 10], ["CCC", 10]]);
    const h = buildPositionHeaders(holdings, closes, new Map([["AAA", 0.02], ["IREN", 0.06]]));
    expect(h.AAA!.equalRiskPct).toBeCloseTo(75, 6);
    expect(h.IREN!.equalRiskPct).toBeCloseTo(25, 6);
    // Now: AAA 2,000 of 6,000; IREN 2,000 plus IRE 1,000 at 2x.
    expect(h.AAA!.equalRiskNowPct).toBeCloseTo(100 / 3, 6);
    expect(h.IREN!.equalRiskNowPct).toBeCloseTo(200 / 3, 6);
    expect(h.IRE!.equalRiskPct).toBeNull();
    expect(h.CCC!.equalRiskPct).toBeNull();
    // One stock without a swing would skew the rest: show nothing.
    expect(buildPositionHeaders(holdings, closes, new Map([["AAA", 0.02]])).AAA!.equalRiskPct).toBeNull();
  });
});

describe("market holidays (2026-12-30)", () => {
  const at = (iso: string) => extSessionOf(new Date(iso));
  test("New Year's Day is closed all day, and no overnight session runs into it", () => {
    expect(at("2027-01-01T01:30:00Z")).toBe("closed"); // Thu Dec 31, 20:30 ET
    expect(at("2027-01-01T13:00:00Z")).toBe("closed"); // Fri 08:00
    expect(at("2027-01-01T15:00:00Z")).toBe("closed"); // Fri 10:00
    expect(at("2027-01-01T22:00:00Z")).toBe("closed"); // Fri 17:00
    expect(at("2027-01-04T01:30:00Z")).toBe("overnight"); // Sun 20:30, Monday trades
    expect(at("2027-01-19T01:30:00Z")).toBe("overnight"); // holiday Monday 20:30, Tuesday trades
  });
  test("ordinary days are unchanged", () => {
    expect(at("2026-12-30T07:00:00Z")).toBe("overnight");
    expect(at("2026-12-30T13:00:00Z")).toBe("pre");
    expect(at("2026-12-30T19:00:00Z")).toBe("regular");
    expect(at("2026-12-30T22:00:00Z")).toBe("post");
    expect(at("2026-12-31T01:30:00Z")).toBe("overnight");
    expect(at("2026-12-19T01:30:00Z")).toBe("closed"); // Friday night
    expect(at("2026-12-19T17:00:00Z")).toBe("closed"); // Saturday
  });
  test("trading days skip the holiday", () => {
    const now = new Date("2026-12-30T19:00:00Z");
    expect(tradingDaysUntil("2026-12-31", now)).toBe(1);
    expect(tradingDaysUntil("2027-01-01", now)).toBe(1); // one session left before it
    expect(tradingDaysUntil("2027-01-04", now)).toBe(2);
    expect(tradingDaysUntil("2027-01-13", now)).toBe(9); // read 10 before
    expect(tradingDaysUntil("2026-12-24", now)).toBe(-3); // Dec 29, 28 and 24
  });
  test("the session before Monday is Thursday when Friday is a holiday", () => {
    const bar = (date: string, close: number) => ({ date, open: close, high: close, low: close, close, volume: 1 }) as never;
    const points = [bar("2026-12-30", 100), bar("2026-12-31", 103)];
    const bases = dailySeriesBases(points, 103, new Date("2027-01-04T07:00:00Z"));
    expect(bases).toEqual({ changeBase: 100, lastCompletedClose: 103 });
    expect(nextNyseSession("2026-12-31")).toBe("2027-01-04");
  });
});

test("axis labels print the tick's own value (212.50 read 213)", () => {
  expect(niceTicks([205, 219]).map(axisLabel)).toEqual(["205", "207.5", "210", "212.5", "215", "217.5"]);
  expect(axisLabel(12.25)).toBe("12.25");
});
