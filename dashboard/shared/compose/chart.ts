// Chart price-domain + axis ticks, shared by dashboard and desk.
//
// Daily default window is 3M (60 bars), but the y-domain is the
// DECISION frame, not the full visible spike range: the most recent
// 20 visible candles plus drawn zones that sit near that range.
// A 3M window containing an old spike (SNDK $238 high, close $86)
// otherwise crushes recent candles into the bottom of the axis.
// Zones far from the recent range never drag the axis — they draw
// clipped / edge-tagged. Weekly/monthly fit their whole window.
export type ChartBand = { lo: number; hi: number };

export function niceTickStep(span: number, intervals = 5): number {
  if (!Number.isFinite(span) || span <= 0) return 1;
  const raw = span / intervals;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const norm = raw / mag;
  const step = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10;
  return step * mag;
}

/** 5–6 round ticks inside [lo, hi]: step chosen by tick count. */
export function niceTicks(domain: [number, number]): number[] {
  const [lo, hi] = domain;
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || hi <= lo) return [lo, hi];
  const mag = 10 ** Math.floor(Math.log10(hi - lo));
  let best: number[] = [];
  for (const m of [0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20]) {
    const step = m * mag;
    const ticks: number[] = [];
    for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) {
      ticks.push(Math.round(v / step) * step);
    }
    if (ticks.length < 2) continue;
    if (
      best.length === 0 ||
      Math.abs(ticks.length - 5.5) < Math.abs(best.length - 5.5)
    ) best = ticks;
  }
  return best.length >= 2 ? best : [lo, hi];
}

export function chartDomain(args: {
  bars: { low: number | null; high: number | null }[];
  bands: ChartBand[];
  livePrice?: number | null;
  /** Daily: anchor on the last N visible candles. Others: all. */
  anchorLast?: number | null;
}): [number, number] {
  const visible = args.bars.filter((b) => b.low != null || b.high != null);
  const anchor =
    args.anchorLast != null && visible.length > args.anchorLast
      ? visible.slice(-args.anchorLast)
      : visible;
  let lo = Infinity;
  let hi = -Infinity;
  for (const b of anchor) {
    if (b.low != null) lo = Math.min(lo, b.low);
    if (b.high != null) hi = Math.max(hi, b.high);
  }
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || hi <= lo) {
    for (const b of args.bands) {
      lo = Math.min(lo, b.lo);
      hi = Math.max(hi, b.hi);
    }
  }
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || hi <= lo) return [0, 1];
  const span = hi - lo;
  // Zones near the anchor range join the frame, expanding it at most
  // 25% of the anchor span per side; far zones do not move the axis.
  for (const b of args.bands) {
    if (b.hi < lo - span * 0.25 || b.lo > hi + span * 0.25) continue;
    lo = Math.min(lo, Math.max(b.lo, lo - span * 0.25));
    hi = Math.max(hi, Math.min(b.hi, hi + span * 0.25));
  }
  if (args.livePrice != null && Number.isFinite(args.livePrice)) {
    const s = hi - lo;
    lo = Math.min(lo, Math.max(args.livePrice, lo - s * 0.1));
    hi = Math.max(hi, Math.min(args.livePrice, hi + s * 0.1));
  }
  const pad = (hi - lo) * 0.05;
  return [Math.max(0, lo - pad), hi + pad];
}
