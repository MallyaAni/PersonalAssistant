// Pure marker placement (no zod) — safe for the client bundle.
// Collapse duplicate period keys, keeping the LAST bar for a key (the
// in-progress period bar carries the freshest OHLC). Input sorted by
// date. This is the weekly/monthly marker fix: without it the chart's
// categorical scale holds the period key twice and marker x-lookups
// miss, while daily bars (unique dates) rendered fine.
export function dedupePeriodBars<T extends { date: string }>(bars: T[]): T[] {
  const out: T[] = [];
  for (const b of bars) {
    if (out.length > 0 && out[out.length - 1]!.date === b.date) out[out.length - 1] = b;
    else out.push(b);
  }
  return out;
}

// Resolve each marker onto daily / weekly / monthly bars by period
// containment. Weekly bars keyed by Monday, monthly by month start.
export function resolveMarkerBars<M extends { date: string }>(
  markers: M[],
  daily: { date: string }[],
  weekly: { date: string }[],
  monthly: { date: string }[],
): (M & { barDate: string | null; weekBarDate: string | null; monthBarDate: string | null })[] {
  const dailyDates = new Set(daily.map((b) => b.date));
  return markers.map((m) => {
    let weekBarDate: string | null = null;
    for (const wb of weekly) {
      if (wb.date <= m.date) weekBarDate = wb.date;
      else break;
    }
    if (weekBarDate != null) {
      const end = new Date(`${weekBarDate}T12:00:00Z`);
      end.setUTCDate(end.getUTCDate() + 6);
      if (m.date > end.toISOString().slice(0, 10)) weekBarDate = null;
    }
    let monthBarDate: string | null = null;
    for (const mb of monthly) {
      if (mb.date.slice(0, 7) === m.date.slice(0, 7)) {
        monthBarDate = mb.date;
        break;
      }
      // Marker month with no candle (series starts later / gap):
      // align x to the nearest period bar at-or-before the marker
      // month so the chip sits on a real candle, never floating.
      if (mb.date.slice(0, 7) < m.date.slice(0, 7)) monthBarDate = mb.date;
    }
    return { ...m, barDate: dailyDates.has(m.date) ? m.date : null, weekBarDate, monthBarDate };
  });
}

// 15m placement: marker date -> first intraday bar of that ET date.
// Bars carry ISO ts; etDateKey maps ts -> ET YYYY-MM-DD. Markers whose
// date is outside the intraday window resolve to null (not shown).
export function intradayMarkerBarKey(
  markerDate: string,
  bars: { ts: string }[],
  etDateKey: (ts: string) => string,
): string | null {
  for (const b of bars) {
    if (etDateKey(b.ts) === markerDate) return b.ts;
  }
  return null;
}

// ---------------------------------------------------------------------------
// Grade chips on every timeframe (Ani, Dec 31, 2026: "IREN monthly 2022 no
// grade shown", "grade drops visible MU B/C"). Rules, the same for daily,
// weekly and monthly and for both pages:
// 1. A chip stands only where the grade became a new one. The first grade
//    counts: before it there was none.
// 2. The first bar in view carries the grade in force there, drawn paler, or
//    a window in which nothing changed would show no grade at all.
// 3. One bar can hold several changes. It shows the last grade, and also the
//    lowest and the highest on the way when they lie outside both ends:
//    A, C, B within a month reads C then B, never B alone.
// 4. Chips never overlap. The first grade and the newest one always stand.
//    Then a drop to B or C goes before a rise, and a rise before a step
//    between A and A+, which may use two rows only: both say the same thing.
//    What finds no room is counted, never silently dropped, and appears on
//    zooming in.
// ---------------------------------------------------------------------------
export type GradeStep = { date: string; type: string; grade: string | null; gradeLabel: string | null; fromGrade: string | null };
export type BarSteps<S> = { barDate: string; before: string | null; steps: S[]; shown: S[]; opening: boolean };

const GRADE_RANK: Record<string, number> = { C: 0, B: 1, A: 2, "A+": 3 };
export const gradeRank = (g: string | null | undefined): number => (g == null ? -1 : (GRADE_RANK[g] ?? 0));
export const newGradeOf = (s: { grade: string | null; gradeLabel: string | null }): string => s.gradeLabel ?? s.grade ?? "";

// The grade in force on a date: that of the last change on or before it.
export function gradeOn(steps: { date: string; grade: string | null; gradeLabel: string | null }[], date: string): string | null {
  let g: string | null = null;
  for (const s of steps) {
    if (s.date > date) break;
    g = newGradeOf(s) || g;
  }
  return g;
}

// The bar a date belongs to when it has none of its own: the next one, the
// last one for a date newer than the chart, none for a date before it.
export function barAtOrNext(date: string, bars: { date: string }[]): string | null {
  if (bars.length === 0 || date < bars[0]!.date) return null;
  return (bars.find((b) => b.date >= date) ?? bars[bars.length - 1]!).date;
}

// Rule 3. `before` is the grade the bar opened with, null when there was none.
export function foldSteps<S extends { grade: string | null; gradeLabel: string | null }>(before: string | null, steps: S[]): S[] {
  if (steps.length < 2) return steps;
  const last = steps[steps.length - 1]!;
  const end = gradeRank(newGradeOf(last));
  const start = before == null ? end : gradeRank(before);
  let low: S | null = null;
  let high: S | null = null;
  for (const s of steps.slice(0, -1)) {
    const r = gradeRank(newGradeOf(s));
    if (r < Math.min(start, end) && (low == null || r <= gradeRank(newGradeOf(low)))) low = s;
    if (r > Math.max(start, end) && (high == null || r >= gradeRank(newGradeOf(high)))) high = s;
  }
  return steps.filter((s) => s === low || s === high || s === last);
}

// All changes of a name, bar by bar, for one timeframe. `steps` sorted by
// date, each with the bar it falls on (null = before the first bar).
export function gradeStepsByBar<S extends GradeStep>(steps: (S & { barDate: string | null })[], bars: { date: string }[]): BarSteps<S>[] {
  const first = bars[0]?.date;
  if (first == null || steps.length === 0) return [];
  const out: BarSteps<S>[] = [];
  let before: string | null = null;
  let last: S | null = null;
  for (const s of steps) {
    if (s.barDate == null) {
      if (out.length === 0) last = s;                    // older than this chart
      before = newGradeOf(s) || before;
      continue;
    }
    if (last != null && out.length === 0 && s.barDate !== first)
      out.push({ barDate: first, before: null, steps: [last], shown: [last], opening: true });
    const cur = out[out.length - 1];
    if (cur && cur.barDate === s.barDate && !cur.opening) cur.steps.push(s);
    else out.push({ barDate: s.barDate, before, steps: [s], shown: [], opening: false });
    before = newGradeOf(s) || before;
  }
  if (out.length === 0 && last != null) out.push({ barDate: first, before: null, steps: [last], shown: [last], opening: true });
  for (const b of out) if (!b.opening) b.shown = foldSteps(b.before, b.steps);
  return out;
}

export type ChipSize = { h: number; gap: number; width: (grade: string) => number };
export type PlacedChips<S> = { bar: BarSteps<S>; cx: number; level: number };

// Rows a chip may climb to: first and newest grade, drop, rise, A to A+.
export const CHIP_ROWS = [6, 6, 5, 2] as const;

// Rule 4. A bar's chips stand on one another, first at the bottom, last on
// top, and move up together until nothing is in the way. `newest` is the bar
// of the grade in force today, if it is in view.
export function placeChips<S extends GradeStep>(
  bars: { bar: BarSteps<S>; cx: number }[],
  size: ChipSize,
  range: [number, number],
  newest: string | null = null,
  rows: readonly [number, number, number, number] = CHIP_ROWS,
): { placed: PlacedChips<S>[]; hidden: BarSteps<S>[] } {
  const urgency = (b: BarSteps<S>): number => {
    if (b.before == null || b.barDate === newest) return 0;
    const lowest = Math.min(...b.shown.map((s) => gradeRank(newGradeOf(s))));
    if (lowest < gradeRank(b.before) && lowest < 2) return 1;      // a drop to B or C
    if (gradeRank(b.before) < 2 && lowest >= 2) return 2;          // back to A or A+
    return lowest < 2 ? 2 : 3;                           // C to B, or a step between A and A+
  };
  const order = bars.map((b, i) => ({ ...b, i, u: urgency(b.bar) })).sort((a, b) => a.u - b.u || b.i - a.i);
  const taken: [number, number][][] = Array.from({ length: Math.max(...rows) }, () => []);
  const placed: (PlacedChips<S> & { i: number })[] = [];
  const hidden: { bar: BarSteps<S>; i: number }[] = [];
  for (const b of order) {
    const w = Math.max(...b.bar.shown.map((s) => size.width(newGradeOf(s))));
    const cx = Math.min(Math.max(b.cx, range[0] + w / 2 + 1), Math.max(range[1] - w / 2 - 1, range[0] + w / 2 + 1));
    const n = b.bar.shown.length;
    let level = -1;
    for (let l = 0; l + n <= Math.max(rows[b.u]!, n) && level < 0; l++) {
      const free = b.bar.shown.every((_, k) => taken[l + k]!.every(([a, z]) => cx + w / 2 + size.gap <= a || cx - w / 2 - size.gap >= z));
      if (free) level = l;
    }
    if (level < 0) {
      hidden.push({ bar: b.bar, i: b.i });
      continue;
    }
    for (let k = 0; k < n; k++) taken[level + k]!.push([cx - w / 2, cx + w / 2]);
    placed.push({ bar: b.bar, cx, level, i: b.i });
  }
  return {
    placed: placed.sort((a, b) => a.i - b.i).map(({ bar, cx, level }) => ({ bar, cx, level })),
    hidden: hidden.sort((a, b) => a.i - b.i).map((h) => h.bar),
  };
}

// Chips are full size while a bar is wider than a chip, smaller once bars
// crowd. How high they may stack: CHIP_ROWS.
export type ChipFont = ChipSize & { font: number };
export const CHIP_BIG: ChipFont = { h: 20, gap: 2, font: 12.5, width: (g) => (g.length > 1 ? 30 : 26) };
export const CHIP_SMALL: ChipFont = { h: 17, gap: 1.5, font: 11, width: (g) => (g.length > 1 ? 24 : 19) };
export const CHIP_ROW_GAP = 3;
export type ChipLayout<S> = { chips: PlacedChips<S>[]; size: ChipFont; hidden: BarSteps<S>[]; rows: number };

// The chips of the visible window. `keys` are the categories on the x axis
// from the window's first to its last slot, `width` the plot in pixels.
export function layoutGradeChips<S extends GradeStep>(steps: BarSteps<S>[], keys: string[], width: number): ChipLayout<S> {
  const px = width / Math.max(1, keys.length);
  const size = px < CHIP_BIG.width("A") ? CHIP_SMALL : CHIP_BIG;
  const at = new Map(keys.map((k, i) => [k, (i + 0.5) * px]));
  const inView = steps.filter((b) => at.has(b.barDate)).map((bar) => ({ bar, cx: at.get(bar.barDate)! }));
  // Rule 2: the window opens with the grade that was already in force.
  const first = keys[0];
  const earlier = first == null || steps.some((b) => b.barDate === first) ? [] : steps.filter((b) => b.barDate < first);
  const since = earlier[earlier.length - 1]?.steps.slice(-1) ?? [];
  if (first != null && since.length > 0) inView.unshift({ bar: { barDate: first, before: null, steps: since, shown: since, opening: true }, cx: 0.5 * px });
  const { placed, hidden } = placeChips(inView, size, [0, width], steps[steps.length - 1]?.barDate ?? null);
  return { chips: placed, size, hidden, rows: placed.reduce((m, p) => Math.max(m, p.level + p.bar.shown.length), 0) };
}

// Room under the candles for the rows of chips, so no chip covers a low.
// `plot` is the plot height in pixels. The room may reach below zero, the
// price axis then carries no number there.
export function withChipRoom<S>(domain: [number, number], layout: ChipLayout<S>, plot: number): [number, number] {
  if (layout.rows === 0) return domain;
  const share = Math.min(0.45, (layout.rows * (layout.size.h + CHIP_ROW_GAP) + 4) / plot);
  return [domain[1] - (domain[1] - domain[0]) / (1 - share), domain[1]];
}

// Last calendar day a bar covers. Weekly bars carry their Monday, monthly
// bars the first of the month.
export function barEnd(date: string, tf: string): string {
  if (tf === "1mo") return `${date.slice(0, 7)}-31`;
  if (tf !== "1w" || !date) return date;
  const d = new Date(`${date}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 6);
  return d.toISOString().slice(0, 10);
}
