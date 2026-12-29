// Bar-computed zones/trendlines fallback (build_zones_trendlines method),
// shared verbatim: artifact detail fallback + buy-candidate triggers both hosts.
import type { Bar } from "./snapshot";
import { atr } from "./technicals";
import type { Trendline, ZoneBand } from "./zones";


// A trendline's value on a date, evaluated exactly as the chart draws
// it (first-anchor price + per-calendar-day slope × days).
export function trendlineValueAtDate(tl: Trendline, date: string): number {
  const days = Math.round((Date.parse(`${date}T12:00:00Z`) - Date.parse(`${tl.p1[0]}T12:00:00Z`)) / 86400000);
  return tl.p1[1] + tl.slopePerDay * days;
}

export function computeZonesTrendlines(points: Bar[]): {
  asOf: string;
  lastClose: number;
  atr14: number;
  supportZone: ZoneBand | null;
  resistanceZone: ZoneBand | null;
  insideZone: (ZoneBand & { kind: "support" | "resistance" }) | null;
  trendlines: { descending: Trendline | null; ascending: Trendline | null };
} | null {
  const bars = points.filter((p) => p.close != null && p.high != null && p.low != null);
  if (bars.length < 60) return null;
  const atrVal = atr(bars);
  if (atrVal == null) return null;
  const last = bars[bars.length - 1]!.close!;
  const r2 = (n: number) => Math.round(n * 100) / 100;

  // Fractal swing points: (index, price, date) per side.
  const W = 5;
  const highs: { i: number; price: number; date: string }[] = [];
  const lows: { i: number; price: number; date: string }[] = [];
  for (let i = W; i < bars.length - W; i++) {
    const h = bars[i]!.high!;
    const l = bars[i]!.low!;
    let isHigh = true;
    let isLow = true;
    for (let j = i - W; j <= i + W; j++) {
      if (bars[j]!.high! > h) isHigh = false;
      if (bars[j]!.low! < l) isLow = false;
    }
    if (isHigh) highs.push({ i, price: h, date: bars[i]!.date });
    if (isLow) lows.push({ i, price: l, date: bars[i]!.date });
  }

  // Cluster swing extremes into bands: an extreme joins the first cluster
  // whose seed is within `width`; the band is [min, max] of its members.
  const cluster = (pts: { i: number; price: number; date: string }[], width: number): ZoneBand[] => {
    const clusters: { seed: number; lo: number; hi: number; members: { price: number; date: string }[] }[] = [];
    for (const p of pts) {
      let placed = false;
      for (const c of clusters) {
        if (Math.abs(p.price - c.seed) <= width) {
          c.members.push({ price: p.price, date: p.date });
          c.lo = Math.min(c.lo, p.price);
          c.hi = Math.max(c.hi, p.price);
          placed = true;
          break;
        }
      }
      if (!placed) clusters.push({ seed: p.price, lo: p.price, hi: p.price, members: [{ price: p.price, date: p.date }] });
    }
    return clusters.map((c) => ({
      lo: r2(c.lo),
      hi: r2(c.hi),
      touches: c.members.length,
      lastTouch: c.members.reduce((mx, m) => (m.date > mx ? m.date : mx), c.members[0]!.date),
    }));
  };
  const width = 0.5 * atrVal;
  const supClusters = cluster(lows, width);
  const resClusters = cluster(highs, width);
  const supportZone = supClusters
    .filter((z) => z.hi < last)
    .sort((a, b) => b.hi - a.hi)[0] ?? null;
  const resistanceZone = resClusters
    .filter((z) => z.lo > last)
    .sort((a, b) => a.lo - b.lo)[0] ?? null;
  let insideZone: (ZoneBand & { kind: "support" | "resistance" }) | null = null;
  for (const z of supClusters) if (z.lo <= last && last <= z.hi) { insideZone = { ...z, kind: "support" }; break; }
  if (!insideZone) for (const z of resClusters) if (z.lo <= last && last <= z.hi) { insideZone = { ...z, kind: "resistance" }; break; }

  // Major swing points: greedy from the newest, >= 20 sessions apart.
  const major = (pts: { i: number; price: number; date: string }[]) => {
    const kept: { i: number; price: number; date: string }[] = [];
    for (let k = pts.length - 1; k >= 0; k--) {
      const p = pts[k]!;
      if (kept.length === 0 || kept[kept.length - 1]!.i - p.i >= 20) kept.push(p);
    }
    return kept.reverse();
  };
  const mkLine = (a: { price: number; date: string }, b: { price: number; date: string }, kind: "desc" | "asc"): Trendline => {
    const days = Math.max(1, Math.round((Date.parse(`${b.date}T12:00:00Z`) - Date.parse(`${a.date}T12:00:00Z`)) / 86400000));
    const slopePerDay = Math.round(((b.price - a.price) / days) * 10000) / 10000;
    const p1: [string, number] = [a.date, r2(a.price)];
    const p2: [string, number] = [b.date, r2(b.price)];
    // Broken classification: a descending line is broken once a daily
    // close above it occurs after its second anchor; an ascending line
    // is broken once a daily close below it occurs after its second
    // anchor. Uses the same daily bars and the same line evaluation
    // (p1 + slope × calendar days) the chart's endpoints and labels
    // use; the chart renders the line as straight segments through
    // its two anchor points (see the client TrendlinesLayer note).
    let broken = false;
    let breakDate: string | null = null;
    const lineAt = (date: string) =>
      p1[1] + slopePerDay * Math.round((Date.parse(`${date}T12:00:00Z`) - Date.parse(`${p1[0]}T12:00:00Z`)) / 86400000);
    for (const bar of bars) {
      if (bar.date <= p2[0] || bar.close == null) continue;
      const lineVal = lineAt(bar.date);
      if (kind === "desc" && bar.close > lineVal) {
        broken = true;
        breakDate = bar.date;
        break;
      }
      if (kind === "asc" && bar.close < lineVal) {
        broken = true;
        breakDate = bar.date;
        break;
      }
    }
    // D2 (2026-12-29 review): a failed breakout is not a break. The
    // line reads broken only while the LATEST close is still beyond
    // today's line value; a close back through it re-arms the line
    // (breakDate keeps the first crossing as history).
    if (broken) {
      const lastBar = bars[bars.length - 1]!;
      const lastLine = lineAt(lastBar.date);
      if (kind === "desc" && !(lastBar.close! > lastLine)) broken = false;
      if (kind === "asc" && !(lastBar.close! < lastLine)) broken = false;
    }
    return {
      p1,
      p2,
      slopePerDay,
      valueAsof: r2(b.price),
      asof: b.date,
      broken,
      breakDate,
    };
  };
  const mh = major(highs);
  const ml = major(lows);
  const descending = mh.length >= 2 && mh[mh.length - 1]!.price < mh[mh.length - 2]!.price ? mkLine(mh[mh.length - 2]!, mh[mh.length - 1]!, "desc") : null;
  const ascending = ml.length >= 2 && ml[ml.length - 1]!.price > ml[ml.length - 2]!.price ? mkLine(ml[ml.length - 2]!, ml[ml.length - 1]!, "asc") : null;

  return {
    asOf: bars[bars.length - 1]!.date,
    lastClose: r2(last),
    atr14: r2(atrVal),
    supportZone,
    resistanceZone,
    insideZone,
    trendlines: { descending, ascending },
  };
}
