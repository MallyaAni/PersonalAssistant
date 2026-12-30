// Seeded settings zone constants, shared verbatim.
import type { Level, Settings } from "./snapshot";

// ---------------------------------------------------------------------------
// Seeding of user-owned settings (once; never overwritten by refresh)
// ---------------------------------------------------------------------------
// The corrected zone levels from the 2026-11-18 level audit — shared
// by the first-run seed and the one-time live-row correction in
// ensureSeeds so the two can never drift apart. Provenance is stated
// in each label (Ani's rule: a level is a zone with its basis, or it
// is not a level).
export const IREN_SUPPORT_ZONE: Level = { label: "Price floor · tested 6 times over full history", price: 14.95, priceHi: 16.09, kind: "support" };
// 647.05 is a single dated extreme (the Nov 5, 2026 low, 1 touch), NOT
// a zone — a zone carries two distinct edges. It is labelled and stored
// as the single it is (corrected 2026-11-25: it previously shipped as a
// "zone" whose high edge equalled its low edge).
export const QQQ_SUPPORT_ZONE: Level = { label: "Price floor — Nov 5, 2026 low · tested once (weak)", price: 647.05, kind: "support" };
export const QQQ_BEAR_ZONE: Level = { label: "Lower price floor · tested 6 times", price: 591.33, priceHi: 610.15, kind: "support" };


// Seeded settings rows: share counts and entry prices come from the
// private holdings file via args — never hardcoded in this repo.
export const IREN_SETTINGS_NOTE = null;
export const IREN_SETTINGS_NOTE_UNTIL = null;

export function seededSettings(args: { irenShares: number | null; sndkShares: number | null; irenEntryPrice?: number | null; sndkEntryPrice?: number | null }): Settings[] {
  return [
    {
      ticker: "IREN",
      shares: args.irenShares,
      entryPrice: args.irenEntryPrice ?? null,
      levels: [
        ...(args.irenEntryPrice != null ? [{ label: "Break-even — your average cost", price: args.irenEntryPrice, kind: "breakeven" as const }] : []),
        { label: "Price floor — Nov 5, 2026 low · tested once (weak)", price: 17.16, kind: "support" },
        IREN_SUPPORT_ZONE,
      ],
      note: IREN_SETTINGS_NOTE,
      noteUntil: IREN_SETTINGS_NOTE_UNTIL,
    },
    {
      ticker: "QQQ",
      // No QQQ held (Dad's Rollover is 100% cash since Dec 1, 2026
      // Schwab read): shares null so the detail never claims a
      // holding. The old 400 seed rendered "You hold 400 sh".
      shares: null,
      entryPrice: null,
      levels: [QQQ_SUPPORT_ZONE, QQQ_BEAR_ZONE],
      note: null,
      noteUntil: null,
    },
    {
      ticker: "VIX",
      shares: null,
      entryPrice: null,
      levels: [{ label: "Fear index reference (Nov 6 close)", price: 25.64, kind: "reference" }],
      note: null,
      noteUntil: null,
    },
    {
      ticker: "SNDK",
      shares: args.sndkShares,
      entryPrice: args.sndkEntryPrice ?? null,
      levels: [],
      note: null,
      noteUntil: null,
    },
  ];
}
