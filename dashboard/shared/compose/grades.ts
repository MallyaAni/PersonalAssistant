// Grades-file parsing + analyst reason schemas, shared verbatim.
import { z } from "zod";
import { fmtDateFull, fmtDateShort } from "./time";

export const gradeActionSchema = z.enum(["Buy", "Hold", "Sell", "Wait"]);
// Predicted 20-session forward risk carried by the snapshot, per name
// (computed by the paper trade's snapshot builder — trailing 20-session
// realised vol for forward vol, the risk test's exact tune-trained
// logistic for the drawdown probability). Estimates, not guarantees;
// displayed under action + size as supporting detail and never used to
// change an action or a size. The dashboard never computes risk.
export const gradeRiskSchema = z.object({
  asOf: z.string().nullable(),
  nextReset: z.string().nullable(),
  predFwdVolAnnPct: z.number().nullable(),
  pMddWorse15Pct: z.number().nullable(),
  atrFrac: z.number().nullable(),
});
export const gradeRiskFileSchema = z.object({
  as_of: z.string().nullable().optional(),
  next_reset: z.string().nullable().optional(),
  pred_fwd_vol_ann_pct: z.number().nullable().optional(),
  p_mdd_worse_15_pct: z.number().nullable().optional(),
  atr_frac: z.number().nullable().optional(),
});
export type GradeRiskFile = z.infer<typeof gradeRiskFileSchema>;
export function mapGradeRisk(r: GradeRiskFile | null | undefined): z.infer<typeof gradeRiskSchema> | null {
  if (!r) return null;
  return {
    asOf: r.as_of ?? null,
    nextReset: r.next_reset ?? null,
    predFwdVolAnnPct: r.pred_fwd_vol_ann_pct ?? null,
    pMddWorse15Pct: r.p_mdd_worse_15_pct ?? null,
    atrFrac: r.atr_frac ?? null,
  };
}
// BENCHMARK grades only (2026-11-09 promotion): the H3 grades system was
// demoted to a benchmark when a challenger hybrid became the live
// system of record (test #35 on 2026-11-09; test #33 plain, unscaled,
// since 2026-11-11).
// The served RESET block therefore carries NO per-name actions, NO sizes
// and NO paper-tracker state — only the grade letters, conviction and
// the per-name predicted risk (strategy-agnostic decision support). The
// file still carries those fields; they are deliberately not mapped
// here. (The DAILY block is separate: its per-name transition actions
// are part of the daily grades themselves and are served verbatim.)
export const gradeNameSchema = z.object({
  ticker: z.string(),
  grade: z.string(),
  conviction: z.number(),
  // Predicted forward risk as of the last reset. `.default(null)` keeps
  // snapshots stored before this field existed parseable.
  risk: gradeRiskSchema.nullable().default(null),
});
export const nameBlockSchema = z.object({
  earningsDate: z.string(),
  windowStart: z.string(),
  windowEnd: z.string(),
  blockedNow: z.boolean(),
  clears: z.string().nullable(),
});
export type NameBlock = z.infer<typeof nameBlockSchema>;
export const nameBlockFileSchema = z.object({
  earnings_date: z.string(),
  window_start: z.string(),
  window_end: z.string(),
  blocked_now: z.boolean(),
  clears: z.string().nullable().optional(),
});
export function ownEarningsGuardText(blocks: NameBlock[]): string {
  return blocks
    .map((b) => {
      const earnFull = fmtDateFull(b.earningsDate);
      const windowEndShort = fmtDateShort(b.windowEnd);
      const clearsShort = b.clears ? fmtDateShort(b.clears) : null;
      let s = `reports ${earnFull} · wait to buy through ${windowEndShort}`;
      if (clearsShort) s += ` (buying can resume ${clearsShort})`;
      return s;
    })
    .join(" · ");
}
// One daily_grades entry from grades.json (2026-12-09): the daily
// run's grade + conviction plus the analysts' stances and the
// soft-veto cap, emitted by build_grades_snapshot.py. Carried into
// the cached snapshot by refreshSources / refreshDashboard so the
// ticker detail's analyst strip reads the builder's own numbers —
// the dashboard never computes a stance. FOUR analysts since the
// 2026-12-10 test #101 adoption removed the technical analyst
// (stances are fund / value / rot / sent); the schema must not
// require the old `tech` key — requiring it made parseGradesFile
// throw on every new-rule grades.json and silently froze the
// stored snapshot at the stale 09:34 ET Dec 10 partial-bar one.
// Zod strips unknown keys, so old 5-key snapshots still parse.
export const analystStancesSchema = z.object({
  fund: z.number(),
  value: z.number(),
  rot: z.number(),
  sent: z.number(),
});
export const lookthroughReasonsSchema = z.object({
  fund: z.string(),
  value: z.string(),
  rot: z.string(),
  sent: z.string(),
});
export const dailyGradeEntrySchema = z.object({
  ticker: z.string(),
  grade: z.string(),
  conviction: z.number(),
  stances: analystStancesSchema.nullable().default(null),
  vetoCap: z.string().nullable().default(null),
  // Look-through funds only (DRAM / SMH, 2026-12-17 — Ani: "Grade
  // DRAM by its holdings (look-through)", "same for smh"): the
  // grading run's own plain-language reasons and grade action,
  // carried verbatim so the detail strip explains the grade by
  // what the fund holds (with the graded coverage) instead of the
  // generic fund wording. Null for every other name — their strip
  // reasons stay composed from served facts as before.
  action: gradeActionSchema.nullable().default(null),
  lookthroughReasons: lookthroughReasonsSchema.nullable().default(null),
});

// ---------------------------------------------------------------------------
// Analyst REASONS (2026-12-09 audit fix — Ani: the old strip "is
// extremely bad… just some score that is jargon": "C · -0.55 · Fund
// +1 · Tech −1 · Val 0×3 · Rot 0 · Sent 0"). The strip no longer
// shows vote codes or the conviction number at all. Instead each
// analyst gets ONE plain-language reason sentence, composed here
// from facts the dashboard already serves — never from the stance
// number itself:
//   Fundamental — what the business is doing: the reported figures
//     of the last earnings release (revenue / gross margin / net
//     income, extracted by the tone reader from the EDGAR release),
//     falling back to the snapshot's revenue growth + net margin.
//   (No Technical leg: the technical analyst was removed from the
//     live grade by the 2026-12-10 test #101 adoption, so the
//     strip carries no technical reason either.)
//   Value — cheap or expensive versus peers: the name's EV / fwd
//     sales against the SAME peer average the detail view's peer
//     bars draw (the mean of the group's forward multiples).
//   Rotation — leading or lagging its basket: the name's trailing
//     1-month return against its peer basket's median 1-month
//     return (QQQ when the name sits in no basket).
//   Sentiment — what the last earnings release actually said: the
//     DeepSeek tone reader's own one-sentence summary of that
//     release, verbatim (length-capped), from the same tone files
//     the sentiment analyst reads.
// A leg with no data gets an honest no-data sentence — a reason is
// never invented. The grades and stances themselves are untouched:
// the dashboard still computes no grade; only the strip's wording
// changed.
// ---------------------------------------------------------------------------
export const toneReleaseFileSchema = z.object({
  records: z
    .array(
      z.object({
        reaction_date: z.string(),
        summary: z.string().nullable().default(null),
        revenue_usd_m: z.number().nullable().default(null),
        net_income_usd_m: z.number().nullable().default(null),
        gross_margin_pct: z.number().nullable().default(null),
      }),
    )
    .default([]),
});
export type ToneRecord = z.infer<typeof toneReleaseFileSchema>["records"][number];

// The tone record the current grades are based on: the latest
// release whose reaction date is on or before the daily run's
// close date — the sentiment analyst's own point-in-time rule.
export const analystReasonsSchema = z.object({
  fund: z.string(),
  value: z.string(),
  rot: z.string(),
  sent: z.string(),
  // The sentiment sentence's release date (the tone record's
  // reaction date, YYYY-MM-DD) — the client dates the quote with
  // it. Null when no release has been scored.
  sentDate: z.string().nullable(),
});
export type AnalystReasons = z.infer<typeof analystReasonsSchema>;

export const gradesSnapshotSchema = z.object({
  generatedAt: z.string().nullable(),
  latestClose: z.string().nullable(),
  lastReset: z.string().nullable(),
  nextReset: z.string().nullable(),
  // The daily run's per-name entries (grade, conviction, stances,
  // veto_cap) — see dailyGradeEntrySchema. `.default([])` keeps
  // snapshots stored before this field existed parseable; the read
  // paths re-sync once when it is empty.
  dailyGrades: z.array(dailyGradeEntrySchema).default([]),
  // The C5-V3 local grades (grades.json's daily_grades /
  // live_grades_informational blocks and their notes) are NOT part
  // of this record and are never served (2026-11-14 removal — Ani's
  // 2026-11-11 grade-source decision: Desk grades are the only
  // grades the dashboard serves or displays). The snapshot is kept
  // server-side as the record behind the earnings guard's name
  // blocks, the tone freshness and the reset state.
  // The snapshot's predicted-risk labelling: the note is rendered
  // verbatim with the benchmark grades view; riskError is null when the
  // builder computed risk fine. `.default(null)` keeps older snapshots
  // parseable.
  riskNote: z.string().nullable().default(null),
  riskAsOf: z.string().nullable().default(null),
  riskNextReset: z.string().nullable().default(null),
  riskError: z.string().nullable().default(null),
  resetEverySessions: z.number().nullable(),
  namesAtLastReset: z.array(gradeNameSchema),
  limitations: z.string().nullable(),
  // Completed-grades provenance (test #47): the engine label and the
  // DeepSeek tone freshness. `.default(...)` keeps snapshots stored
  // before the completed-grades adoption parseable.
  gradesEngine: z.string().nullable().default(null),
  toneStale: z.boolean().default(false),
  toneUpdatedAt: z.string().nullable().default(null),
  toneStatus: z.string().nullable().default(null),
  nameBlocks: z.record(z.string(), z.array(nameBlockSchema)).default({}),
  alsoInWindow: z.array(z.string()).default([]),
});
export type GradesSnapshot = z.infer<typeof gradesSnapshotSchema>;

// The raw grades.json shape (snake_case), exactly as the paper trade's
// grading job writes it. Parsed strictly at the boundary; anything else
// in the file is ignored, and a malformed file is dropped wholesale.
export const gradesFileSchema = z.object({
  generated_at: z.string().nullable().optional(),
  grades_engine: z.string().nullable().optional(),
  tone_stale: z.boolean().nullable().optional(),
  tone_updated_at: z.string().nullable().optional(),
  tone_status: z.string().nullable().optional(),
  latest_close: z.string().nullable().optional(),
  last_reset: z.string().nullable().optional(),
  next_reset_projected: z.string().nullable().optional(),
  // daily_grades IS parsed since 2026-12-09 — but only its grade /
  // conviction / stances / veto_cap fields, carried as the record
  // behind the detail view's analyst strip (the strip is additive to
  // the Desk grade, never a second grade display; the Desk-only rule
  // for grades themselves stands). live_grades_informational /
  // live_grades_note remain unparsed. Zod strips the rest.
  daily_grades: z
    .array(
      z.object({
        ticker: z.string(),
        grade: z.string(),
        conviction: z.number(),
        stances: analystStancesSchema.nullable().optional(),
        veto_cap: z.string().nullable().optional(),
        action: gradeActionSchema.nullable().optional(),
        reasons: lookthroughReasonsSchema.nullable().optional(),
        // Presence only: a lookthrough block marks a fund graded by
        // its holdings; its reasons/action are then carried through.
        lookthrough: z.record(z.string(), z.unknown()).nullable().optional(),
      }),
    )
    .optional(),
  signals_vs_paper: z.string().nullable().optional(),
  buy_sizes_note: z.string().nullable().optional(),
  risk_note: z.string().nullable().optional(),
  risk_as_of: z.string().nullable().optional(),
  risk_next_reset: z.string().nullable().optional(),
  risk_error: z.string().nullable().optional(),
  guard_state: z
    .object({
      active: z.boolean(),
      entry_blocked: z.boolean(),
      reasons: z.array(z.string()),
      clears: z.string().nullable().optional(),
      also_in_window: z.array(z.string()).optional(),
      name_blocks: z.record(z.string(), z.array(nameBlockFileSchema)).optional(),
      qqq_below_200d: z.boolean().nullable().optional(),
      note: z.string().nullable().optional(),
    })
    .nullable()
    .optional(),
  reset_every_sessions: z.number().nullable().optional(),
  names_at_last_reset: z.array(
    z.object({
      ticker: z.string(),
      grade: z.string(),
      conviction: z.number(),
      action: gradeActionSchema,
      size_shares: z.number().nullable().optional(),
      size_pct_account: z.number().nullable().optional(),
      paper_took_position: z.boolean().optional(),
      reason: z.string(),
      risk: gradeRiskFileSchema.nullable().optional(),
    }),
  ),
  a_list_at_last_reset: z.array(
    z.object({
      ticker: z.string(),
      grade: z.string(),
      conviction: z.number(),
      action: gradeActionSchema,
      paper_took_position: z.boolean().optional(),
      size_if_taken_pct_account: z.number().nullable().optional(),
      size_if_taken_shares: z.number().nullable().optional(),
      guard: z
        .object({
          entry_blocked: z.boolean(),
          reasons: z.array(z.string()),
          qqq_below_200d: z.boolean(),
          clears: z.string().nullable().optional(),
        })
        .nullable()
        .optional(),
      risk: gradeRiskFileSchema.nullable().optional(),
    }),
  ),
  limitations: z.string().nullable().optional(),
  paper: z
    .object({
      action_state: z.string(),
      next_action: z.string(),
      next_action_date: z.string().nullable().optional(),
      as_of: z.string().nullable().optional(),
      spy_leg: z.object({ shares: z.number(), pct_account: z.number() }),
      sleeve: z
        .object({
          ticker: z.string().nullable().optional(),
          shares: z.number().nullable().optional(),
          pct_account: z.number().nullable().optional(),
          entry_date: z.string().nullable().optional(),
          entry_px: z.number().nullable().optional(),
          current_px: z.number().nullable().optional(),
          unrealised_pct: z.number().nullable().optional(),
        })
        .nullable()
        .optional(),
      drawdown_pct: z.number().nullable().optional(),
      // The file's last_reset_action became an object ({date, action,
      // notes}) — a string-only schema silently failed the whole
      // grades parse and froze the cached snapshot (found 2026-12-09
      // verifying the analyst strip: snapshot stuck at the Nov 24
      // reset). Accept both shapes; the value is not displayed.
      last_reset_action: z
        .union([
          z.string(),
          z.object({
            date: z.string().nullish(),
            action: z.string().nullish(),
            notes: z.string().nullish(),
          }),
        ])
        .nullable()
        .optional(),
    })
    .nullable()
    .optional(),
});

export function parseGradesFile(content: string): GradesSnapshot | null {
  try {
    const raw = gradesFileSchema.parse(JSON.parse(content));
    const nameBlocks: Record<string, NameBlock[]> = {};
    const rawBlocks = raw.guard_state?.name_blocks ?? {};
    for (const [ticker, blocks] of Object.entries(rawBlocks)) {
      nameBlocks[ticker.toUpperCase()] = blocks.map((b) => ({
        earningsDate: b.earnings_date,
        windowStart: b.window_start,
        windowEnd: b.window_end,
        blockedNow: b.blocked_now,
        clears: b.clears ?? null,
      }));
    }
    return {
      generatedAt: raw.generated_at ?? null,
      latestClose: raw.latest_close ?? null,
      lastReset: raw.last_reset ?? null,
      nextReset: raw.next_reset_projected ?? null,
      dailyGrades: (raw.daily_grades ?? []).map((n) => ({
        ticker: n.ticker.toUpperCase(),
        grade: n.grade,
        conviction: n.conviction,
        stances: n.stances ?? null,
        vetoCap: n.veto_cap ?? null,
        action: n.lookthrough ? (n.action ?? null) : null,
        lookthroughReasons: n.lookthrough ? (n.reasons ?? null) : null,
      })),
      riskNote: raw.risk_note ?? null,
      riskAsOf: raw.risk_as_of ?? null,
      riskNextReset: raw.risk_next_reset ?? null,
      riskError: raw.risk_error ?? null,
      resetEverySessions: raw.reset_every_sessions ?? null,
      namesAtLastReset: raw.names_at_last_reset.map((n) => ({
        ticker: n.ticker,
        grade: n.grade,
        conviction: n.conviction,
        risk: mapGradeRisk(n.risk),
      })),
      limitations: raw.limitations ?? null,
      gradesEngine: raw.grades_engine ?? null,
      toneStale: raw.tone_stale ?? false,
      toneUpdatedAt: raw.tone_updated_at ?? null,
      toneStatus: raw.tone_status ?? null,
      nameBlocks,
      alsoInWindow: raw.guard_state?.also_in_window ?? [],
    };
  } catch {
    return null;
  }
}

