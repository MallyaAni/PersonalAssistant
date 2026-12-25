// Today strip composition, shared verbatim.
import { z } from "zod";
import { regimeOnOf } from "./strategy";
import { stripUnavailableWhy } from "./desk-doc";
import { todayET } from "./time";

export const RULE_CHANGE_ANNOTATIONS: { date: string; note: string; changes: { ticker: string; from: string; to: string }[] }[] = [
  {
    date: "2026-12-09",
    note: "grading rule changed",
    changes: [
      { ticker: "SNDK", from: "B", to: "A" },
      { ticker: "MU", from: "B", to: "A" },
      { ticker: "CRWV", from: "B", to: "A" },
    ],
  },
  {
    // Second rule change on the SAME Dec 9 close (adopted
    // 2026-12-10): the technical analyst was removed from the live
    // grade (test #101, Ani's direction). Ten names moved on the
    // rule alone. CRWV / MU / SNDK appear in both blocks — two
    // separate rule changes hit them on the same close (soft veto
    // B → A, then technical removal A → A+).
    date: "2026-12-09",
    note: "grading rule changed",
    changes: [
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
];

export const todaySchema = z.object({
  // why: plain-language factor(s) that changed (Ani approved
  // 2026-12-22), carried from the grade run; null/absent only on
  // older stored payloads.
  deskChanges: z.array(
    z.object({ ticker: z.string(), from: z.string(), to: z.string(), why: z.string().nullable().optional() }),
  ),
  // Grade crossings caused by a grading-rule change on the current
  // Desk snapshot's date (see RULE_CHANGE_ANNOTATIONS) — served so
  // the Today strip can show them labelled as rule changes even
  // where the re-baselined tracker no longer surfaces them as
  // changes at all. Empty on every other date.
  ruleChanges: z
    .array(z.object({ ticker: z.string(), from: z.string(), to: z.string(), note: z.string() }))
    .default([]),
  regimeLine: z.string().nullable(),
  // The full position line (shares + the settings note) — kept in the
  // payload as the record; since the 2026-12-06 wording purge the
  // main board renders only positionShares below.
  positionLine: z.string().nullable(),
  // The shares fragment alone ("IREN 8,514 sh") — the only part of
  // the position line the glance board renders.
  positionShares: z.string().nullable(),
});


export interface TodayInputs {
  desk: {
    latestChanges: { ticker: string; from: string; to: string; why?: string | null }[];
    deskAsOf: string | null;
  } | null;
  strategyTrack: {
    lastRegime: string | null;
    lastW: number | null;
    series?: readonly { riskOn: boolean }[] | null;
  } | null;
  irenSettings: { shares: number | null; note: string | null; noteUntil: string | null } | null;
  now?: Date;
}

export function buildToday({ desk, strategyTrack, irenSettings, now = new Date() }: TodayInputs): z.infer<typeof todaySchema> {
  let regimeLine: string | null = null;
  // Same shared derivation as the donut and buy gate: VOL with a
  // risk-on ledger row reads "Market strong", never a raw label that
  // contradicts the rotation donut beside it.
  const regimeOn = regimeOnOf(strategyTrack);
  if (regimeOn === false) regimeLine = "Market weak — rotation paused · 100% QQQ";
  else if (regimeOn === true)
    regimeLine = strategyTrack?.lastW != null ? `Market strong — rotation on · ${Math.round(strategyTrack.lastW * 100)}% in the leading group` : "Market strong — rotation on";
  else if (strategyTrack?.lastRegime) regimeLine = `Market state: ${strategyTrack.lastRegime}`;
  let positionLine: string | null = null;
  let positionShares: string | null = null;
  if (irenSettings) {
    const parts: string[] = [];
    if (irenSettings.shares != null) {
      positionShares = `IREN ${irenSettings.shares.toLocaleString("en-US", { maximumFractionDigits: 2 })} shares`;
      parts.push(positionShares);
    }
    const note = irenSettings.note?.trim() ? irenSettings.note.trim() : null;
    if (note != null && (irenSettings.noteUntil == null || todayET(now) <= irenSettings.noteUntil)) parts.push(note);
    if (parts.length > 0) positionLine = parts.join(" · ");
  }
  return {
    // Legacy changes with no real why carry none — Today shows
    // the change only, never unavailable wording.
    deskChanges: (desk?.latestChanges ?? []).map((c) => stripUnavailableWhy(c)),
    ruleChanges: RULE_CHANGE_ANNOTATIONS.filter((a) => desk?.deskAsOf != null && a.date === desk.deskAsOf).flatMap((a) =>
      a.changes.map((c) => ({ ...c, note: a.note })),
    ),
    regimeLine,
    positionLine,
    positionShares,
  };
}
