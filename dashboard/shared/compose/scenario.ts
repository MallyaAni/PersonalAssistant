// Scenario simulation schema, shared verbatim.
import { z } from "zod";
import { extSessionOf, fmtMonDay, todayET } from "./time";
import type { ScenarioCallInfo } from "./queue";
import type { DecisionStrip } from "./decision";


// Ani's proximity rule (trim_context.py PROXIMITY_ATR): price within
// this many ATRs above an unbroken support = selling into support.
export const scenarioSimSchema = z.object({
  beta: z.number(),
  // The regular close the name last closed at (zones file's verified
  // lastClose, else the snapshot price) — kept as the record of the
  // close even when the paths anchor elsewhere.
  close: z.number(),
  // The displayed price the paths are computed FROM (2026-12-10
  // re-anchor): the decision strip's own price — the overnight
  // trade while the strip is showing the overnight price, the
  // regular close when the strip shows the close, and likewise the
  // live / pre-market / after-hours print when the strip shows one
  // of those. Paths = anchor × (1 + beta × QQQ move).
  anchor: z.number(),
  // The anchor's basis, stamped on the simulation so it never
  // looks live when it is stale: "overnight" (the strip's overnight
  // print), "close" (the last regular close), or the live session
  // the strip is showing. basisLabel is the exact stamp text the
  // client renders — "as of overnight" / "as of close Dec 9" /
  // "as of live price" / "as of pre-market" / "as of after-hours".
  // basisDate is the close's own date (YYYY-MM-DD, the zones
  // payload's asOf) when basis is "close", else null.
  basis: z.enum(["overnight", "close", "live", "pre-market", "after-hours"]),
  basisLabel: z.string(),
  basisDate: z.string().nullable(),
  paths: z.array(z.object({ qqqMove: z.number(), price: z.number() })),
  // Call tokens from the logged scenario call — present only when
  // the log carries a call for this name (today: IREN only).
  driver: z.string().nullable(),
  overridePrices: z.array(z.number()).nullable(),
  checkpointLevel: z.number().nullable(),
});
export type ScenarioSim = z.infer<typeof scenarioSimSchema>;


// Scenario simulation composition (one code path): beta paths for a
// current Individual-account share holding (>1 share), anchored on
// the decision strip's displayed price/session, with logged-call
// tokens only while the FOMC they were written for is still ahead.
export function buildScenarioSim(args: {
  ticker: string;
  kind: string | null;
  individualShares: number;
  beta: number | null;
  close: number | null;
  zonesAsOf: string | null;
  decisionStrip: DecisionStrip | null;
  snap: { price: number | null; extPrice: number | null; extSession: string | null };
  call: ScenarioCallInfo | null;
  majorRows: { label: string; eventDate: string }[];
  now?: Date;
}): ScenarioSim | null {
  const now = args.now ?? new Date();
  const close = args.close;
  let anchor: number | null = null;
  let basis: ScenarioSim["basis"] = "close";
  let basisDate: string | null = args.zonesAsOf;
  let basisLabel = basisDate ? `from the ${fmtMonDay(basisDate)} close` : "from the last close";
  const decisionStrip = args.decisionStrip;
  if (decisionStrip) {
    if (decisionStrip.priceSession === "Overnight") {
      anchor = decisionStrip.price; basis = "overnight"; basisDate = null; basisLabel = "from the overnight price";
    } else if (decisionStrip.priceSession === "Close") {
      anchor = close; basis = "close"; basisDate = args.zonesAsOf;
      basisLabel = basisDate ? `from the ${fmtMonDay(basisDate)} close` : "from the last close";
    } else if (decisionStrip.priceSession === "Live") {
      anchor = decisionStrip.price; basis = "live"; basisDate = null; basisLabel = "from the live price";
    } else if (decisionStrip.priceSession === "Pre-market") {
      anchor = decisionStrip.price; basis = "pre-market"; basisDate = null; basisLabel = "from the pre-market price";
    } else {
      anchor = decisionStrip.price; basis = "after-hours"; basisDate = null; basisLabel = "from the after-hours price";
    }
  } else {
    const session = extSessionOf(now);
    const snap = args.snap;
    if (session === "overnight" && snap.extPrice != null && snap.extSession === "Overnight") {
      anchor = snap.extPrice; basis = "overnight"; basisDate = null; basisLabel = "from the overnight price";
    } else if (session === "pre" && snap.extPrice != null && snap.extSession === "Pre-market") {
      anchor = snap.extPrice; basis = "pre-market"; basisDate = null; basisLabel = "from the pre-market price";
    } else if (session === "post" && snap.extPrice != null && snap.extSession === "After-hours") {
      anchor = snap.extPrice; basis = "after-hours"; basisDate = null; basisLabel = "from the after-hours price";
    } else if (session === "regular" && snap.price != null) {
      anchor = snap.price; basis = "live"; basisDate = null; basisLabel = "from the live price";
    } else {
      anchor = close;
    }
  }
  if (!(args.kind === "shares" && args.individualShares > 1 && args.beta != null && close != null && close > 0 && anchor != null && anchor > 0)) return null;
  const beta = args.beta;
  const call = args.call;
  const logged = call != null && call.tickers.has(args.ticker);
  let tokensLive = logged;
  const callAsOf = call?.asOf ?? null;
  if (logged && callAsOf) {
    const refFomc = args.majorRows.filter((m) => m.label.startsWith("Fed rate decision") && m.eventDate >= callAsOf).map((m) => m.eventDate).sort()[0] ?? null;
    tokensLive = refFomc != null && refFomc > todayET(now);
  }
  return {
    beta, close, anchor, basis, basisLabel, basisDate,
    paths: [-2, -1, -0.5, 0.5, 1, 2, 3].map((m) => ({ qqqMove: m, price: Math.round(anchor * (1 + (beta * m) / 100) * 100) / 100 })),
    driver: tokensLive ? "If QQQ moves" : null,
    overridePrices: tokensLive && call?.overridePrices ? [call.overridePrices[0], call.overridePrices[1]] : null,
    checkpointLevel: tokensLive ? (call?.checkpointLevel ?? null) : null,
  };
}
