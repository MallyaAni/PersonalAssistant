// Catalyst guard / major events / earnings block / next catalyst —
// one composition path for artifact server and desk. The artifact
// stores major-event rows in its DB (seeded from MAJOR_EVENT_SEEDS);
// the desk builder composes the same rows from the same seeds plus
// the catalyst calendar file's FOMC dates.
import { daysUntil, fmtDateShort, guardWindowArmed, isGuardEvent, todayET, tradingDaysUntil } from "./time";
import { ownEarningsGuardText, type NameBlock } from "./grades";

export interface MajorEventRow {
  eventDate: string;
  endDate: string | null;
  label: string;
  scope: string;
}

// Seed rows exactly as ensureSeeds inserts them (midterm guard event
// + FOMC context rows Dec 2026 and 2027 rate-setting decisions).
// Guard events (scope "all") are elections / major policy only; the
// catalyst calendar file carries no upcoming guard event past the
// Nov 2026 midterms (FOMC/CPI/jobs/PPI are context since test #89),
// so each known major-policy date is seeded here explicitly. The
// chip law becomes law Jan 1, 2027 without a signature (stated
// Dec 27, 2026; China countermeasures unnamed) — a dated major
// policy event, so it arms the guard like the midterms did.
export const MAJOR_EVENT_SEEDS: MajorEventRow[] = [
  { eventDate: "2026-11-03", endDate: "2026-11-05", label: "Midterm elections — results Nov 4; Texas data-center policy risk", scope: "all" },
  { eventDate: "2027-01-01", endDate: null, label: "Chip law takes effect — becomes law Jan 1 without signature; China countermeasures unnamed", scope: "all" },
  { eventDate: "2026-12-09", endDate: null, label: "Fed rate decision — Dec 8–9 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-01-27", endDate: null, label: "Fed rate decision — Jan 26–27 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-03-17", endDate: null, label: "Fed rate decision — Mar 16–17 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-04-28", endDate: null, label: "Fed rate decision — Apr 27–28 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-06-09", endDate: null, label: "Fed rate decision — Jun 8–9 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-07-28", endDate: null, label: "Fed rate decision — Jul 27–28 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-09-15", endDate: null, label: "Fed rate decision — Sep 14–15 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-10-27", endDate: null, label: "Fed rate decision — Oct 26–27 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
];

export function buildMajorEvents(rows: MajorEventRow[], now: Date = new Date()) {
  return rows
    .map((m) => ({ eventDate: m.eventDate, endDate: m.endDate, label: m.label, daysAway: daysUntil(m.eventDate, now), guardEvent: isGuardEvent(m) }))
    .filter((m) => m.daysAway > 0)
    .sort((a, b) => a.daysAway - b.daysAway);
}

export function buildGuard(args: {
  majorRows: MajorEventRow[];
  vixyChangePercent: number | null;
  qqqPrice: number | null;
  qqqSma200: number | null;
  now?: Date;
}): { active: boolean; eventActive: boolean; reasons: string[] } {
  const now = args.now ?? new Date();
  const guardReasons: string[] = [];
  let guardEventActive = false;
  for (const m of args.majorRows) {
    if (!isGuardEvent(m)) continue;
    if (guardWindowArmed(m.eventDate, m.endDate ?? m.eventDate, now)) {
      guardEventActive = true;
      guardReasons.push(`${m.label} — wait to buy until this passes`);
    }
  }
  // Drawdown brake removed by Ani 2026-12-14: QQQ-vs-200-day and
  // vol-spike no longer downgrade/block buys. Catalyst guard only.
  void args.vixyChangePercent; void args.qqqPrice; void args.qqqSma200;
  return { active: guardReasons.length > 0, eventActive: guardEventActive, reasons: guardReasons };
}

export function buildLiveGuard(majorRows: MajorEventRow[], now: Date = new Date()): string | null {
  const eventReasons: string[] = [];
  for (const m of majorRows) {
    if (!isGuardEvent(m)) continue;
    if (guardWindowArmed(m.eventDate, m.endDate ?? m.eventDate, now)) eventReasons.push(m.label);
  }
  return eventReasons.length ? eventReasons.join(" · ") : null;
}

export function buildLiveDowngrade(_args: {
  vixyChangePercent: number | null;
  qqqPrice: number | null;
  qqqSma200: number | null;
}): string | null {
  // Drawdown brake removed by Ani 2026-12-14: no STRONG downgrade.
  return null;
}

export interface EarningsRow {
  ticker: string;
  eventDate: string;
  label: string | null;
}

export function buildEarningsBlock(args: {
  ticker: string;
  nameBlocks: Record<string, NameBlock[]> | null | undefined;
  earnRows: EarningsRow[];
  now?: Date;
}): string | null {
  const now = args.now ?? new Date();
  const ownBlocks = (args.nameBlocks?.[args.ticker] ?? []).filter((b) => b.earningsDate > todayET(now));
  const parts: string[] = [];
  if (ownBlocks.length > 0) {
    parts.push(ownEarningsGuardText(ownBlocks));
  } else {
    for (const e of args.earnRows) {
      if (e.ticker !== args.ticker) continue;
      const d = daysUntil(e.eventDate, now);
      if (d >= 1 && d <= 5) parts.push(e.label ?? `in ${d} days · wait to buy`);
    }
  }
  return parts.length ? parts.join(" · ") : null;
}

// The name's next earnings or the next major market event, whichever
// is first (strictly future), with trading-day distance.
export function buildNextCatalyst(args: {
  ticker: string;
  earnRows: EarningsRow[];
  majorRows: MajorEventRow[];
  now?: Date;
}): { label: string; date: string; tradingDays: number } | null {
  const now = args.now ?? new Date();
  const today = todayET(now);
  let next: { label: string; date: string; tradingDays: number } | null = null;
  const consider = (label: string, date: string) => {
    if (date <= today) return;
    if (!next || date < next.date) next = { label, date, tradingDays: tradingDaysUntil(date, now) };
  };
  for (const e of args.earnRows) if (e.ticker === args.ticker) consider(`${args.ticker} earnings`, e.eventDate);
  for (const m of args.majorRows) consider(m.label, m.eventDate);
  return next;
}

// Dashboard earnings strip: stored earnings rows merged with the
// grades snapshot's name-block earnings dates (future only).
export function mergeEarnings(args: {
  earnRows: EarningsRow[];
  nameBlocks: Record<string, NameBlock[]> | null | undefined;
  nameOf: (ticker: string) => string | null;
  shortName: (name: string | null | undefined, ticker: string) => string;
  now?: Date;
}): { ticker: string; eventDate: string; label: string | null; daysAway: number }[] {
  const now = args.now ?? new Date();
  const map = new Map<string, { ticker: string; eventDate: string; label: string | null; daysAway: number }>();
  for (const e of args.earnRows) {
    const row = { ticker: e.ticker, eventDate: e.eventDate, label: e.label, daysAway: daysUntil(e.eventDate, now) };
    if (row.daysAway > 0) map.set(`${row.ticker}|${row.eventDate}`, row);
  }
  if (args.nameBlocks) {
    for (const [ticker, blocks] of Object.entries(args.nameBlocks)) {
      for (const b of blocks) {
        if (daysUntil(b.earningsDate, now) <= 0) continue;
        const key = `${ticker}|${b.earningsDate}`;
        const label = `${args.shortName(args.nameOf(ticker), ticker)} earnings — ${fmtDateShort(b.earningsDate)}`;
        map.set(key, { ticker, eventDate: b.earningsDate, label, daysAway: daysUntil(b.earningsDate, now) });
      }
    }
  }
  return [...map.values()].sort((a, b) => a.daysAway - b.daysAway);
}
