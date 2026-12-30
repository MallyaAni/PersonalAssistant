// Buy-candidate schema, shared verbatim.
import { z } from "zod";
import type { Bar, Snapshot } from "./snapshot";
import { fmt } from "./technicals";
import { computeZonesTrendlines, trendlineValueAtDate } from "./zones-compute";
import { extSessionOf, lastCompletedSessionDate, todayET } from "./time";


// Buy candidates for the board's action list (Ani's rule, 2026-11-13):
// ONLY Desk A / A+ names may be presented as buy candidates — names
// graded below A never appear here (they stay watch/avoid context in
// the grades section). Each candidate carries its price-structure
// trigger — the name's descending trendline (the live system's entry
// method) — evaluated from the name's own stored daily bars with the
// same zones/trendlines computation the chart uses. `confirmed`
// means the trigger has confirmed ON A CLOSE (a daily close above
// the line). No descending trendline = no real trigger: the old
// calculated-pivot fallback was the name's own day average, so
// "close above it" was a coin flip (~49% on random prices) yet
// could read BUY (removed 2026-12-29). No invented trigger: a
// name with no line is simply not listed. The BUY state itself is
// OFF until the grade/trigger rule passes a registered backtest:
// Test #143 failed on 2026-12-29 (split-corrected, memory removed;
// Claude independently recomputed the rows and agreed), so an A/A+
// letter plus a confirmed trigger is not evidence enough to print
// BUY. Every candidate therefore reads "waiting" with the
// not-proven blocker first, even after the catalyst guard lifts.
// Re-enable only through the branch + backtest gate + Ani approval
// (flip BEST_BUYS_ENABLED; tests pass buySignalOff:false
// to keep the old mechanics covered). Earnings are context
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
// The one switch (parity-check.py pins this exact line): Best Buys
// BUY is OFF until a pre-registered test passes.
export const BEST_BUYS_ENABLED = false;
export const BUY_SIGNAL_OFF_UNTIL_PROVEN: boolean = !BEST_BUYS_ENABLED;
export const NOT_PROVEN_BLOCKER = "Not proven — this buy rule has not passed its backtest";

export const buyCandidateSchema = z.object({
  ticker: z.string(),
  grade: z.string(),
  price: z.number(),
  changePercent: z.number().nullable(),
  // Recent completed-close price move, so a high grade never hides
  // a falling price (MU A+ while dropping, 2026-12-29): % over the
  // last 5 sessions and the current run of straight down closes.
  // Null/0 when the stored bars cannot prove them.
  ret5d: z.number().nullable(),
  downStreak: z.number().int().nonnegative(),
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

export interface RecentPriceMove {
  /** % change from the close 5 sessions ago to the last completed close. */
  pct5: number;
  /** Consecutive completed closes each lower than the prior close. */
  downStreak: number;
  fromDate: string;
  asOf: string;
}

// Recent price move from COMPLETED daily closes only. During the
// regular session today's in-progress bar is excluded, so the read
// can never move intraday or call an unfinished bar a down close.
// Returns null unless at least 6 valid closes exist (5 sessions of
// change need both endpoints) — no partial-window percentages.
export function recentPriceMove(
  bars: readonly { date: string; close: number | null }[],
  now: Date = new Date(),
): RecentPriceMove | null {
  const completed =
    extSessionOf(now) === "regular" ? bars.filter((b) => b.date < todayET(now)) : bars;
  const closes = completed
    .filter((b): b is { date: string; close: number } => b.close != null && Number.isFinite(b.close) && b.close > 0)
    .sort((a, b) => a.date.localeCompare(b.date));
  if (closes.length < 6) return null;
  const last = closes[closes.length - 1]!;
  const from = closes[closes.length - 6]!;
  let downStreak = 0;
  for (let i = closes.length - 1; i > 0; i--) {
    if (closes[i]!.close < closes[i - 1]!.close) downStreak++;
    else break;
  }
  return {
    pct5: Math.round(((last.close / from.close) - 1) * 1000) / 10,
    downStreak,
    fromDate: from.date,
    asOf: last.date,
  };
}

// The one plain line that keeps a high grade honest against a
// falling price. Null when the drop is not material, so calm names
// get no extra noise. Thresholds are display-only, never a signal.
export function gradePriceDropLine(
  grade: string | null | undefined,
  move: RecentPriceMove | null,
): string | null {
  if ((grade !== "A" && grade !== "A+") || !move) return null;
  if (move.pct5 > -5 && move.downStreak < 3) return null;
  const streak = move.downStreak >= 2 ? ` · ${move.downStreak} straight down closes` : "";
  return `Price is dropping: ${move.pct5.toFixed(1)}% in 5 sessions${streak}. ${grade} is a business/value grade, not a buy signal.`;
}

// Buy-candidate composition (one code path): Desk A/A+ only, trigger
// from the name's descending trendline over its
// own bars, blockers exactly as the artifact composes them.
export function buildBuyCandidates(args: {
  deskGrades: Record<string, string> | null;
  byTicker: Map<string, Snapshot>;
  pointsByTicker: Map<string, Bar[]>;
  regimeOn: boolean;
  guard: { active: boolean; eventActive: boolean };
  now?: Date;
  // Test-only escape hatch for the pre-#143 mechanics; no caller
  // passes it. Default is the live gate above.
  buySignalOff?: boolean;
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
    const rawPoints = args.pointsByTicker.get(c.ticker) ?? [];
    // Completed bars only (2026-12-29, D1): drop every bar after
    // the last completed session before computing the trigger, so
    // an intraday print above the line reads "needs a close
    // above", never confirmed — and the ranking distance never
    // moves on an unfinished bar. Closes decide.
    const now = args.now ?? new Date();
    const completedCutoff = lastCompletedSessionDate(now);
    const points = rawPoints.filter((pt) => pt.date <= completedCutoff);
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
      confirmed = desc.broken;
    }
    if (triggerLabel == null || triggerPrice == null) continue;
    const blockers: string[] = [];
    if (args.buySignalOff ?? BUY_SIGNAL_OFF_UNTIL_PROVEN) blockers.push(NOT_PROVEN_BLOCKER);
    if (!confirmed) blockers.push(`Wait — buy only if it closes above $${fmt(triggerPrice)}`);
    if (!args.regimeOn) blockers.push("Market weak — rotation paused");
    if (args.guard.eventActive) blockers.push("Big event soon — wait to buy");
    const move = recentPriceMove(points, now);
    out.push({
      ticker: c.ticker, grade: c.grade, price: snap.price, changePercent: snap.changePercent,
      ret5d: move?.pct5 ?? null, downStreak: move?.downStreak ?? 0,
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
// trigger-type label ("Buy line" stays in the
// composed data and ticker detail, never on the row). Display only.
export function buyTriggerLine(args: {
  confirmed: boolean;
  triggerPrice: number;
  dispPrice: number;
  dispDistPct: number;
  belowTrigger: boolean;
  // While the buy rule is unproven the level is information only:
  // the row must not imply that crossing it becomes a buy.
  notProven?: boolean;
}): string {
  const level = `$${fmt(args.triggerPrice)}`;
  if (args.notProven) {
    if (args.confirmed) {
      return `Closed above buy line ${level} ✓${args.belowTrigger ? " · now back below it" : ""} · not a buy yet`;
    }
    if (args.dispPrice > args.triggerPrice) {
      return `Above buy line ${level} intraday · not a buy yet`;
    }
    return `Buy line ${level} · ${Math.abs(args.dispDistPct).toFixed(1)}% away · not a buy yet`;
  }
  if (args.confirmed) {
    return `Closed above ${level} ✓${args.belowTrigger ? " · now back below it" : ""}`;
  }
  if (args.dispPrice > args.triggerPrice) {
    return `Above ${level} intraday — needs a close above it`;
  }
  return `Needs close above ${level} · ${Math.abs(args.dispDistPct).toFixed(1)}% away`;
}

// Right-hand pill: BUY, or WAIT plus the non-trigger blockers in
// short plain form. The trigger condition itself is stated once, in
// the row's sub-line (buyTriggerLine) — the pill never repeats it.
// The not-proven blocker is the binding reason and stands alone:
// "WAIT · Not proven" even when the guard/market also block, so the
// row can never read as "buy once the event passes".
export function buyPillText(state: "buy" | "waiting", blockers: string[]): string {
  if (blockers.some((b) => b.startsWith("Not proven"))) return "WAIT · Not proven";
  if (state === "buy") return "BUY";
  const short = blockers
    .filter((b) => !/^Wait — buy only if it closes above/.test(b))
    .map((b) =>
      b.startsWith("Market weak") ? "Market weak" : b.startsWith("Big event soon") ? "Big event soon" : b,
    );
  return ["WAIT", ...short].join(" · ");
}
