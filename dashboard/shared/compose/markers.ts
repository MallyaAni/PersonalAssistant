// Grade markers — one composition path for artifact + desk.
//
// Ani Dec 31, 2026: chart grade markers ONLY at grade-change dates,
// new grade letter only — no grade strip/blocks. Grade-change markers
// come from ONE series: the uniform DAILY current-formula backfill
// (grade_actions_uniform.json — 57 tickers x 1065 days,
// 2022-10-03..2026-12-30, stored as transitions only: first day +
// each change, 984 entries). Every entry after the first is a change,
// so markers are exactly those dates (IREN 3, CRDO 35, NVDA 17).
// No Desk-baseline splice and no Desk-transition overlay on the chart:
// the daily uniform series already covers the post-baseline span under
// today's formula, and splicing live old-formula transitions in would
// double-mark and contradict it. Desk transitions still drive the
// board/Today/last-change text (desk-doc), just not chart markers.
// Sleeve trades (grade_markers_daily.json — Buy/Hold/Sell, READ ONLY)
// merge in as trade markers, enriched with the uniform grade in force.
// Frozen historical letters (grade_actions_daily.json) stay record
// only, never displayed. Backfill markers are labelled uniform daily
// current-formula backfill (worked out later), never live record.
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
import { displayGradeChangeWhy, legacyChangeWhy } from "./desk-doc";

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
  origin: "sleeve" | "desk" | "history";
  grade: string | null;
  // The grade before a GradeChange (null for sleeve trades, whose
  // letter is the session grade itself).
  fromGrade: string | null;
  conviction: number | null;
  gradeLabel: string | null;
  // Plain-language factor(s) that changed (Ani, 2026-12-22) for a
  // Desk grade change whose run recorded it; null for sleeve trades,
  // historical chips and older changes — the tap panel then shows
  // the change and date only, never unavailable wording and never
  // an invented reason.
  why: string | null;
};

export type ResolvedMarker = ChartMarker & {
  barDate: string | null;
  weekBarDate: string | null;
  monthBarDate: string | null;
};

// Desk grade-transition markers: priced at that session's close from
// the daily bar series (last bar on/before the snapshot date).
export function deriveDeskTransitions(
  changes: { from: string; to: string; date: string; why?: string | null }[],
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
    const why = displayGradeChangeWhy(c.why);
    out.push({
      date: c.date,
      type: "GradeChange",
      price,
      sharesBefore: null,
      sharesAfter: null,
      pctBefore: 0,
      pctAfter: 0,
      reason: `Grade changed ${c.from} → ${c.to} on ${c.date}${why ? ` — ${why}` : ""}`,
      source: "Grade history",
      origin: "desk",
      grade: c.to,
      fromGrade: c.from,
      conviction: null,
      gradeLabel: c.to,
      why,
    });
  }
  return out;
}

// Grade-change markers from the uniform daily backfill transitions:
// one GradeChange marker per entry after the first (entries are
// first-day + changes only, so each is a real daily change), carrying
// the NEW grade letter only as its label. `before` is kept only as an
// optional bound for tests; both surfaces pass no bound — the daily
// series is the whole chart grade history. Priced at the session's
// Adj Close from the transition row itself (reference only, like
// sleeve markers; placement is by date). A name whose grade never
// changed honestly gets no markers.
export function deriveHistoryGradeChanges(
  entries: HistoryEntry[],
  before?: string,
  ticker?: string,
): ChartMarker[] {
  const out: ChartMarker[] = [];
  for (let i = 1; i < entries.length; i++) {
    const prev = entries[i - 1]!;
    const cur = entries[i]!;
    if (cur.grade === prev.grade) continue;
    if (before != null && cur.resetDate >= before) continue;
    const why = ticker
      ? legacyChangeWhy(ticker, { from: prev.grade, to: cur.grade, date: cur.resetDate })
      : null;
    out.push({
      date: cur.resetDate,
      type: "GradeChange",
      price: cur.resetCloseAdj ?? 0,
      sharesBefore: null,
      sharesAfter: null,
      pctBefore: 0,
      pctAfter: 0,
      reason: `Grade changed ${prev.grade} → ${cur.grade} on ${cur.resetDate} (uniform daily current-formula backfill)${why ? ` — ${why}` : ""}`,
      source: "Uniform daily current-formula backfill",
      origin: "history",
      grade: cur.grade,
      fromGrade: prev.grade,
      conviction: cur.conviction,
      gradeLabel: cur.grade,
      why,
    });
  }
  return out;
}

// The one marker merge both surfaces run: sleeve trades + uniform
// daily grade-change markers, sorted by date. (Desk transitions are
// not chart markers — see header; the desk arg stays for dedupe
// safety if a caller ever passes them.)
export function mergeGradeMarkers(
  sleeve: ChartMarker[],
  desk: ChartMarker[],
  history: ChartMarker[],
): ChartMarker[] {
  const deskKeys = new Set(
    desk.filter((m) => m.type === "GradeChange").map((m) => `${m.date}|${m.gradeLabel ?? m.grade ?? ""}`),
  );
  return [
    ...sleeve,
    ...desk,
    ...history.filter((m) => !deskKeys.has(`${m.date}|${m.gradeLabel ?? m.grade ?? ""}`)),
  ].sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
}

export function enrichSleeveMarkers(sleeve: GradeMarker[], entries: HistoryEntry[]): ChartMarker[] {
  // Uniform daily backfill is stored as transitions: enrich with the
  // latest transition on/before the trade date (grade in force).
  return sleeve.map((m) => {
    let k: number | undefined;
    for (let i = 0; i < entries.length; i++) { if (entries[i]!.resetDate <= m.date) k = i; else break; }
    if (k == null)
      return { ...m, origin: "sleeve" as const, grade: null, fromGrade: null, conviction: null, gradeLabel: null, why: null };
    const cur = entries[k]!;
    const prev = k > 0 ? entries[k - 1]! : null;
    return {
      ...m,
      origin: "sleeve" as const,
      grade: cur.grade,
      fromGrade: null,
      conviction: cur.conviction,
      gradeLabel: prev == null || prev.grade !== cur.grade ? cur.grade : null,
      why: null,
    };
  });
}

export { dedupePeriodBars, resolveMarkerBars, intradayMarkerBarKey } from "./marker-place";
