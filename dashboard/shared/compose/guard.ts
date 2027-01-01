// Catalyst guard / major events / earnings block / next catalyst —
// one composition path for artifact server and desk. The artifact
// stores major-event rows in its DB (seeded from MAJOR_EVENT_SEEDS);
// the desk builder composes the same rows from the same seeds plus
// the catalyst calendar file's FOMC dates.
import { daysUntil, fmtDateShort, guardArmedWindow, guardWindowArmed, isGuardEvent, todayET, tradingDaysUntil } from "./time";
import guardEventsDoc from "./guard-events.json" with { type: "json" };
import { ownEarningsGuardText, type NameBlock } from "./grades";

export interface MajorEventRow {
  eventDate: string;
  endDate: string | null;
  label: string;
  scope: string;
}

// Guard events (scope "all": elections / major policy only) live in
// ONE file — guard-events.json beside this module, fields date /
// label / scope / approved_by / date_approved — read here as a
// bundled import and by desk/catalyst_call_guard.py +
// desk/risk_transfer.py via desk/guard_events.py (Ani, Dec 29,
// 2026). Add a guard event there, nowhere else; all three readers
// arm on the same NYSE-session window (time.ts guardArmedWindow).
// The chip law becomes law Jan 1, 2027 without a signature (stated
// Dec 27, 2026; China countermeasures unnamed), so it arms the
// guard Dec 24, 2026 through Jan 4, 2027. The Nov 2026 midterm
// seed is gone: its window has passed and the artifact DB already
// carries the row; the file is the going-forward source.
export interface GuardEventRow {
  date: string;
  endDate: string | null;
  label: string;
  scope: string;
  approvedBy: string;
  dateApproved: string;
}
// Fail closed on a malformed guard-events file (Dec 29, 2026):
// mistyped scope / missing label / bad date arms the guard in
// every reader (mirror desk/guard_events.py), never silently
// drops the event. GUARD_FILE_ERROR non-null => guard ON.
const _rawGuardEvents = (guardEventsDoc as { events?: unknown }).events;
export const GUARD_FILE_ERROR: string | null = (() => {
  if (!Array.isArray(_rawGuardEvents)) return "guard events file has no events list";
  for (const e of _rawGuardEvents as Record<string, unknown>[]) {
    if (!e || typeof e !== "object") return "guard event not an object";
    for (const f of ["date", "label", "scope", "approved_by", "date_approved"]) {
      if (typeof e[f] !== "string" || !(e[f] as string).trim())
        return `guard event missing ${f}`;
    }
    if (e.scope !== "all") return `guard event scope must be 'all', got ${String(e.scope)}`;
    for (const f of ["date", "date_approved", "end_date"]) {
      const v = e[f];
      if (v != null && (typeof v !== "string" || Number.isNaN(Date.parse(v))))
        return `guard event bad ${f}`;
    }
  }
  return null;
})();
export const GUARD_EVENTS: GuardEventRow[] = GUARD_FILE_ERROR
  ? []
  : (_rawGuardEvents as Record<string, string | null>[]).map((e) => ({
      date: String(e.date),
      endDate: (e.end_date as string | null) ?? null,
      label: String(e.label),
      scope: String(e.scope),
      approvedBy: String(e.approved_by),
      dateApproved: String(e.date_approved),
    }));

// Seed rows exactly as ensureSeeds inserts them: the guard events
// from guard-events.json plus FOMC context rows (Dec 2026 and 2027
// rate-setting decisions; context since test #89, never guard
// events — the catalyst calendar carries no other guard event, so
// each known major-policy date goes in guard-events.json).
export const MAJOR_EVENT_SEEDS: MajorEventRow[] = [
  ...GUARD_EVENTS.map((e) => ({ eventDate: e.date, endDate: e.endDate, label: e.label, scope: e.scope })),
  { eventDate: "2026-12-09", endDate: null, label: "Fed rate decision — Dec 8–9 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-01-27", endDate: null, label: "Fed rate decision — Jan 26–27 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-03-17", endDate: null, label: "Fed rate decision — Mar 16–17 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-04-28", endDate: null, label: "Fed rate decision — Apr 27–28 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-06-09", endDate: null, label: "Fed rate decision — Jun 8–9 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-07-28", endDate: null, label: "Fed rate decision — Jul 27–28 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-09-15", endDate: null, label: "Fed rate decision — Sep 14–15 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
  { eventDate: "2027-10-27", endDate: null, label: "Fed rate decision — Oct 26–27 meeting, Chair Warsh, no forward guidance; uncertain outcome, direction unknown", scope: "context" },
];

// Seeds the live DB is missing, keyed by date+label+scope — NOT
// date alone (Dec 29, 2026 gap: ensureSeeds skipped a new guard
// event whenever ANY row already carried that date, e.g. an FOMC
// context row, and dropped endDate). A same-date different-label
// or different-scope seed is missing and must be inserted.
export function missingMajorEventSeeds(
  existing: MajorEventRow[],
  seeds: MajorEventRow[] = MAJOR_EVENT_SEEDS,
): MajorEventRow[] {
  const key = (m: MajorEventRow) => `${m.eventDate}|${m.label}|${m.scope}`;
  const have = new Set(existing.map(key));
  return seeds.filter((s) => !have.has(key(s)));
}

// Once every guard event's armed window has passed, the list has
// run out and surfaces say so instead of silently never arming
// again (same wording in desk/guard_events.py). Null while any
// guard window is open or still ahead.
export function guardNotice(majorRows: MajorEventRow[], now: Date = new Date()): string | null {
  if (GUARD_FILE_ERROR) return `guard on, no new buys — guard events file invalid: ${GUARD_FILE_ERROR}`;
  const today = todayET(now);
  const guardRows = majorRows.filter(isGuardEvent);
  if (guardRows.some((m) => guardArmedWindow(m.eventDate, m.endDate ?? m.eventDate).end >= today)) return null;
  if (guardRows.length === 0) return "no guard event on file";
  const last = guardRows.map((m) => m.eventDate).sort().at(-1);
  return `no guard event on file after ${last}`;
}

export function buildMajorEvents(rows: MajorEventRow[], now: Date = new Date()) {
  const today = todayET(now);
  return rows
    .map((m) => ({ eventDate: m.eventDate, endDate: m.endDate, label: m.label, daysAway: daysUntil(m.eventDate, now), guardEvent: isGuardEvent(m) }))
    // A guard event stays listed while its armed window is open,
    // including the event day itself and the session after it
    // (2027-01-01 audit: the chip law vanished from Upcoming
    // events on Jan 1 while it was still holding back buys).
    // Context rows (FOMC) remain future-only.
    .filter((m) => m.daysAway > 0 || (m.guardEvent && guardArmedWindow(m.eventDate, m.endDate ?? m.eventDate).end >= today))
    .sort((a, b) => a.daysAway - b.daysAway);
}

// Fail closed on a malformed guard row (2026-12-29, mirroring
// canonical guard.ts GUARD_FILE_ERROR / desk/guard_events.py): a
// mistyped scope, blank label, or bad date on a guard-intended row
// arms the guard in every reader, never silently drops the event.
// Context rows (FOMC) stay context; an unknown scope is malformed,
// not context.
export function guardRowError(rows: MajorEventRow[]): string | null {
  for (const m of rows) {
    if (m.scope !== "all" && m.scope !== "context")
      return `guard event scope must be 'all' or 'context', got ${String(m.scope)}`;
    if (m.scope !== "all") continue;
    if (!m.label?.trim()) return "guard event missing label";
    for (const v of [m.eventDate, m.endDate]) {
      if (v != null && Number.isNaN(Date.parse(v))) return "guard event bad date";
    }
    if (!m.eventDate) return "guard event missing date";
  }
  return null;
}

export function buildGuard(args: {
  majorRows: MajorEventRow[];
  vixyChangePercent: number | null;
  qqqPrice: number | null;
  qqqSma200: number | null;
  now?: Date;
}): { active: boolean; eventActive: boolean; reasons: string[] } {
  const now = args.now ?? new Date();
  if (GUARD_FILE_ERROR) {
    return { active: true, eventActive: true, reasons: [`Guard events file invalid — failing closed, wait to buy (${GUARD_FILE_ERROR})`] };
  }
  const rowError = guardRowError(args.majorRows);
  if (rowError) {
    return { active: true, eventActive: true, reasons: [`Guard events invalid — failing closed, wait to buy (${rowError})`] };
  }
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
  if (GUARD_FILE_ERROR) return `Guard events file invalid — failing closed (${GUARD_FILE_ERROR})`;
  const rowError = guardRowError(majorRows);
  if (rowError) return `Guard events invalid — failing closed (${rowError})`;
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
