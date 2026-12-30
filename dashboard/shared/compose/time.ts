// ET calendar/session helpers shared by artifact server and desk.
import type { ExtSession } from "./types";

export const ET_DATE_FMT = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" });
export function todayET(now: Date = new Date()): string {
  return ET_DATE_FMT.format(now);
}
export function daysUntil(dateStr: string, now: Date = new Date()): number {
  const a = new Date(`${todayET(now)}T00:00:00`);
  const b = new Date(`${dateStr}T00:00:00`);
  return Math.round((b.getTime() - a.getTime()) / 86400000);
}
// A major_events row arms the catalyst guard only when its scope is
// "all" (elections / major policy). Rows scoped "context" — the FOMC
// meetings since the 2026-12-02 test #89 verdict removed the FOMC leg
// (FOMC is context only, never a guard event) — stay on the Catalysts
// calendar but never block entries.
export function isGuardEvent(m: { scope: string }): boolean {
  return m.scope === "all";
}
export function shiftDateStr(dateStr: string, days: number): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}
// The next NYSE session strictly after dateStr.
export function nextNyseSession(dateStr: string): string {
  let cur = shiftDateStr(dateStr, 1);
  for (let i = 0; i < 14 && !isNyseSession(cur); i++) cur = shiftDateStr(cur, 1);
  return cur;
}
// The latest date whose regular session has COMPLETED at `now` (ET):
// today once the 16:00 bell has passed on a session day, else the
// prior session. Bars dated after this are unfinished and must never
// confirm a close-based trigger (2026-12-29 review D1).
export function lastCompletedSessionDate(now: Date = new Date()): string {
  const { key, minutes } = etParts(now);
  if (isNyseSession(key) && minutes >= 960) return key;
  let cur = shiftDateStr(key, -1);
  for (let i = 0; i < 14 && !isNyseSession(cur); i++) cur = shiftDateStr(cur, -1);
  return cur;
}
// NYSE sessions after today ET up to and including dateStr: positive
// ahead, negative when past, 0 when today. A holiday is never counted
// (2026-12-30: Jan 1 read "in 2 trading days" with one session left).
export function tradingDaysUntil(dateStr: string, now: Date = new Date()): number {
  const today = todayET(now);
  if (dateStr === today) return 0;
  const step = dateStr > today ? 1 : -1;
  let count = 0;
  let cur = today;
  for (let i = 0; i < 3700 && cur !== dateStr; i++) {
    cur = shiftDateStr(cur, step);
    if (isNyseSession(cur)) count += step;
  }
  return count;
}
// NYSE full-day holidays 2026-2027 — mirror of desk/guard_events.py
// and scripts/shadow_intraday_scenarios.py; extend all three before
// 2028. Early closes (e.g. Dec 24, 2026) are sessions.
export const NYSE_HOLIDAYS: ReadonlySet<string> = new Set(
  ("2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 " +
   "2026-07-03 2026-09-07 2026-11-26 2026-12-25 2027-01-01 2027-01-18 " +
   "2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 " +
   "2027-11-25 2027-12-24").split(" "),
);
export function isNyseSession(dateStr: string): boolean {
  const dow = new Date(`${dateStr}T12:00:00Z`).getUTCDay();
  return dow !== 0 && dow !== 6 && !NYSE_HOLIDAYS.has(dateStr);
}
function sessionShift(dateStr: string, sessions: number): string {
  const step = sessions > 0 ? 1 : -1;
  let remaining = Math.abs(sessions);
  let cur = dateStr;
  while (remaining > 0) {
    cur = shiftDateStr(cur, step);
    if (isNyseSession(cur)) remaining -= 1;
  }
  return cur;
}
// The guard window (Ani, Dec 29, 2026 — same semantics in
// desk/guard_events.py, pinned by tests on both sides): from the 5th
// NYSE session strictly before the event's first day through the 1st
// NYSE session strictly after its last day (endDate covers multi-day
// events), inclusive of non-session days inside the span. Sessions,
// not weekdays: the Jan 1, 2027 chip-law event (a holiday) arms
// Thu Dec 24, 2026 through Mon Jan 4, 2027 — a weekday count armed
// it a day late (Dec 25) because Dec 25/Jan 1 are not sessions.
export function guardArmedWindow(eventDate: string, endDate: string): { start: string; end: string } {
  return { start: sessionShift(eventDate, -5), end: sessionShift(endDate, 1) };
}
export function guardWindowArmed(eventDate: string, endDate: string, now: Date = new Date()): boolean {
  const today = todayET(now);
  const w = guardArmedWindow(eventDate, endDate);
  return today >= w.start && today <= w.end;
}
export function fmtDateShort(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return dateStr;
  const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${weekdays[d.getUTCDay()]} ${months[d.getUTCMonth()]} ${d.getUTCDate()}`;
}
export function fmtDateFull(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return dateStr;
  const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${weekdays[d.getUTCDay()]} ${months[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
}
// "Dec 9" — month + day only, for the scenario basis stamp
// ("as of close Dec 9").
export function fmtMonDay(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  if (Number.isNaN(d.getTime())) return dateStr;
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${months[d.getUTCMonth()]} ${d.getUTCDate()}`;
}

export const ET_PARTS_FMT = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  weekday: "short",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

export function etParts(d: Date): { wd: string; minutes: number; key: string } {
  const parts = ET_PARTS_FMT.formatToParts(d);
  const wd = parts.find((p) => p.type === "weekday")?.value ?? "";
  const hh = Number(parts.find((p) => p.type === "hour")?.value ?? 0) % 24;
  const mm = Number(parts.find((p) => p.type === "minute")?.value ?? 0);
  return { wd, minutes: hh * 60 + mm, key: ET_DATE_FMT.format(d) };
}

// The ET session in progress at `d`. Overnight sessions run
// 20:00–04:00 ET and belong to the next morning's trading day (Blue
// Ocean), so none runs into a Saturday or an NYSE holiday. On a holiday
// every part of the day is closed (2026-12-30: weekdays alone called
// New Year's Day "Open" and its stale prices live).
export function extSessionOf(d: Date): ExtSession {
  const { minutes: t, key } = etParts(d);
  if (t >= 1200) return isNyseSession(shiftDateStr(key, 1)) ? "overnight" : "closed";
  if (!isNyseSession(key)) return "closed";
  if (t < 240) return "overnight";
  if (t < 570) return "pre";
  if (t < 960) return "regular";
  return "post";
}

// The stored extended-hours print while its own session is still running,
// else null. The label alone cannot tell: a desk snapshot published in
// yesterday's pre-market also says "Pre-market" (2026-12-30). Sessions of
// one kind are 16+ hours apart, so under 12 hours means the same one.
const EXT_LABEL = { pre: "Pre-market", post: "After-hours", overnight: "Overnight" } as const;
export function liveExtPrint(
  snap: { extPrice: number | null; extSession: string | null; extAsOf: string | null },
  now: Date = new Date(),
): { price: number; label: (typeof EXT_LABEL)[keyof typeof EXT_LABEL]; readMs: number } | null {
  const session = extSessionOf(now);
  if (session === "regular" || session === "closed" || snap.extPrice == null) return null;
  const label = EXT_LABEL[session];
  const readMs = snap.extAsOf ? Date.parse(snap.extAsOf) : NaN;
  if (snap.extSession !== label || !(now.getTime() - readMs < 12 * 3600 * 1000)) return null;
  return { price: snap.extPrice, label, readMs };
}
