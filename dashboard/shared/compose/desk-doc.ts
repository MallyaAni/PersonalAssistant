// Desk grade tracker assembly, shared verbatim.
import { z } from "zod";

export const deskChangeSchema = z.object({ from: z.string(), to: z.string(), date: z.string() });
export const deskDocSchema = z.object({
  capturedAt: z.string().nullable(),
  deskAsOf: z.string().nullable(),
  deskDisplay: z.string().nullable(),
  grades: z.record(z.string(), z.string()),
  lastChanges: z.record(z.string(), deskChangeSchema),
  latestChanges: z.array(z.object({ ticker: z.string(), from: z.string(), to: z.string() })),
  // Every recorded Desk grade change per ticker across the snapshot
  // history, oldest first. Optional so docs stored before this field
  // existed still parse — the read paths re-sync once when it is
  // absent; buildDeskDoc always writes it.
  transitions: z.record(z.string(), z.array(deskChangeSchema)).optional(),
  // Grade tenure: per ticker, the ET date (YYYY-MM-DD) of the earliest
  // snapshot in the current grade's unbroken run — the date the
  // current Desk grade began, within tracked history. A grade already
  // in place at the first tracked snapshot gets that snapshot's date:
  // tenure never claims more than the tracked span (tracking begins
  // with the 2026-11-11 baseline). Optional for the same stored-doc
  // reason as transitions; buildDeskDoc always writes it.
  gradeSince: z.record(z.string(), z.string()).optional(),
});
export type DeskDoc = z.infer<typeof deskDocSchema>;

export const deskFileSchema = z.object({
  captured_at: z.string(),
  desk_as_of: z.string().nullable().optional(),
  desk_display: z.string().nullable().optional(),
  grades: z.record(z.string(), z.string()),
});
export type DeskFileSnapshot = z.infer<typeof deskFileSchema>;

export function parseDeskFileSnapshot(content: string): DeskFileSnapshot | null {
  try {
    return deskFileSchema.parse(JSON.parse(content));
  } catch {
    return null;
  }
}

// The Desk's daily computation (grades.json `daily_grades`, the 16:10
// close run) grades the full watchlist universe — 54 names. Since
// 2026-11-24 the tracker files above are themselves written FROM that
// snapshot (latest.json's own `source` field says so, and its grades
// match daily_grades exactly for every name it carries), but the
// tracker still only carries its legacy 32-name universe — so a name
// the daily run grades A/A+ outside those 32 (CLS, graded A+ on
// 2026-11-25) never reached the board at all: no grade chip, no Today
// change, no buy-candidate row. This parser reads ONLY the daily
// grade rows + the run's close date out of grades.json, server-side,
// so buildDeskDoc can complete the Desk doc from the same single
// source. The rows are never served as a separate grade set — the
// board still shows exactly one grade per name: the Desk's.
export const dailyGradesFileSchema = z.object({
  latest_close: z.string().nullable().optional(),
  generated_at: z.string().nullable().optional(),
  daily_grades: z
    .array(
      z.object({
        ticker: z.string(),
        grade: z.string(),
        prior_grade: z.string().nullable().optional(),
      }),
    )
    .optional(),
});
export type DailyGrades = { asOf: string; generatedAt: string | null; rows: { ticker: string; grade: string; prior: string | null }[] };

export function parseDailyGrades(content: string): DailyGrades | null {
  try {
    const raw = dailyGradesFileSchema.parse(JSON.parse(content));
    if (!raw.latest_close || !raw.daily_grades) return null;
    return {
      asOf: raw.latest_close,
      generatedAt: raw.generated_at ?? null,
      rows: raw.daily_grades.map((r) => ({ ticker: r.ticker.toUpperCase(), grade: r.grade, prior: r.prior_grade ?? null })),
    };
  } catch {
    return null;
  }
}

// Assemble the ordered snapshot history (baseline first, then the
// appended jsonl lines, then latest.json), deduped by captured_at —
// latest.json IS the baseline until the tracker appends a newer
// snapshot, and a jsonl line may repeat the latest snapshot.
export function buildDeskDoc(
  latestContent: string,
  historyContent: string | null,
  baselineContent: string | null,
  daily: DailyGrades | null = null,
): DeskDoc | null {
  const latest = parseDeskFileSnapshot(latestContent);
  if (!latest) return null;
  const byCaptured = new Map<string, DeskFileSnapshot>();
  const put = (s: DeskFileSnapshot | null) => {
    if (s) byCaptured.set(s.captured_at, s);
  };
  put(baselineContent ? parseDeskFileSnapshot(baselineContent) : null);
  if (historyContent) {
    for (const line of historyContent.split(/\r?\n/)) {
      const t = line.trim();
      if (t) put(parseDeskFileSnapshot(t));
    }
  }
  put(latest);
  const snaps = [...byCaptured.values()].sort((a, b) => a.captured_at.localeCompare(b.captured_at));
  // Current grades / plan date come from the NEWEST snapshot in the
  // assembled history — in practice latest.json itself, since the
  // tracker rewrites it every run.
  const current = snaps[snaps.length - 1] ?? latest;
  const norm = (g: Record<string, string>): Record<string, string> => {
    const out: Record<string, string> = {};
    for (const [t, v] of Object.entries(g)) out[t.toUpperCase()] = v;
    return out;
  };
  const lastChanges: DeskDoc["lastChanges"] = {};
  const transitions: NonNullable<DeskDoc["transitions"]> = {};
  for (let i = 1; i < snaps.length; i++) {
    const prev = norm(snaps[i - 1]!.grades);
    const cur = norm(snaps[i]!.grades);
    const date = snaps[i]!.captured_at.slice(0, 10);
    for (const ticker of Object.keys(cur)) {
      const from = prev[ticker];
      const to = cur[ticker];
      if (from != null && to != null && from !== to) {
        lastChanges[ticker] = { from, to, date };
        (transitions[ticker] ??= []).push({ from, to, date });
      }
    }
  }
  const latestChanges: DeskDoc["latestChanges"] = [];
  if (snaps.length >= 2) {
    const prev = norm(snaps[snaps.length - 2]!.grades);
    const cur = norm(snaps[snaps.length - 1]!.grades);
    for (const ticker of Object.keys(cur).sort()) {
      const from = prev[ticker];
      const to = cur[ticker];
      if (from != null && to != null && from !== to) latestChanges.push({ ticker, from, to });
    }
  }
  // Grade tenure: walk the snapshot history backwards from the newest
  // snapshot while the name's grade stays at its current value; the
  // run's first snapshot date is when the current grade began (within
  // tracked history — a run reaching the first snapshot starts there,
  // never earlier). A snapshot where the name is absent breaks the
  // run like a different grade does: continuity is only claimed where
  // the history actually shows it.
  const gradeSince: NonNullable<DeskDoc["gradeSince"]> = {};
  const normSnaps = snaps.map((s) => norm(s.grades));
  const currentGrades = norm(current.grades);
  for (const ticker of Object.keys(currentGrades)) {
    const g = currentGrades[ticker];
    let start = normSnaps.length - 1;
    while (start > 0 && normSnaps[start - 1]![ticker] === g) start--;
    gradeSince[ticker] = snaps[start]!.captured_at.slice(0, 10);
  }
  // Fresher daily run wins (2026-12-08 audit fix): the tracker files
  // are written FROM this same daily computation, but on their own
  // evening cadence — when the 16:10 close run has landed and the
  // tracker has not yet re-captured it, the doc must not keep
  // serving the older snapshot's grades under the older date (Dec 8:
  // the run downgraded SNDK A+ → B at the close while the board
  // still showed A+ under "Desk grades · Dec 7"). When the daily
  // run's close date is strictly newer than the tracker's, the run
  // IS the current snapshot: its grades become current for every
  // name it carries; a name whose run grade differs from the shown
  // grade — with the run's own prior_grade matching the shown grade
  // (or the name new to the doc) — records its transition on the
  // run's date and starts its tenure there; and the run's changes
  // become the latest change set. The tracker history still supplies
  // every earlier transition and the tenure of unchanged names. When
  // the dates tie or the tracker is newer, the tracker stands
  // exactly as before.
  let effectiveAsOf = current.desk_as_of ?? null;
  let effectiveCapturedAt = current.captured_at;
  let latestChangesFinal = latestChanges;
  if (daily && daily.asOf > (current.desk_as_of ?? current.captured_at.slice(0, 10))) {
    const dailyChanges: DeskDoc["latestChanges"] = [];
    for (const row of daily.rows) {
      const shown = currentGrades[row.ticker];
      if (shown === row.grade) continue;
      if (row.prior != null && row.prior !== row.grade && (shown == null || row.prior === shown)) {
        const change = { from: row.prior, to: row.grade, date: daily.asOf };
        lastChanges[row.ticker] = change;
        (transitions[row.ticker] ??= []).push(change);
        gradeSince[row.ticker] = daily.asOf;
        dailyChanges.push({ ticker: row.ticker, from: row.prior, to: row.grade });
      } else {
        // The grade moved (or is new) but the run's stated prior
        // cannot anchor a transition against what the board showed —
        // take the run's grade, and claim no tenure for it rather
        // than invent a start date.
        delete gradeSince[row.ticker];
      }
      currentGrades[row.ticker] = row.grade;
    }
    dailyChanges.sort((a, b) => a.ticker.localeCompare(b.ticker));
    latestChangesFinal = dailyChanges;
    effectiveAsOf = daily.asOf;
    if (daily.generatedAt) effectiveCapturedAt = daily.generatedAt;
  }
  // Complete the doc from the daily computation for names the
  // tracker's 32-name universe does not carry (see parseDailyGrades):
  // same source, same run — the tracker copies these very grades for
  // the names it does carry. A merged name whose daily row shows a
  // prior grade different from today's changed on the daily run's own
  // close date: that transition is recorded (chart marker + last
  // change), joins the Today changes when the run's date is the doc's
  // capture date, and starts its tenure that day. A merged name whose
  // grade did not change gets NO gradeSince — when its grade began is
  // not in either file, and tenure is never invented.
  if (daily) {
    const captureDate = current.captured_at.slice(0, 10);
    for (const row of daily.rows) {
      if (row.ticker in currentGrades) continue;
      currentGrades[row.ticker] = row.grade;
      if (row.prior != null && row.prior !== row.grade) {
        const change = { from: row.prior, to: row.grade, date: daily.asOf };
        lastChanges[row.ticker] = change;
        (transitions[row.ticker] ??= []).push(change);
        gradeSince[row.ticker] = daily.asOf;
        if (daily.asOf === captureDate && !latestChanges.some((c) => c.ticker === row.ticker)) {
          latestChanges.push({ ticker: row.ticker, from: row.prior, to: row.grade });
        }
      }
    }
    latestChanges.sort((a, b) => a.ticker.localeCompare(b.ticker));
  }
  return {
    capturedAt: effectiveCapturedAt,
    deskAsOf: effectiveAsOf,
    deskDisplay: current.desk_display ?? null,
    grades: currentGrades,
    lastChanges,
    latestChanges: latestChangesFinal,
    transitions,
    gradeSince,
  };
}

