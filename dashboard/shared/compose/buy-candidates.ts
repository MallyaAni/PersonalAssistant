// Buy-candidate schema, shared verbatim.
import { z } from "zod";
import type { Bar, Snapshot } from "./snapshot";
import { fmt } from "./technicals";
import { computeZonesTrendlines, trendlineValueAtDate } from "./zones-compute";
import { lastCompletedSessionDate } from "./time";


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

// Best Buys BUY is OFF (Dec 29, 2026): Test #143 FAIL — A/A+ vs
// B/C spread -0.05pp outside memory, split-corrected; Tests
// #54/#128: A/A+ breakout win rate 32% vs B/C 52%. The list stays
// as information (grades + closed-above line), but no row may read
// BUY: every row is waiting with a "Not proven" blocker, pill
// "WAIT · Not proven". Re-enable only on a pre-registered pass.
export const BEST_BUYS_ENABLED = false;

// Buy-candidate composition (one code path): Desk A/A+ only, trigger
// from the name's descending trendline or calculated pivot over its
// own bars, blockers exactly as the artifact composes them.
export function buildBuyCandidates(args: {
  deskGrades: Record<string, string> | null;
  byTicker: Map<string, Snapshot>;
  pointsByTicker: Map<string, Bar[]>;
  regimeOn: boolean;
  guard: { active: boolean; eventActive: boolean };
  now?: Date;
}): BuyCandidate[] {
  // D1 (2026-12-29 review): an unfinished bar is not a close. Drop
  // every bar after the last completed session before computing the
  // trigger, so an intraday print above the line reads "needs a
  // close above", never confirmed.
  const completedCutoff = lastCompletedSessionDate(args.now ?? new Date());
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
    const points = (args.pointsByTicker.get(c.ticker) ?? []).filter((p) => p.date <= completedCutoff);
    if (points.length === 0) continue;
    const zt = computeZonesTrendlines(points);
    const lastBar = points[points.length - 1]!;
    const lastClose = lastBar.close ?? snap.price;
    let triggerLabel: string | null = null;
    let triggerPrice: number | null = null;
    let confirmed = false;
    const desc = zt?.trendlines.descending ?? null;
    if (desc && zt) {
      triggerLabel = "Buy line";
      triggerPrice = Math.round(trendlineValueAtDate(desc, zt.asOf) * 100) / 100;
      // D2: a breakout that has since failed (latest completed close
      // back under today's line) is not confirmed, however long ago
      // a close first crossed it.
      confirmed = desc.broken && lastClose > triggerPrice;
    }
    // No descending trendline = no real trigger (Dec 29, 2026):
    // the old pivot fallback was the name's own day average, so
    // "close above it" was a coin flip (~49% on random prices)
    // yet could read BUY. No invented trigger: not listed.
    if (triggerLabel == null || triggerPrice == null) continue;
    const blockers: string[] = [];
    if (!BEST_BUYS_ENABLED) blockers.push("Not proven — Best Buys off until a registered test passes");
    if (!confirmed) blockers.push(`Wait — buy only if it closes above $${fmt(triggerPrice)}`);
    if (!args.regimeOn) blockers.push("Market weak — rotation paused");
    if (args.guard.eventActive) blockers.push("Big event soon — wait to buy");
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

// Upgrade dates for the freshness ranking: per candidate, the date
// of the recorded last grade change INTO its current grade, but only
// when that change was an upgrade (from a lower grade). This is the
// same last-change record the ticker detail shows (frozen tracker /
// history, legacy annotations included) — never an invented date. A
// name whose current grade began with a downgrade, or with no
// recorded change at all (grade already in place when tracking
// began), has no upgrade date and ranks after every dated name.
const GRADE_ORDER: Record<string, number> = { "A+": 0, A: 1, B: 2, C: 3 };
export function lastUpgradeDates(
  candidates: BuyCandidate[],
  lastChanges: Record<string, { from: string; to: string; date: string }> | null | undefined,
): Map<string, string> {
  const out = new Map<string, string>();
  if (!lastChanges) return out;
  for (const c of candidates) {
    const change = lastChanges[c.ticker];
    if (!change || change.to !== c.grade) continue;
    const from = GRADE_ORDER[change.from];
    const to = GRADE_ORDER[change.to];
    if (from == null || to == null || from <= to) continue;
    out.set(c.ticker, change.date);
  }
  return out;
}

// Best-buys ranking (Ani, 2026-12-25: "ranked in order of
// freshness? like the newest upgrades on top" — chosen over the
// 2026-12-13 importance order): newest upgrades first — (1) upgrade
// date into the current grade, newest first (undated names after
// every dated name, never invented); then the old importance keys
// as tie-breakers — (2) grade, A+ before A; (3) conviction, highest
// first (a name with no conviction on record ranks after every
// scored name at the same grade — never invented); (4) distance to
// trigger, closest first by |rankDistPct| (close-based, stable
// between closes; a confirmed name far above its trigger is not
// "close"); (5) catalyst proximity, soonest earnings first (no
// dated catalyst ranks last); ticker A-Z breaks exact ties so the
// order is stable across serves. Display order only: candidate
// eligibility, state, blockers, grades and triggers are untouched.
export function rankBuyCandidates(
  candidates: BuyCandidate[],
  convictionByTicker: Map<string, number>,
  catalystDaysByTicker: Map<string, number>,
  upgradeDateByTicker: Map<string, string>,
): BuyCandidate[] {
  const gradeRank = (g: string) => (g === "A+" ? 0 : g === "A" ? 1 : 2);
  return [...candidates].sort((a, b) => {
    const ua = upgradeDateByTicker.get(a.ticker);
    const ub = upgradeDateByTicker.get(b.ticker);
    if (ua !== ub) {
      if (ua == null) return 1;
      if (ub == null) return -1;
      return ub.localeCompare(ua);
    }
    return (
      gradeRank(a.grade) - gradeRank(b.grade) ||
      (convictionByTicker.get(b.ticker) ?? -Infinity) - (convictionByTicker.get(a.ticker) ?? -Infinity) ||
      Math.abs(a.rankDistPct) - Math.abs(b.rankDistPct) ||
      (catalystDaysByTicker.get(a.ticker) ?? Infinity) - (catalystDaysByTicker.get(b.ticker) ?? Infinity) ||
      a.ticker.localeCompare(b.ticker)
    );
  });
}

// Best-buys row wording (Ani, 2026-12-25: "weird text below them
// saying buy line etc" / "the wording must be more clear"): the row
// states the level and what must happen, in plain words — no
// trigger-type label ("Buy line" / "Middle price line" stay in the
// composed data and ticker detail, never on the row). Display only.
export function buyTriggerLine(args: {
  confirmed: boolean;
  triggerPrice: number;
  dispPrice: number;
  dispDistPct: number;
  belowTrigger: boolean;
}): string {
  const level = `$${fmt(args.triggerPrice)}`;
  if (args.confirmed) {
    return `Closed above ${level} ✓${args.belowTrigger ? " · now back below it" : ""}`;
  }
  if (args.dispPrice > args.triggerPrice) {
    return `Above ${level} intraday — needs a close above it`;
  }
  return `Needs close above ${level} · ${Math.abs(args.dispDistPct).toFixed(1)}% away`;
}

// Right-hand pill: BUY (only while BEST_BUYS_ENABLED), or WAIT
// plus the non-trigger blockers in
// short plain form. The trigger condition itself is stated once, in
// the row's sub-line (buyTriggerLine) — the pill never repeats it.
export function buyPillText(state: "buy" | "waiting", blockers: string[]): string {
  if (state === "buy") return "BUY";
  const short = blockers
    .filter((b) => !/^Wait — buy only if it closes above/.test(b))
    .map((b) =>
      b.startsWith("Not proven") ? "Not proven" : b.startsWith("Market weak") ? "Market weak" : b.startsWith("Big event soon") ? "Big event soon" : b,
    );
  return ["WAIT", ...short].join(" · ");
}
