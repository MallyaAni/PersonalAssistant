// D3 (2026-12-29 review): expired arms resurrect after a source
// refresh. loadSnapshot must recompose after every load (first and
// forced), so the stored snapshot's stale pill/queue never serve.
// Run: bun test desk/src/desk-api.test.ts (from dashboard/)
import { describe, expect, test } from "bun:test";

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
