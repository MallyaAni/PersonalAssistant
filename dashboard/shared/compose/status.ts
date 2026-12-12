// Status pill composition, shared verbatim.
import { z } from "zod";
import { todayET } from "./time";
import type { RiskTransferDoc } from "./rotation";

export const statusPillSchema = z.object({
  kind: z.enum(["transfer", "vwap", "brake", "wait"]),
  // The pill's whole text (≤4 words plus the essential number).
  label: z.string(),
  stale: z.boolean(),
  // The risk-transfer state file's as_of (YYYY-MM-DD) when the shown
  // state derives from it; the client renders it next to a stale pill.
  asOf: z.string().nullable(),
});
export type StatusPill = z.infer<typeof statusPillSchema>;

// The VWAP hook state file: { "date": "YYYY-MM-DD", "sent": ["HH:MM"] }
// — the fire times the hook recorded for that session. Tolerant of the
// older { "fired": ... } shape (a map of fire records or a list); any
// entry that is not an "HH:MM" string is ignored. Returns null when
// the content is not a parseable state doc at all.
export function parseVwapHookState(content: string): { date: string; fireTimes: string[] } | null {
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return null;
    const date = typeof raw.date === "string" ? raw.date : null;
    if (!date) return null;
    const isTime = (v: unknown): v is string => typeof v === "string" && /^\d{1,2}:\d{2}$/.test(v);
    const times: string[] = [];
    const collect = (v: unknown) => {
      if (Array.isArray(v)) {
        for (const item of v) {
          if (isTime(item)) times.push(item);
          else if (item && typeof item === "object") {
            const e = item as Record<string, unknown>;
            if (isTime(e.fire_time_et)) times.push(e.fire_time_et);
            else if (isTime(e.time)) times.push(e.time);
          }
        }
      } else if (v && typeof v === "object") {
        for (const item of Object.values(v as Record<string, unknown>)) collect(item);
      }
    };
    collect(raw.sent);
    if (times.length === 0) collect(raw.fired);
    times.sort();
    return { date, fireTimes: times };
  } catch {
    return null;
  }
}

// Compose the one pill state from the alert system's own state docs.
// Priority: armed transfer > VWAP extension fired today > brake on >
// wait. The risk-transfer doc's staleness (as_of before today ET)
// marks transfer / brake / wait states derived from it.
//
// One narrow exception, the brake leg (2026-12-08 audit fix): the
// mechanism evaluates the brake off COMPLETED closes and writes its
// state in the evening run, so after a newer close exists the file
// lags the very inputs it records in its own detail block
// (qqq_close vs its 200-day). When the doc is older than the newest
// completed session, no transfer is armed in it, and that session's
// verified QQQ close (zones_trendlines.json's last_close — the
// file's own completed close) sits below QQQ's 200-day, the brake is
// ON at that close by the mechanism's own rule (QQQ below its
// 200-day OR VIX ≥ 30 — the QQQ leg alone decides it, whatever VIX
// did), and the pill serves "Brake on" as of that session instead of
// parading the older file date. The override can only ever turn the
// brake ON: with the QQQ leg not decisive, VIX decides and this
// dashboard has no VIX close to judge from, so the dated file state
// stands. Transfers are never overridden — arming is the mechanism's
// own state, not a function of one close.
export function buildStatusPill(
  riskDoc: RiskTransferDoc | null,
  vwap: { date: string; fireTimes: string[] } | null,
  brakeOverride: { asOf: string } | null = null,
  now: Date = new Date(),
): StatusPill {
  const today = todayET(now);
  const stale = riskDoc != null && (riskDoc.asOf == null || riskDoc.asOf < today);
  const first = riskDoc?.transfers[0] ?? null;
  if (riskDoc && first) {
    return { kind: "transfer", label: `→ ${first.dest} ${first.pct}%`, stale, asOf: riskDoc.asOf };
  }
  if (vwap && vwap.date === today && vwap.fireTimes.length > 0) {
    return { kind: "vwap", label: `VWAP ext · fired ${vwap.fireTimes[0]}`, stale: false, asOf: null };
  }
  if (brakeOverride) {
    return { kind: "brake", label: "Brake on", stale: false, asOf: brakeOverride.asOf };
  }
  if (riskDoc?.brakeOn) {
    return { kind: "brake", label: "Brake on", stale, asOf: riskDoc.asOf };
  }
  return { kind: "wait", label: "Wait", stale, asOf: riskDoc?.asOf ?? null };
}

// ---------------------------------------------------------------------------
// Action queue (Ani, 2026-12-06: the "Now" panel becomes an action
// queue that renders ONLY when something is actionable — its absence
// is the signal). Rows come exclusively from live action states the
// board already reads on this same per-serve path — no new
// computations, no invented states:
//   1. confirmed-close trim — a held name whose decision strip (the
//      strip computed above, verbatim) classifies
//      TRIM_ON_CONFIRMED_CLOSE: "TRIM <T> 15%".
//   2. armed transfer — risk-transfer-state.json's transfers list:
//      "TRIM <SRC> → <DEST> <pct>%" ("→ CASH" for a trim-to-cash arm).
//      A name with an armed transfer shows ONLY this row, never a
//      duplicate strip-trim row for the same name.
//   3. strength trim — a held name whose strip classifies
//      TRIM_INTO_STRENGTH: "TRIM <T> 15%" (the standing 15% step).
//   4. destination at support — the risk-transfer-destination-alerts
//      hook's own state records fired=true for the CURRENT arming
//      (key "<SRC>|<DEST>|<state as_of>"): "ENTER <DEST> · at
//      support". An unreadable hook state removes this row type
//      silently.
//   5. VWAP extension — the iren-vwap-fade-alerts hook fired today
//      (the same state the status pill reads): "TAKE PROFIT IREN ·
//      VWAP ext", only on the session day it fired.
//   6. earnings eve — a held, non-excluded name whose COMPANY-
//      VERIFIED earnings date (earnings_verified.json — the only
//      dates the earnings-eve checker may use) is the next trading
//      day: "DECIDE <T> · earnings <weekday>". Exclusions are the
//      checker's own (files/earnings_eve_check.py): kind "none"
//      holdings, share positions worth under $1,000 at the zones
//      file's last close, and sold puts expiring more than 12 months
//      out never queue.
// Priority: confirmed-close trim > armed transfer > strength trim >
// destination at support > VWAP extension > earnings eve. Capped at
// 5 rows. Any source file missing/unreadable removes only its row
// type — the queue is simply shorter, or empty (and then the client
// renders no "Now" section at all).
// ---------------------------------------------------------------------------

// Brake override: state file older than newest completed session in
// zones file, no transfer armed, verified QQQ close below its
// 200-day — brake is on at that close by the mechanism's own rule.
export function buildBrakeOverride(
  riskDoc: RiskTransferDoc | null,
  qqqZoneEntry: { as_of: string; last_close: number } | null,
  qqqSma200: number | null,
): { asOf: string } | null {
  return riskDoc != null &&
    riskDoc.transfers.length === 0 &&
    qqqZoneEntry != null &&
    (riskDoc.asOf == null || riskDoc.asOf < qqqZoneEntry.as_of) &&
    qqqSma200 != null &&
    qqqZoneEntry.last_close < qqqSma200
    ? { asOf: qqqZoneEntry.as_of }
    : null;
}
