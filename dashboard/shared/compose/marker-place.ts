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
