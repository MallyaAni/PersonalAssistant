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
export const IREN_SUPPORT_ZONE: Level = { label: "Support zone · full-history cluster · 6 touches", price: 14.95, priceHi: 16.09, kind: "support" };
// 647.05 is a single dated extreme (the Nov 5, 2026 low, 1 touch), NOT
// a zone — a zone carries two distinct edges. It is labelled and stored
// as the single it is (corrected 2026-11-25: it previously shipped as a
// "zone" whose high edge equalled its low edge).
export const QQQ_SUPPORT_ZONE: Level = { label: "Support — Nov 5, 2026 low · 1 touch (weak)", price: 647.05, kind: "support" };
export const QQQ_BEAR_ZONE: Level = { label: "Bear support zone · 6 touches", price: 591.33, priceHi: 610.15, kind: "support" };


// Seeded settings rows (one code path): the artifact DB seeds IREN /
// QQQ / VIX on first run and SNDK later; share counts for held names
// come from current-holdings.json (the file of record), entry prices
// are Ani's recorded cost bases (IREN $22.46 seed; SNDK $94.3867
// eConfirm-confirmed Dec 8, 2026). AVAV (1 sh) and IRE never appear
// as settings rows — IRE is a tag on IREN, AVAV is never shown.
export const IREN_ENTRY_PRICE = 22.46;
export const SNDK_ENTRY_PRICE = 94.3867;
export const IREN_SETTINGS_NOTE =
  "Plaid verified Nov 25: 8,514 common — 8,405 Individual @ $22.46 + 109 HSA @ $19.97 · IRAs hold 45,600 IRE (2× ETF), no common · support zone $14.95–$16.09 (full-history cluster, 6 touches) — close below $14.95 w/ vol → trim 15% ≈ 1,277 sh · a close inside the zone = tested, not broken";
export const IREN_SETTINGS_NOTE_UNTIL = "2026-12-31";

export function seededSettings(args: { irenShares: number | null; sndkShares: number | null }): Settings[] {
  return [
    {
      ticker: "IREN",
      shares: args.irenShares,
      entryPrice: IREN_ENTRY_PRICE,
      levels: [
        { label: "Break-even — his cost basis", price: 22.46, kind: "breakeven" },
        { label: "Support — Nov 5, 2026 low · 1 touch (weak)", price: 17.16, kind: "support" },
        IREN_SUPPORT_ZONE,
      ],
      note: IREN_SETTINGS_NOTE,
      noteUntil: IREN_SETTINGS_NOTE_UNTIL,
    },
    {
      ticker: "QQQ",
      shares: 400,
      entryPrice: null,
      levels: [QQQ_SUPPORT_ZONE, QQQ_BEAR_ZONE],
      note: null,
      noteUntil: null,
    },
    {
      ticker: "VIX",
      shares: null,
      entryPrice: null,
      levels: [{ label: "VIX ref (Nov 6 close)", price: 25.64, kind: "reference" }],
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
