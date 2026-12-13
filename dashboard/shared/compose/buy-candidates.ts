// Buy-candidate schema, shared verbatim.
import { z } from "zod";
import type { Bar, Snapshot } from "./snapshot";
import { calculatedLevels } from "./actionable";
import { fmt } from "./technicals";
import { computeZonesTrendlines, trendlineValueAtDate } from "./zones-compute";


// Buy candidates for the board's action list (Ani's rule, 2026-11-13):
// ONLY Desk A / A+ names may be presented as buy candidates — names
// graded below A never appear here (they stay watch/avoid context in
// the grades section). Each candidate carries its price-structure
// trigger — the name's descending trendline (the live system's entry
// method) or, when no trendline is active, its calculated pivot —
// evaluated from the name's own stored daily bars with the same
// zones/trendlines computation the chart uses. `confirmed` means the
// trigger has confirmed ON A CLOSE (a daily close above the line /
// pivot). A candidate reads state "buy" only when its trigger is
// confirmed, the #72 regime is RISK-ON and the catalyst guard is
// off; otherwise it is "waiting" and `blockers` names exactly what
// it is waiting on, terse. Blockers are ONLY those three — an
// unconfirmed trigger, regime off, guard on. Earnings are context
// only and NEVER block or fail a Buy (Ani's rule, 2026-11-11): a
// candidate's own earnings date appears in the earnings strip and
// the detail view, never in this list.
// Ranked: buys first, then confirmed-but-blocked, then by distance to
// the trigger (closest first). IREN / QQQ are excluded: they get
// their own dedicated rows in the action panel. Other held names
// (SNDK) stay listed — the row is the "add more?" surface for them.
// The dashboard grades nothing and invents no
// trigger: a name with no snapshot or no computable trigger is
// simply not listed.
export const buyCandidateSchema = z.object({
  ticker: z.string(),
  grade: z.string(),
  price: z.number(),
  changePercent: z.number().nullable(),
  triggerLabel: z.string(),
  triggerPrice: z.number(),
  distPct: z.number(),
  // Ranking distance from the last CLOSE (2026-12-13): live-price
  // distPct reranked BEST BUYS intraday; rank keys must be stable
  // between closes. Display distPct stays live.
  rankDistPct: z.number(),
  confirmed: z.boolean(),
  // Confirmed on a past close but the LIVE price has since fallen
  // back under the trigger (SNDK: Thu close confirmed over its pivot,
  // Fri pre-market price 3.4% under it). The confirmation stands —
  // closes decide — but a trader needs the tension on the row, not a
  // bare "confirmed ✓" over a price that is under the level.
  belowTrigger: z.boolean(),
  state: z.enum(["buy", "waiting"]),
  blockers: z.array(z.string()),
});


export type BuyCandidate = z.infer<typeof buyCandidateSchema>;

// Buy-candidate composition (one code path): Desk A/A+ only, trigger
// from the name's descending trendline or calculated pivot over its
// own bars, blockers exactly as the artifact composes them.
export function buildBuyCandidates(args: {
  deskGrades: Record<string, string> | null;
  byTicker: Map<string, Snapshot>;
  pointsByTicker: Map<string, Bar[]>;
  regimeOn: boolean;
  guard: { active: boolean; eventActive: boolean };
}): BuyCandidate[] {
  const panelRowTickers = new Set(["IREN", "QQQ"]);
  const aNames = args.deskGrades
    ? Object.entries(args.deskGrades)
        .filter(([, g]) => g === "A" || g === "A+")
        .map(([ticker, grade]) => ({ ticker, grade }))
        .filter((c) => !panelRowTickers.has(c.ticker))
    : [];
  const out: BuyCandidate[] = [];
  for (const c of aNames) {
    const snap = args.byTicker.get(c.ticker);
    if (!snap || snap.price == null) continue;
    const points = args.pointsByTicker.get(c.ticker) ?? [];
    if (points.length === 0) continue;
    const zt = computeZonesTrendlines(points);
    const lastBar = points[points.length - 1]!;
    const lastClose = lastBar.close ?? snap.price;
    let triggerLabel: string | null = null;
    let triggerPrice: number | null = null;
    let confirmed = false;
    const desc = zt?.trendlines.descending ?? null;
    if (desc && zt) {
      triggerLabel = "Trendline";
      triggerPrice = Math.round(trendlineValueAtDate(desc, zt.asOf) * 100) / 100;
      confirmed = desc.broken;
    } else {
      const pivot = calculatedLevels(snap, points).find((l) => l.kind === "pivot")?.price ?? null;
      if (pivot != null) {
        triggerLabel = "Pivot";
        triggerPrice = pivot;
        confirmed = lastClose >= pivot;
      }
    }
    if (triggerLabel == null || triggerPrice == null) continue;
    const blockers: string[] = [];
    if (!confirmed) blockers.push(`needs close >$${fmt(triggerPrice)}`);
    if (!args.regimeOn) blockers.push("#72 regime off");
    if (args.guard.eventActive) blockers.push("catalyst guard on");
    else if (args.guard.active) blockers.push("STRONG downgraded — QQQ/vol");
    out.push({
      ticker: c.ticker, grade: c.grade, price: snap.price, changePercent: snap.changePercent,
      triggerLabel, triggerPrice,
      distPct: Math.round(((triggerPrice - snap.price) / snap.price) * 1000) / 10,
      rankDistPct: Math.round(((triggerPrice - lastClose) / lastClose) * 1000) / 10,
      confirmed, belowTrigger: confirmed && snap.price < triggerPrice,
      state: blockers.length === 0 ? "buy" : "waiting", blockers,
    });
  }
  return out.sort(
    (a, b) =>
      (a.state === "buy" ? 0 : 1) - (b.state === "buy" ? 0 : 1) ||
      (a.confirmed ? 0 : 1) - (b.confirmed ? 0 : 1) ||
      a.rankDistPct - b.rankDistPct || a.ticker.localeCompare(b.ticker),
  );
}

// Best-buys ranking (Ani, 2026-12-13): rotation candidates ordered by
// importance — (1) grade, A+ before A; (2) conviction, highest first
// (a name with no conviction on record ranks after every scored name
// at the same grade — never invented); (3) distance to trigger,
// closest first by |distPct| (a confirmed name far above its trigger
// is not "close"); (4) catalyst proximity, soonest earnings first
// (no dated catalyst ranks last); ticker A-Z breaks exact ties so
// the order is stable across serves. Display order only: candidate
// eligibility, state, blockers, grades and triggers are untouched.
export function rankBuyCandidates(
  candidates: BuyCandidate[],
  convictionByTicker: Map<string, number>,
  catalystDaysByTicker: Map<string, number>,
): BuyCandidate[] {
  const gradeRank = (g: string) => (g === "A+" ? 0 : g === "A" ? 1 : 2);
  return [...candidates].sort(
    (a, b) =>
      gradeRank(a.grade) - gradeRank(b.grade) ||
      (convictionByTicker.get(b.ticker) ?? -Infinity) - (convictionByTicker.get(a.ticker) ?? -Infinity) ||
      Math.abs(a.rankDistPct) - Math.abs(b.rankDistPct) ||
      (catalystDaysByTicker.get(a.ticker) ?? Infinity) - (catalystDaysByTicker.get(b.ticker) ?? Infinity) ||
      a.ticker.localeCompare(b.ticker),
  );
}
