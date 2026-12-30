// D3 (2026-12-29 review): expired arms resurrect after a source
// refresh. loadSnapshot must recompose after every load (first and
// forced), so the stored snapshot's stale pill/queue never serve.
// Run: bun test desk/src/desk-api.test.ts (from dashboard/)
import { afterEach, describe, expect, setSystemTime, test } from "bun:test";
import { liveExtPrint, snapshotSchema } from "../../shared/compose";

// A published snapshot whose stored dashboard still carries an arm
// from 2020 ("Move 15% to MU" + TRIM row). Recomposition must
// expire it: pill Wait, queue empty — on first load and after a
// forced source refresh alike.
const snapshot = {
  schemaVersion: 3,
  generated_at: "2020-01-02T21:00:00Z",
  dashboard: {
    snapshots: [],
    desk: null,
    strategyTrack: null,
    today: { deskChanges: [], ruleChanges: [], regimeLine: null, positionLine: null, positionShares: null },
    statusPill: { kind: "transfer", label: "Move 15% to MU", stale: false, asOf: "2020-01-02" },
    actionQueue: [{ kind: "transfer", verb: "TRIM", ticker: "IREN", detail: "→ MU 15%" }],
  },
  detailInputs: {},
  composeInputs: {
    heldTickers: [],
    zonesGeneratedAt: null,
    zonesEntries: {},
    riskDoc: {
      asOf: "2020-01-02", leader: null, gateOn: true,
      transfers: [{ source: "IREN", dest: "MU", pct: 15 }],
    },
    transfers: {},
    vwapState: null,
    destinationFires: [],
    verifiedEarnings: [],
    verifiedFull: [],
    macroCal: { fomc: [], cpi: [], jobs: [], ppi: [] },
    positionDetails: [],
    rotationPositions: [],
    cash: null,
    majorRows: [],
    earnRows: [],
    nameBlocks: {},
    scenarioCall: null,
    individualShares: {},
    buyPoints: {},
    regimeOn: false,
  },
};

describe("desk snapshot load recomposes (D3)", () => {
  test("pill stays Wait on first load and after source refresh", async () => {
    const g = globalThis as Record<string, unknown>;
    g.location = { hash: "#desk", pathname: "/" };
    g.fetch = async () => ({ ok: true, json: async () => structuredClone(snapshot) });
    const { deskApi } = await import("./desk-api");
    const first = await deskApi.getDashboard({} as never);
    expect(first.statusPill.label).toBe("Wait — no action");
    expect(first.actionQueue).toEqual([]);
    await deskApi.refreshSources({} as never);
    const afterRefresh = await deskApi.getDashboard({} as never);
    expect(afterRefresh.statusPill.label).toBe("Wait — no action");
    expect(afterRefresh.actionQueue).toEqual([]);
  });
});

// 2026-12-30: outside regular hours the desk kept the price from its last
// publish. A live poll now follows the dashboard's rules: `price` is the
// close, the extended print sits on its own line, measured from that close.
describe("desk live prices outside regular hours", () => {
  afterEach(() => setSystemTime());
  async function poll(nowIso: string, row: Record<string, unknown>, quote: Record<string, unknown>) {
    setSystemTime(new Date(nowIso));
    const g = globalThis as Record<string, unknown>;
    g.location = { hash: "#desk", pathname: "/" };
    const snap = structuredClone(snapshot) as Record<string, any>;
    const blank = Object.fromEntries(Object.keys(snapshotSchema.shape).map((k) => [k, null]));
    snap.dashboard.snapshots = [{ ...blank, ticker: "NVDA", name: "NVDA", tier: 1, evHistSeries: [], ...row }];
    g.fetch = async (url: string) => ({
      ok: true,
      json: async () =>
        String(url).includes("/api/live") ? { generated_at: nowIso, quotes: { NVDA: { ticker: "NVDA", name: "NVIDIA", ...quote } } } : structuredClone(snap),
    });
    const { deskApi } = await import("./desk-api");
    await deskApi.refreshSources({} as never);
    await deskApi.refreshPrices({} as never);
    return (await deskApi.getDashboard({} as never)).snapshots[0]!;
  }
  const morning = { price: 50, change: 1, changePercent: 2.04, prevClose: 50, extPrice: 51, extChangePercent: 2, extSession: "Pre-market", extAsOf: "2026-12-30T14:20:00Z" };

  test("after the close: today's close, and the after-hours print beside it", async () => {
    const r = await poll("2026-12-30T22:30:00Z", morning, { price: 55, regular_price: 54, prev_close: 50, quote_time: "2026-12-30T22:29:00Z" });
    expect([r.price, r.change, r.changePercent]).toEqual([54, 4, 8]);
    expect([r.extPrice, r.extSession, r.extChangePercent, r.prevClose]).toEqual([55, "After-hours", 1.85, 54]);
  });

  test("before the open: the last close keeps its own day change", async () => {
    const evening = { price: 54, change: 4, changePercent: 8, prevClose: 54, extPrice: 55, extChangePercent: 1.85, extSession: "After-hours", extAsOf: "2026-12-30T22:29:00Z" };
    const r = await poll("2026-12-31T13:00:00Z", evening, { price: 56, regular_price: 54, prev_close: 54, quote_time: "2026-12-31T12:59:00Z" });
    expect([r.price, r.change, r.changePercent]).toEqual([54, 4, 8]);
    expect([r.extPrice, r.extSession, r.prevClose]).toEqual([56, "Pre-market", 54]);
  });

  test("market open: the live price, and no extended line left over", async () => {
    const r = await poll("2026-12-30T15:00:00Z", morning, { price: 52, regular_price: 52, prev_close: 50, quote_time: "2026-12-30T14:59:00Z" });
    expect([r.price, r.change, r.changePercent, r.prevClose]).toEqual([52, 2, 4, 50]);
    expect([r.extPrice, r.extSession]).toEqual([null, null]);
  });

  test("weekend: Friday's close, not its last after-hours print", async () => {
    const r = await poll("2026-12-19T17:00:00Z", morning, { price: 55, regular_price: 54, prev_close: 50, quote_time: "2026-12-19T00:59:00Z" });
    expect([r.price, r.changePercent, r.extPrice]).toEqual([54, 8, null]);
  });

  test("a print published in an earlier day's session is never live", () => {
    const row = { extPrice: 51, extSession: "Pre-market", extAsOf: "2026-12-30T14:20:00Z" };
    expect(liveExtPrint(row, new Date("2026-12-30T14:25:00Z"))?.price).toBe(51);
    expect(liveExtPrint(row, new Date("2026-12-31T13:00:00Z"))).toBeNull();
  });
});
