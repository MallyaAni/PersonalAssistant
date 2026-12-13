// Grade markers — one composition path for artifact + desk.
//
// Two sources merge: the daily sleeve's actual trades
// (grade_markers_daily.json — Buy/Hold/Sell, READ ONLY, never computed
// here) enriched with session grades from grade_actions_daily.json,
// plus Desk grade-transition markers derived from the tracker snapshot
// history (one neutral GradeChange chip per recorded change, never a
// trade action, never backfilled from local grades).
//
// Placement is BY DATE on every timeframe: daily = the session's own
// bar, weekly = the week containing the session, monthly = the
// session's calendar month, 15m = the first intraday bar of the
// marker's ET date when that date is inside the intraday window
// (otherwise honestly not shown). Period bars must be deduped first:
// Yahoo stamps the in-progress weekly/monthly bar with the last
// session's date, which mondayOf/month-start conversion collapses onto
// the period bar's key — duplicate categories break the categorical
// x-scale lookup, which is why weekly/monthly chips vanished while
// daily (no duplicates) rendered.
import { z } from "zod";
import { gradeActionSchema } from "./grades";

export const gradeMarkerSchema = z.object({
  date: z.string(),
  type: z.enum(["Buy", "Hold", "Sell", "Trim", "GradeChange"]),
  // Trade-log / ledger Adj Close — reference only, never positioning.
  price: z.number(),
  sharesBefore: z.number().nullable(),
  sharesAfter: z.number().nullable(),
  pctBefore: z.number(),
  pctAfter: z.number(),
  reason: z.string(),
  source: z.string(),
});
export type GradeMarker = z.infer<typeof gradeMarkerSchema>;

export const gradeMarkersDocSchema = z.object({
  generatedAt: z.string().nullable(),
  lastReset: z.string().nullable(),
  markersByTicker: z.record(z.string(), z.array(gradeMarkerSchema)),
});
export type GradeMarkersDoc = z.infer<typeof gradeMarkersDocSchema>;

const gradeMarkersFileSchema = z.object({
  generated_at: z.string().nullable().optional(),
  last_reset: z.string().nullable().optional(),
  markers: z.record(
    z.string(),
    z.array(
      z.object({
        date: z.string(),
        type: z.enum(["Buy", "Hold", "Sell", "Trim"]),
        price: z.number(),
        shares_before: z.number().nullable().optional(),
        shares_after: z.number().nullable().optional(),
        pct_account_before: z.number(),
        pct_account_after: z.number(),
        reason: z.string(),
        source: z.string(),
      }),
    ),
  ),
});

export function parseGradeMarkersFile(content: string): GradeMarkersDoc | null {
  try {
    const raw = gradeMarkersFileSchema.parse(JSON.parse(content));
    const markersByTicker: Record<string, GradeMarker[]> = {};
    for (const [ticker, list] of Object.entries(raw.markers)) {
      markersByTicker[ticker.toUpperCase()] = list.map((m) => ({
        date: m.date,
        type: m.type,
        price: m.price,
        sharesBefore: m.shares_before ?? null,
        sharesAfter: m.shares_after ?? null,
        pctBefore: m.pct_account_before,
        pctAfter: m.pct_account_after,
        reason: m.reason,
        source: m.source,
      }));
    }
    return { generatedAt: raw.generated_at ?? null, lastReset: raw.last_reset ?? null, markersByTicker };
  } catch {
    return null;
  }
}

export const historyEntrySchema = z.object({
  resetDate: z.string(),
  grade: z.string(),
  conviction: z.number(),
  action: gradeActionSchema,
  actionOccupancy: gradeActionSchema,
  resetCloseAdj: z.number().nullable(),
});
export type HistoryEntry = z.infer<typeof historyEntrySchema>;

export const gradeActionsHistoryDocSchema = z.object({
  generatedAt: z.string().nullable(),
  actionsByTicker: z.record(z.string(), z.array(historyEntrySchema)),
});
export type GradeActionsHistoryDoc = z.infer<typeof gradeActionsHistoryDocSchema>;

const gradeActionsHistoryFileSchema = z.object({
  generated_at: z.string().nullable().optional(),
  actions: z.record(
    z.string(),
    z.array(
      z.object({
        date: z.string(),
        grade: z.string(),
        conviction: z.number(),
        action: gradeActionSchema,
        action_occupancy: gradeActionSchema,
        close_adj: z.number().nullable().optional(),
      }),
    ),
  ),
});

export function parseGradeActionsHistoryFile(content: string): GradeActionsHistoryDoc | null {
  try {
    // Bare NaN tokens (pre-IPO session closes) are not valid JSON.
    const raw = gradeActionsHistoryFileSchema.parse(JSON.parse(content.replace(/\bNaN\b/g, "null")));
    const actionsByTicker: Record<string, HistoryEntry[]> = {};
    for (const [ticker, list] of Object.entries(raw.actions)) {
      actionsByTicker[ticker.toUpperCase()] = list.map((a) => ({
        resetDate: a.date,
        grade: a.grade,
        conviction: a.conviction,
        action: a.action,
        actionOccupancy: a.action_occupancy,
        resetCloseAdj: a.close_adj ?? null,
      }));
    }
    return { generatedAt: raw.generated_at ?? null, actionsByTicker };
  } catch {
    return null;
  }
}

export type ChartMarker = GradeMarker & {
  origin: "sleeve" | "desk";
  grade: string | null;
  conviction: number | null;
  gradeLabel: string | null;
};

export type ResolvedMarker = ChartMarker & {
  barDate: string | null;
  weekBarDate: string | null;
  monthBarDate: string | null;
};

// Desk grade-transition markers: priced at that session's close from
// the daily bar series (last bar on/before the snapshot date).
export function deriveDeskTransitions(
  changes: { from: string; to: string; date: string }[],
  bars: { date: string; close: number | null }[],
): ChartMarker[] {
  const out: ChartMarker[] = [];
  for (const c of changes) {
    let price = 0;
    for (const b of bars) {
      if (b.date > c.date) break;
      if (b.close != null) price = b.close;
      if (b.date === c.date) break;
    }
    out.push({
      date: c.date,
      type: "GradeChange",
      price,
      sharesBefore: null,
      sharesAfter: null,
      pctBefore: 0,
      pctAfter: 0,
      reason: `Desk grade changed to ${c.to} — Desk snapshot ${c.date}`,
      source: "Desk tracker snapshots",
      origin: "desk",
      grade: c.to,
      conviction: null,
      gradeLabel: c.to,
    });
  }
  return out;
}

export function enrichSleeveMarkers(sleeve: GradeMarker[], entries: HistoryEntry[]): ChartMarker[] {
  const idxByDate = new Map(entries.map((e, k) => [e.resetDate, k]));
  return sleeve.map((m) => {
    const k = idxByDate.get(m.date);
    if (k == null) return { ...m, origin: "sleeve" as const, grade: null, conviction: null, gradeLabel: null };
    const cur = entries[k]!;
    const prev = k > 0 ? entries[k - 1]! : null;
    return {
      ...m,
      origin: "sleeve" as const,
      grade: cur.grade,
      conviction: cur.conviction,
      gradeLabel: prev == null || prev.grade !== cur.grade ? cur.grade : null,
    };
  });
}

export { dedupePeriodBars, resolveMarkerBars, intradayMarkerBarKey } from "./marker-place";
