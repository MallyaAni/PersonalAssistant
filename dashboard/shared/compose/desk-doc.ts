// Desk grade tracker assembly, shared verbatim.
import { z } from "zod";
import { etParts } from "./time";

// why: plain-language factor(s) that changed vs the prior completed
// grade run (Ani approved 2026-12-22), computed at grade generation
// and carried verbatim — never derived here from today's reasons.
// Null/absent on older recorded changes whose prior factor data was
// not stored; those render as the grade change and date only, with
// no why clause (Ani, 2026-12-24/25: unavailable-why wording is an
// internal defect and must never reach a surface).
export const deskChangeSchema = z.object({
  from: z.string(),
  to: z.string(),
  date: z.string(),
  why: z.string().nullable().optional(),
});
export const deskDocSchema = z.object({
  capturedAt: z.string().nullable(),
  deskAsOf: z.string().nullable(),
  deskDisplay: z.string().nullable(),
  grades: z.record(z.string(), z.string()),
  lastChanges: z.record(z.string(), deskChangeSchema),
  latestChanges: z.array(
    z.object({ ticker: z.string(), from: z.string(), to: z.string(), why: z.string().nullable().optional() }),
  ),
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
  // The tracker snapshot's own universe (32 names). Names graded by
  // the daily run but absent here are "merged" names: their current
  // grade is completed from grades.json, and their grade history
  // comes from the completed-grades history file instead of tracker
  // snapshots (which never carried them). Optional for stored docs
  // written before this field; read paths re-sync once when absent.
  tracked: z.array(z.string()).optional(),
});
export type DeskDoc = z.infer<typeof deskDocSchema>;

// Legacy fallback wording older stored docs / source files may still
// carry for a change whose prior factor data was not stored. It is
// recognised only so it can be suppressed: it must never render.
// A legacy letters-only change shows old → new grade and its date,
// with no why clause, until factor data is recovered — never an
// invented why, never unavailable wording (Ani, 2026-12-24/25).
export const GRADE_CHANGE_WHY_UNAVAILABLE =
  "why unavailable — prior factor data wasn't stored";

// The why a surface may show: the real recorded why, or null when
// there is none (absent, blank, or the legacy unavailable fallback
// in any of its spellings). Every render/compose path that touches
// a grade-change why goes through this.
export function displayGradeChangeWhy(why: string | null | undefined): string | null {
  if (why == null) return null;
  const trimmed = why.trim();
  if (trimmed === "") return null;
  if (/^why unavailable\b/i.test(trimmed)) return null;
  if (/prior factor data wasn'?t stored/i.test(trimmed)) return null;
  return why;
}

// Pre-2026-12-22 changes carry no stored factor why (the why system
// started Dec 22). Where documented evidence explains a legacy
// change, annotate it here in compose — provenance below, frozen
// records untouched, never an invented factor why (Ani, 2026-12-25:
// "nvda doesnt show why it upgraded last"):
//  - 2026-12-09 close: soft-veto adoption, then technical-analyst
//    removal (test #101, adopted Dec 10) — crossings recorded in
//    rule_change_crossings.json; tracker snapshots first show them
//    dated Dec 10, so both dates match.
//  - 2026-12-15: per-ticker right-metric valuation went live in
//    grades at Ani's direction; 16 grades changed that day
//    (NVDA A → A+, META A+ → B, MU A+ → A among them). Factor-level
//    stances for that day were not stored, so the honest why is
//    the basis change itself.
//  - 2026-12-16/17: look-through fund grading adopted (DRAM/SMH).
// Anything else legacy keeps transition + date only.
export const LEGACY_RULE_CHANGE_ANNOTATIONS: {
  dates: string[];
  why: string;
  changes: { ticker: string; from: string; to: string }[];
}[] = [
  {
    dates: ["2026-12-09", "2026-12-10"],
    why: "grading rule changed",
    changes: [
      { ticker: "SNDK", from: "B", to: "A" },
      { ticker: "MU", from: "B", to: "A" },
      { ticker: "CRWV", from: "B", to: "A" },
      { ticker: "APLD", from: "C", to: "B" },
      { ticker: "COHR", from: "C", to: "B" },
      { ticker: "CORZ", from: "C", to: "B" },
      { ticker: "GOOGL", from: "B", to: "A" },
      { ticker: "IREN", from: "C", to: "B" },
      { ticker: "STX", from: "B", to: "A" },
      { ticker: "WDC", from: "B", to: "A" },
      { ticker: "CRWV", from: "A", to: "A+" },
      { ticker: "MU", from: "A", to: "A+" },
      { ticker: "SNDK", from: "A", to: "A+" },
    ],
  },
  {
    dates: ["2026-12-16", "2026-12-17"],
    why: "look-through grading adopted",
    changes: [
      { ticker: "DRAM", from: "C", to: "A" },
      { ticker: "SMH", from: "C", to: "B" },
    ],
  },
];

export function legacyChangeWhy(
  ticker: string,
  change: { from: string; to: string; date: string },
): string | null {
  if (change.date === "2026-12-15") return "valuation measure changed";
  for (const a of LEGACY_RULE_CHANGE_ANNOTATIONS) {
    if (!a.dates.includes(change.date)) continue;
    if (a.changes.some((c) => c.ticker === ticker && c.from === change.from && c.to === change.to))
      return a.why;
  }
  return null;
}

// Fill a missing why from documented legacy evidence only; a real
// recorded why always wins.
export function annotateLegacyWhy<T extends { from: string; to: string; date: string; why?: string | null }>(
  ticker: string,
  change: T,
): T {
  const stripped = stripUnavailableWhy(change);
  if (displayGradeChangeWhy(stripped.why)) return stripped;
  const why = legacyChangeWhy(ticker, stripped);
  return why ? { ...stripped, why } : stripped;
}

// Copy of a change record with any unavailable-why wording removed
// (the why key is dropped, not nulled, so the record reads exactly
// like a legacy letters-only change).
export function stripUnavailableWhy<T extends { why?: string | null }>(change: T): T {
  const why = displayGradeChangeWhy(change.why);
  if (why != null) return why === change.why ? change : { ...change, why };
  if (!("why" in change) || change.why == null) return change;
  const copy = { ...change };
  delete copy.why;
  return copy;
}

export const deskFileSchema = z.object({
  captured_at: z.string(),
  desk_as_of: z.string().nullable().optional(),
  desk_display: z.string().nullable().optional(),
  grades: z.record(z.string(), z.string()),
  // Frozen factor rows + explained changes, written by
  // grade_tracker_snapshot.py since the 2026-12-24 MU fix. The tracker
  // used to store letters only, so a change whose builder prior_grade
  // had been rewritten by an input revision (MU A captured Dec 23,
  // recomputed A+ Dec 24) reached the board with no why. Rows/changes
  // carry the why computed from the frozen prior capture; legacy
  // letters-only snapshots simply omit them and still parse.
  rows: z
    .record(
      z.string(),
      z.object({
        grade: z.string().nullable().optional(),
        prior_grade: z.string().nullable().optional(),
        grade_change_why: z.string().nullable().optional(),
      }),
    )
    .optional(),
  changes: z
    .array(
      z.object({
        ticker: z.string(),
        from: z.string(),
        to: z.string(),
        why: z.string().nullable().optional(),
      }),
    )
    .optional(),
});
export type DeskFileSnapshot = z.infer<typeof deskFileSchema>;

// The explained why a tracker snapshot recorded for one transition:
// the changes list first, then the frozen current row when its
// prior_grade anchors exactly this move. Null on legacy snapshots.
export function snapshotChangeWhy(
  snap: DeskFileSnapshot,
  ticker: string,
  from: string,
  to: string,
): string | null {
  const rec = (snap.changes ?? []).find(
    (c) => c.ticker.toUpperCase() === ticker && c.from === from && c.to === to,
  );
  const recWhy = displayGradeChangeWhy(rec?.why);
  if (recWhy) return recWhy;
  const row = snap.rows?.[ticker] ?? snap.rows?.[ticker.toLowerCase()];
  if (row?.grade_change_why && row.prior_grade === from && row.grade === to) {
    return displayGradeChangeWhy(row.grade_change_why);
  }
  return null;
}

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
        grade_change_why: z.string().nullable().optional(),
      }),
    )
    .optional(),
});
export type DailyGrades = {
  asOf: string;
  generatedAt: string | null;
  // True only when the run grades a COMPLETED close (see
  // isCompletedGradeRun). A provisional intraday run must never set
  // a current grade or record a transition.
  completed: boolean;
  rows: { ticker: string; grade: string; prior: string | null; why: string | null }[];
};

// ET wall-clock date + minutes for an ISO timestamp. Naive stamps
// (no offset) are already ET wall time in these files; offset/Z
// stamps convert through the ET formatter.
export function etDateMinutes(iso: string): { date: string; minutes: number } | null {
  const naive = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})/.exec(iso);
  if (naive && !/(Z|[+-]\d{2}:?\d{2})$/.test(iso.trim())) {
    return { date: naive[1]!, minutes: Number(naive[2]) * 60 + Number(naive[3]) };
  }
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const p = etParts(d);
  return { date: p.key, minutes: p.minutes };
}

// Completed-close test for a grades run (2026-12-15 META fix). The
// grading job can regenerate grades.json intraday off a partial bar
// (latest_close = today, generated before the 16:00 ET close): that
// grade is provisional — META printed B intraday, the completed
// 16:11 run restored A+, and the recorded A+ → B transition kept
// showing B. A run is completed when it was generated after the
// close it grades: generated on a later ET date than latest_close
// (the morning run grading yesterday), or on the same ET date at or
// after the 16:00 close (the 16:11 EOD run). A missing generated_at
// cannot prove provisional, so it stands as completed (legacy files
// and fixtures); a generated date BEFORE latest_close is impossible
// for a completed close and is provisional.
export function isCompletedGradeRun(generatedAt: string | null | undefined, asOf: string | null | undefined): boolean {
  if (!generatedAt || !asOf) return true;
  const gen = etDateMinutes(generatedAt);
  if (!gen) return true;
  if (gen.date > asOf) return true;
  if (gen.date < asOf) return false;
  return gen.minutes >= 960; // 16:00 ET close
}

export function parseDailyGrades(content: string): DailyGrades | null {
  try {
    const raw = dailyGradesFileSchema.parse(JSON.parse(content));
    if (!raw.latest_close || !raw.daily_grades) return null;
    return {
      asOf: raw.latest_close,
      generatedAt: raw.generated_at ?? null,
      completed: isCompletedGradeRun(raw.generated_at, raw.latest_close),
      rows: raw.daily_grades.map((r) => ({
        ticker: r.ticker.toUpperCase(),
        grade: r.grade,
        prior: r.prior_grade ?? null,
        why: displayGradeChangeWhy(r.grade_change_why),
      })),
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
  dailyInput: DailyGrades | null = null,
): DeskDoc | null {
  // Provisional intraday grades are ignored wholesale: they set no
  // current grade and record no transition (2026-12-15 META fix).
  // Only a completed grades.json snapshot is a grade source.
  const daily = dailyInput?.completed ? dailyInput : null;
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
  const allSnaps = [...byCaptured.values()].sort((a, b) => a.captured_at.localeCompare(b.captured_at));
  // A tracker snapshot captured before the close of the very date it
  // grades (desk_as_of == capture ET date, captured before 16:00 ET)
  // is a provisional intraday capture — it must not set the current
  // grade or record a transition either. Snapshots grading an
  // earlier close (the evening capture, a midday re-capture of
  // yesterday) are completed. If every snapshot is provisional there
  // is no completed record to prefer, so the history stands.
  const completedSnaps = allSnaps.filter((s) => {
    const cap = etDateMinutes(s.captured_at);
    const asOf = s.desk_as_of ?? cap?.date ?? s.captured_at.slice(0, 10);
    return !(cap && cap.date === asOf && cap.minutes < 960);
  });
  const snaps = completedSnaps.length > 0 ? completedSnaps : allSnaps;
  // Current grades / plan date come from the NEWEST snapshot in the
  // assembled history — in practice latest.json itself, since the
  // tracker rewrites it every run.
  const current = snaps[snaps.length - 1] ?? latest;
  const norm = (g: Record<string, string>): Record<string, string> => {
    const out: Record<string, string> = {};
    for (const [t, v] of Object.entries(g)) out[t.toUpperCase()] = v;
    return out;
  };
  // Why lookup for a transition recorded at snaps[i]: that snapshot's
  // own frozen rows/changes first, then any same-desk_as_of re-capture
  // (the 2026-12-24 rows-upgrade line appended after the letters-only
  // capture carries MU's why for the transition the earlier line
  // recorded without one).
  const whyFor = (i: number, ticker: string, from: string, to: string): string | null => {
    const direct = snapshotChangeWhy(snaps[i]!, ticker, from, to);
    if (direct) return direct;
    const asOf = snaps[i]!.desk_as_of;
    if (!asOf) return null;
    for (const s of snaps) {
      if (s.desk_as_of !== asOf) continue;
      const why = snapshotChangeWhy(s, ticker, from, to);
      if (why) return why;
    }
    return null;
  };
  const lastChanges: DeskDoc["lastChanges"] = {};
  const transitions: NonNullable<DeskDoc["transitions"]> = {};
  for (let i = 1; i < snaps.length; i++) {
    const prev = norm(snaps[i - 1]!.grades);
    const cur = norm(snaps[i]!.grades);
    const date = etDateMinutes(snaps[i]!.captured_at)?.date ?? snaps[i]!.captured_at.slice(0, 10);
    for (const ticker of Object.keys(cur)) {
      const from = prev[ticker];
      const to = cur[ticker];
      if (from != null && to != null && from !== to) {
        const why = whyFor(i, ticker, from, to);
        const change = why ? { from, to, date, why } : { from, to, date };
        lastChanges[ticker] = change;
        (transitions[ticker] ??= []).push(change);
      }
    }
  }
  const latestChanges: DeskDoc["latestChanges"] = [];
  if (snaps.length >= 2) {
    // Compare against the last snapshot of an EARLIER desk_as_of, so a
    // same-date re-capture (rows upgrade) does not erase the day's
    // changes from the latest set.
    const curIdx = snaps.length - 1;
    const curAsOf = snaps[curIdx]!.desk_as_of;
    let prevIdx = curIdx - 1;
    while (prevIdx > 0 && curAsOf && snaps[prevIdx]!.desk_as_of === curAsOf) prevIdx--;
    const prev = norm(snaps[prevIdx]!.grades);
    const cur = norm(snaps[curIdx]!.grades);
    for (const ticker of Object.keys(cur).sort()) {
      const from = prev[ticker];
      const to = cur[ticker];
      if (from != null && to != null && from !== to) {
        const why = whyFor(curIdx, ticker, from, to);
        latestChanges.push(why ? { ticker, from, to, why } : { ticker, from, to });
      }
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
    gradeSince[ticker] = etDateMinutes(snaps[start]!.captured_at)?.date ?? snaps[start]!.captured_at.slice(0, 10);
  }
  // Completed grades.json is the sole source of truth for the
  // current grade (2026-12-08 fresher-run fix, strengthened
  // 2026-12-15): the tracker files are written FROM this same daily
  // computation, but on their own evening cadence — when the 16:11
  // close run has landed and the tracker has not yet re-captured it,
  // the doc must not keep serving the older snapshot's grades under
  // the older date (Dec 8: the run downgraded SNDK A+ → B at the
  // close while the board still showed A+ under "Desk grades ·
  // Dec 7"). So whenever the completed run's close date is at least
  // the tracker's, the run IS the current snapshot: its grades
  // become current for every name it carries, even on a tie (a
  // same-date tracker capture that disagrees with the completed run
  // is the stale copy, never the other way round). A name whose
  // prior_grade differs changed on the run's close date: that
  // transition is recorded once (the tracker history may already
  // carry it) and joins the latest change set. A grade that moved
  // with no anchoring prior takes the run's grade with no tenure
  // claim rather than an invented start date. The tracker history
  // still supplies every earlier transition and the tenure of
  // unchanged names; a tracker newer than the run stands as before.
  let effectiveAsOf = current.desk_as_of ?? null;
  let effectiveCapturedAt = current.captured_at;
  let latestChangesFinal = latestChanges;
  const trackerAsOf = current.desk_as_of ?? etDateMinutes(current.captured_at)?.date ?? current.captured_at.slice(0, 10);
  if (daily && daily.asOf >= trackerAsOf) {
    const dailyChanges: DeskDoc["latestChanges"] = [];
    for (const row of daily.rows) {
      const shown = currentGrades[row.ticker];
      const changed = row.prior != null && row.prior !== row.grade;
      if (changed) {
        // No real why (legacy letters-only change): the record
        // carries no why at all — surfaces show the change and
        // date only, never unavailable wording.
        const why = displayGradeChangeWhy(row.why);
        dailyChanges.push(
          why
            ? { ticker: row.ticker, from: row.prior!, to: row.grade, why }
            : { ticker: row.ticker, from: row.prior!, to: row.grade },
        );
        const recorded = (transitions[row.ticker] ?? []).find(
          (c) => c.date === daily.asOf && c.from === row.prior && c.to === row.grade,
        );
        if (recorded) {
          // The tracker recorded the move without a why; the daily
          // run's factor comparison is the same change's why.
          if (why && !displayGradeChangeWhy(recorded.why)) recorded.why = why;
          if (
            lastChanges[row.ticker]?.date === daily.asOf &&
            !displayGradeChangeWhy(lastChanges[row.ticker]?.why)
          )
            lastChanges[row.ticker] = recorded;
        } else if (shown == null || shown === row.prior || shown === row.grade) {
          const change = why
            ? { from: row.prior!, to: row.grade, date: daily.asOf, why }
            : { from: row.prior!, to: row.grade, date: daily.asOf };
          lastChanges[row.ticker] = change;
          (transitions[row.ticker] ??= []).push(change);
          gradeSince[row.ticker] = daily.asOf;
        }
      }
      if (shown !== row.grade) {
        if (!changed || (shown != null && shown !== row.prior)) delete gradeSince[row.ticker];
        currentGrades[row.ticker] = row.grade;
      }
    }
    dailyChanges.sort((a, b) => a.ticker.localeCompare(b.ticker));
    if (daily.asOf > trackerAsOf) {
      latestChangesFinal = dailyChanges;
    } else {
      // Same-date tie: keep tracker changes the run does not name
      // (names outside the daily universe), daily rows win per name.
      const named = new Set(dailyChanges.map((c) => c.ticker));
      latestChangesFinal = [
        ...dailyChanges,
        ...latestChanges.filter((c) => !named.has(c.ticker)).map((c) => stripUnavailableWhy(c)),
      ].sort((a, b) =>
        a.ticker.localeCompare(b.ticker),
      );
    }
    effectiveAsOf = daily.asOf;
    if (daily.generatedAt) {
      const gen = etDateMinutes(daily.generatedAt);
      const cap = etDateMinutes(current.captured_at);
      if (!gen || !cap || gen.date > cap.date || (gen.date === cap.date && gen.minutes >= cap.minutes)) {
        effectiveCapturedAt = daily.generatedAt;
      }
    }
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
    const captureDate = etDateMinutes(current.captured_at)?.date ?? current.captured_at.slice(0, 10);
    for (const row of daily.rows) {
      if (row.ticker in currentGrades) continue;
      currentGrades[row.ticker] = row.grade;
      if (row.prior != null && row.prior !== row.grade) {
        const why = displayGradeChangeWhy(row.why);
        const change = why
          ? { from: row.prior, to: row.grade, date: daily.asOf, why }
          : { from: row.prior, to: row.grade, date: daily.asOf };
        lastChanges[row.ticker] = change;
        (transitions[row.ticker] ??= []).push(change);
        gradeSince[row.ticker] = daily.asOf;
        if (daily.asOf === captureDate && !latestChanges.some((c) => c.ticker === row.ticker)) {
          latestChanges.push(
            why
              ? { ticker: row.ticker, from: row.prior, to: row.grade, why }
              : { ticker: row.ticker, from: row.prior, to: row.grade },
          );
        }
      }
    }
    latestChanges.sort((a, b) => a.ticker.localeCompare(b.ticker));
  }
  return reconcileDeskDoc({
    capturedAt: effectiveCapturedAt,
    deskAsOf: effectiveAsOf,
    deskDisplay: current.desk_display ?? null,
    grades: currentGrades,
    lastChanges,
    latestChanges: latestChangesFinal,
    transitions,
    gradeSince,
    tracked: Object.keys(norm(current.grades)).sort(),
  });
}

// The Desk tracker baseline capture date. Tracker transitions are
// the grade history from this date on for tracked names; before it
// (and for merged names at any date) the completed-grades history
// file is the record — see deriveHistoryGradeChanges in markers.ts.
export const DESK_BASELINE_DATE = "2026-11-11";


// Reconcile a Desk doc against its own current (completed) grades
// (2026-12-15 META fix). The failure: an intraday provisional run
// recorded META A+ → B on Dec 15; the completed 16:11 run restored
// A+ with prior A+, so no return transition was ever recorded, and
// history accumulation kept serving the B as the last change and a
// chart marker while every current-grade surface said A+. Rules:
//  - A tail transition dated on/after the doc's as-of date whose
//    `to` is not the current grade is a same-day provisional
//    excursion the completed grade superseded — remove it (looping,
//    so A+ → B → C same-day flips unwind fully).
//  - A tail transition FROM the current grade to another grade,
//    dated after the current grade's tenure start, with no later
//    transition back, is the same excursion discovered a day late
//    — remove it. A genuine change away followed by a recorded
//    change back ends at the current grade and is untouched; a
//    genuine change away whose return started a new tenure
//    (gradeSince after it) is untouched too.
//  - lastChanges / latestChanges only ever name a change INTO the
//    current grade: lastChanges[t].to === grades[t] for every
//    ticker, always. A last change that fails that is dropped, and
//    the last surviving transition into the current grade takes
//    its place when there is one.
// Older genuine transitions stay in the chart history even when the
// grade has since moved on — only the contradictory tail goes.
// Undefined transitions/gradeSince (docs stored before those
// fields) stay undefined so the read paths still re-sync once.
export function reconcileDeskDoc(doc: DeskDoc): DeskDoc {
  const grades = doc.grades;
  const popped = new Set<string>();
  let transitions: DeskDoc["transitions"];
  if (doc.transitions !== undefined) {
    transitions = {};
    for (const [ticker, list] of Object.entries(doc.transitions)) {
      const current = grades[ticker];
      // Stored legacy docs may carry unavailable-why wording;
      // strip it here so no served doc ever contains it.
      const kept = list.map((c) => annotateLegacyWhy(ticker, c)).sort((a, b) => a.date.localeCompare(b.date));
      while (kept.length > 0 && current != null) {
        const last = kept[kept.length - 1]!;
        if (last.to === current) break;
        const sameDay = doc.deskAsOf != null && last.date >= doc.deskAsOf;
        const since = doc.gradeSince?.[ticker];
        const excursion = last.from === current && since != null && last.date > since;
        if (!sameDay && !excursion) break;
        kept.pop();
        popped.add(ticker);
      }
      if (kept.length > 0) transitions[ticker] = kept;
    }
  }
  const lastChanges: DeskDoc["lastChanges"] = {};
  for (const [ticker, change] of Object.entries(doc.lastChanges)) {
    if (grades[ticker] != null && change.to === grades[ticker]) lastChanges[ticker] = annotateLegacyWhy(ticker, change);
  }
  if (transitions) {
    for (const [ticker, list] of Object.entries(transitions)) {
      const last = list[list.length - 1];
      if (last && last.to === grades[ticker] && (!lastChanges[ticker] || last.date >= lastChanges[ticker]!.date)) {
        lastChanges[ticker] = last;
      }
    }
  }
  const latestChanges: DeskDoc["latestChanges"] = doc.latestChanges
    .filter((c) => grades[c.ticker] == null || c.to === grades[c.ticker])
    .map((c) => {
      if (!doc.deskAsOf) return stripUnavailableWhy(c);
      const { date: _date, ...annotated } = annotateLegacyWhy(c.ticker, { ...c, date: doc.deskAsOf });
      return annotated;
    });
  let gradeSince: DeskDoc["gradeSince"];
  if (doc.gradeSince !== undefined) {
    gradeSince = { ...doc.gradeSince };
    for (const ticker of popped) {
      // Tenure that predates the excursion stands (META's A+ tenure
      // never actually broke). Tenure claimed from the excursion
      // date itself resets to the last surviving transition into
      // the current grade, or is dropped rather than invented.
      if (doc.deskAsOf != null && gradeSince[ticker] != null && gradeSince[ticker]! >= doc.deskAsOf) {
        const list = transitions?.[ticker] ?? [];
        const last = list[list.length - 1];
        if (last && last.to === grades[ticker]) gradeSince[ticker] = last.date;
        else delete gradeSince[ticker];
      }
    }
  }
  return { ...doc, transitions, lastChanges, latestChanges, gradeSince };
}

// Accumulate grade history across syncs (2026-12-15 fix). A merged
// name's transition is visible to buildDeskDoc only on the one run
// whose prior_grade differs — the next day's rebuild, from tracker
// snapshots that never carried the name plus a daily run whose
// prior now equals its grade, silently dropped the transition and
// its tenure start, so 24 graded names could never show a grade
// history (CLS A+ showed no change, no tenure, no chart chip).
// Merging the previously stored doc's transitions / gradeSince into
// each fresh doc makes recorded history persist; current grades,
// dates and the latest change set always come from the fresh doc,
// so accumulation can never resurrect a stale grade. Both surfaces
// apply this same merge (artifact: its stored doc; desk builder:
// the previous published snapshot's doc).
export function mergeDeskHistory(prev: DeskDoc | null, next: DeskDoc): DeskDoc {
  if (!prev) return reconcileDeskDoc(next);
  const transitions: NonNullable<DeskDoc["transitions"]> = {};
  const tickers = new Set([
    ...Object.keys(prev.transitions ?? {}),
    ...Object.keys(next.transitions ?? {}),
  ]);
  for (const ticker of tickers) {
    const seen = new Map<string, { from: string; to: string; date: string; why?: string | null }>();
    const merged: { from: string; to: string; date: string; why?: string | null }[] = [];
    // A transition recorded on the previous doc's own as-of date
    // whose `to` the fresh completed grade contradicts, with no
    // later fresh transition explaining a move back, was a
    // provisional excursion the completed run superseded (META
    // A+ → B intraday Dec 15, completed A+ that evening) — it is
    // not accumulated. A genuine move away followed by a recorded
    // move back has that later transition and survives.
    const nextList = next.transitions?.[ticker] ?? [];
    const prevList = (prev.transitions?.[ticker] ?? []).filter((c) => {
      const suspect =
        prev.deskAsOf != null &&
        c.date >= prev.deskAsOf &&
        next.grades[ticker] != null &&
        c.to !== next.grades[ticker] &&
        (next.deskAsOf == null || next.deskAsOf >= c.date) &&
        !nextList.some((n) => n.date > c.date);
      return !suspect;
    });
    for (const c of [...prevList, ...nextList]) {
      const key = `${c.date}|${c.from}|${c.to}`;
      const existing = seen.get(key);
      if (existing) {
        // Same recorded change seen again with its why now known
        // (tracker first, daily run second) — keep the why.
        const realWhy = displayGradeChangeWhy(c.why);
        if (!displayGradeChangeWhy(existing.why) && realWhy) existing.why = realWhy;
        continue;
      }
      const copy = stripUnavailableWhy({ ...c });
      seen.set(key, copy);
      merged.push(copy);
    }
    merged.sort((a, b) => a.date.localeCompare(b.date));
    if (merged.length > 0) transitions[ticker] = merged;
  }
  const lastChanges: DeskDoc["lastChanges"] = { ...next.lastChanges };
  for (const [ticker, list] of Object.entries(transitions)) {
    const last = list[list.length - 1];
    if (last && last.to === next.grades[ticker] && (!lastChanges[ticker] || last.date >= lastChanges[ticker]!.date)) {
      lastChanges[ticker] = last;
    }
  }
  const gradeSince: NonNullable<DeskDoc["gradeSince"]> = { ...(next.gradeSince ?? {}) };
  for (const [ticker, grade] of Object.entries(next.grades)) {
    if (gradeSince[ticker]) continue;
    // Carry the tenure start while the grade it belongs to still
    // holds; a changed grade starts at its recorded transition.
    if (prev.grades[ticker] === grade && prev.gradeSince?.[ticker]) {
      gradeSince[ticker] = prev.gradeSince[ticker]!;
    } else {
      const list = transitions[ticker] ?? [];
      const last = list[list.length - 1];
      if (last && last.to === grade) gradeSince[ticker] = last.date;
    }
  }
  return reconcileDeskDoc({
    ...next,
    transitions,
    lastChanges,
    gradeSince,
    tracked: next.tracked ?? prev.tracked,
  });
}

