// Status pill composition, shared verbatim.
import { z } from "zod";
import { todayET } from "./time";
import { heldTransferReason, liveRiskTransfers, type RiskTransferDoc } from "./rotation";
import { destinationGate, type DestinationQuote } from "./queue";
import type { ZonesFileEntry } from "./zones";

export const statusPillSchema = z.object({
  kind: z.enum(["transfer", "vwap", "wait"]),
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
// Priority: live armed transfer (liveRiskTransfers — a real
// destination, in force) > trim-to-CASH arm ("Hold — no eligible
// destination", never "Move to CASH") > VWAP extension fired today
// > wait. (Drawdown brake removed by Ani 2026-12-14 — no brake
// state exists.) The risk-transfer doc's staleness (as_of before
// today ET) marks transfer / hold / wait states derived from it:
// a prior-close arm is in force for today's session, muted + dated.
// One call per name (2026-12-29): the VWAP state never shows while
// IREN's decision strip says WAIT — the strip is the call, and a
// stretched-price pill beside it read as a second, conflicting one.
export function buildStatusPill(
  riskDoc: RiskTransferDoc | null,
  vwap: { date: string; fireTimes: string[] } | null,
  now: Date = new Date(),
  gateInputs?: {
    destinationQuotes?: Map<string, DestinationQuote>;
    zonesFile?: { tickers: Map<string, ZonesFileEntry> } | null;
    irenClassification?: "WAIT" | "TRIM_INTO_STRENGTH" | "TRIM_ON_CONFIRMED_CLOSE" | null;
    // Catalyst guard armed (2026-12-29): rotation destinations
    // hold whole, same WAIT as Best Buys — pill names the hold.
    guardActive?: boolean;
    destinationsOff?: boolean;
  },
): StatusPill {
  const today = todayET(now);
  const stale = riskDoc != null && (riskDoc.asOf == null || riskDoc.asOf < today);
  const gateOpts = { guardActive: gateInputs?.guardActive, zonesFile: gateInputs?.zonesFile, destinationsOff: gateInputs?.destinationsOff };
  const first = liveRiskTransfers(riskDoc, today, gateOpts)[0] ?? null;
  if (riskDoc && first) {
    // Destination extension gate (2026-12-16): extended destination
    // reads WAIT, never an unconditional move-now arrow.
    const gate = destinationGate(first.dest, gateInputs?.destinationQuotes?.get(first.dest), gateInputs?.zonesFile?.tickers.get(first.dest), today);
    if (gate.extended) {
      // Missing quote/zones (D6) names its reason; an extended
      // destination names its pullback price.
      const label =
        gate.pullback != null
          ? `Wait for ${first.dest} at $${gate.pullback.toFixed(2)} or lower`
          : gate.reason
            ? `Wait — ${gate.reason}`
            : `Wait for ${first.dest} for a pullback`;
      return { kind: "wait", label, stale, asOf: riskDoc.asOf };
    }
    return { kind: "transfer", label: `Move ${first.pct}% to ${first.dest}`, stale, asOf: riskDoc.asOf };
  }
  // A held arm names its hold, never a silent disappearance:
  // guard window, breakout destination (off until tested), or no
  // eligible destination — all holds, none a move to cash.
  const held = heldTransferReason(riskDoc, today, gateOpts);
  if (held === "guard") {
    return { kind: "wait", label: "Hold — big event window, wait to buy", stale, asOf: riskDoc?.asOf ?? null };
  }
  if (held === "destinations-off") {
    return { kind: "wait", label: "Hold — no proven destination yet", stale, asOf: riskDoc?.asOf ?? null };
  }
  if (held === "breakout") {
    return { kind: "wait", label: "Hold — destination not at a price floor", stale, asOf: riskDoc?.asOf ?? null };
  }
  if (held === "cash") {
    return { kind: "wait", label: "Hold — no eligible destination", stale, asOf: riskDoc?.asOf ?? null };
  }
  // D6: the VWAP state shows only when IREN's strip itself
  // classifies a strength trim — WAIT, a confirmed-close break
  // (test #142 info only), or a missing strip (zones missing)
  // reads Wait, never a take-profit pill on absent data. Info-only
  // since the Dec 29 lead decision: WATCH wording, no trim call.
  if (
    vwap && vwap.date === today && vwap.fireTimes.length > 0 &&
    gateInputs?.irenClassification === "TRIM_INTO_STRENGTH"
  ) {
    return { kind: "vwap", label: `Watch — stretched above average price, info only · ${vwap.fireTimes[0]}`, stale: false, asOf: null };
  }
  return { kind: "wait", label: "Wait — no action", stale, asOf: riskDoc?.asOf ?? null };
}

// ---------------------------------------------------------------------------
// Action queue (Ani, 2026-12-06: the "Now" panel becomes an action
// queue that renders ONLY when something is actionable — its absence
// is the signal). Rows come exclusively from live action states the
// board already reads on this same per-serve path — no new
// computations, no invented states:
//   1. (retired 2026-12-29, test #142) confirmed-close break is
//      information only and never queues a trim.
//   2. armed transfer — risk-transfer-state.json's LIVE transfers
//      only (liveRiskTransfers: real destination, in force):
//      "TRIM <SRC> → <DEST> <pct>%". A trim-to-CASH arm (no eligible
//      destination = hold) and an expired/undated arm never queue.
//      A name with a live armed transfer shows ONLY this row, never
//      a duplicate strip-trim row for the same name.
//   3. strength trim — a held name whose strip classifies
//      TRIM_INTO_STRENGTH: "TRIM <T> 15%" (the standing 15% step).
//   4. destination at support — the risk-transfer-destination-alerts
//      hook's own state records fired=true for the CURRENT arming
//      (key "<SRC>|<DEST>|<state as_of>"): "ENTER <DEST> · at
//      support". An unreadable hook state removes this row type
//      silently.
//   5. VWAP extension — the iren-vwap-fade-alerts hook fired today
//      (the same state the status pill reads): "WATCH IREN ·
//      stretched above today's average price — info only, no trim"
//      (Dec 29 lead decision: legacy TAKE PROFIT is info-only),
//      only on the session day it fired and only while IREN's
//      decision strip classifies a strength trim.
//   6. earnings eve — a held, non-excluded name whose COMPANY-
//      VERIFIED earnings date (earnings_verified.json — the only
//      dates the earnings-eve checker may use) is the next trading
//      day: "DECIDE <T> · earnings <weekday>". Exclusions are the
//      checker's own (files/earnings_eve_check.py): kind "none"
//      holdings, share positions worth under $1,000 at the zones
//      file's last close, and sold puts expiring more than 12 months
//      out never queue.
// Priority: armed transfer > strength trim >
// destination at support > VWAP extension > earnings eve. Capped at
// 5 rows. Any source file missing/unreadable removes only its row
// type — the queue is simply shorter, or empty (and then the client
// renders no "Now" section at all).
// ---------------------------------------------------------------------------

