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


// Seeded settings rows (one code path): the artifact DB seeds IREN /
// QQQ / VIX on first run and SNDK later; share counts for held names
// come from current-holdings.json (the file of record), entry prices
// are Ani's recorded cost bases (IREN $19.2046 avg-cost blended
// after the Dec 14 buy; SNDK $82.85 Dec 15 re-entry lot — see
// position.ts). AVAV (1 sh) and IRE never appear
// as settings rows — IRE is a tag on IREN, AVAV is never shown.
export const IREN_ENTRY_PRICE = (8000 * ((8405 * 22.46 + 3595 * 11.5586) / 12000) + 109 * 19.97) / 8109;
export const SNDK_ENTRY_PRICE = 82.85;
export const IREN_SETTINGS_NOTE =
  "8,000 Individual + 109 HSA after Dec 14 buy of 3,595 @ ~$11.56 and Dec 15 sale of 4,000 · average cost ~$19.20 · IRAs hold 45,600 IRE (2× fund), no common shares · nearest price floor $11.21–$11.34 (tested 8 times, Dec 14) · $21 first sell target";
export const IREN_SETTINGS_NOTE_UNTIL = "2026-12-31";

export function seededSettings(args: { irenShares: number | null; sndkShares: number | null }): Settings[] {
  return [
    {
      ticker: "IREN",
      shares: args.irenShares,
      entryPrice: IREN_ENTRY_PRICE,
      levels: [
        { label: "Break-even — your average cost", price: IREN_ENTRY_PRICE, kind: "breakeven" },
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
      entryPrice: SNDK_ENTRY_PRICE,
      levels: [],
      note: null,
      noteUntil: null,
    },
  ];
}
