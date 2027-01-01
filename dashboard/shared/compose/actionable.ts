// Levels + NEXT actionable box, shared verbatim.
import type { Bar, Level, Snapshot, actionableSchema } from "./snapshot";
import type { z } from "zod";
import { fmt } from "./technicals";
import { downsideReferences, type ZonesTrendlinesPayload } from "./zones";

// The levels drawn on a ticker's chart: the SAME level rows the NEXT
// box and the levels list use (user-saved zones/extremes merged with
// rolling calculated pivots for IREN/QQQ, calculated otherwise), so
// the chart and the text can never disagree. The
// calculated "21 EMA" reference row is dropped — the EMA is already a
// chart line, not a horizontal level. Near-duplicate prices collapse
// to one line; at most six lines keep the chart clean.
export function buildChartLevels(levels: Level[]): Level[] {
  const out: Level[] = [];
  for (const l of levels) {
    if (l.kind === "reference" && l.label === "21-day average price") continue;
    if (!(l.price > 0)) continue;
    if (out.some((o) => Math.abs(o.price - l.price) / l.price < 0.0015)) continue;
    out.push(l);
    if (out.length >= 6) break;
  }
  return out;
}

// ---------------------------------------------------------------------------
// Calculated levels for any ticker (from its own recent price data)
// ---------------------------------------------------------------------------
export function calculatedLevels(snap: Snapshot, points: Bar[]): Level[] {
  const last = points[points.length - 1];
  const levels: Level[] = [];
  if (last && last.high != null && last.low != null && last.close != null) {
    const pivot = (last.high + last.low + last.close) / 3;
    levels.push({ label: "Middle price line (calculated)", price: Math.round(pivot * 100) / 100, kind: "pivot" });
    levels.push({ label: "First price ceiling (calculated)", price: Math.round((2 * pivot - last.low) * 100) / 100, kind: "resistance" });
    levels.push({ label: "First price floor (calculated)", price: Math.round((2 * pivot - last.high) * 100) / 100, kind: "support" });
  }
  if (snap.swingHigh20 != null) levels.push({ label: "20-day high", price: snap.swingHigh20, kind: "resistance" });
  if (snap.swingLow20 != null) levels.push({ label: "20-day low", price: snap.swingLow20, kind: "support" });
  if (snap.ema21 != null) levels.push({ label: "21-day average price", price: Math.round(snap.ema21 * 100) / 100, kind: "reference" });
  return levels;
}

// For a ticker WITH saved levels, the saved rows used to replace the
// calculated ones wholesale — which is how frozen one-day pivots
// (QQQ's Nov 6 P 658.21 / R1 662.41, IREN's "S1" 18.51 from the Nov 12
// bar) stayed on the board for days as constants (level audit,
// 2026-11-18). Now the rolling members are merged in fresh on every
// serve: the classic pivot family (P / R1 / S1) computed from the
// latest stored bar — the same computation zones_trendlines.json
// carries — plus the rolling 200-day SMA from the snapshot. Saved
// levels keep their slots; a rolling level within 0.5% of a saved one
// is dropped so the two never double-draw. The saved rows themselves
// hold only what must not roll: zones with provenance, dated
// extremes, her cost basis.
export function mergeRollingLevels(saved: Level[], snap: Snapshot, points: Bar[]): Level[] {
  const rolling = calculatedLevels(snap, points).filter((l) => l.label.includes("(calculated)"));
  if (snap.sma200 != null) rolling.push({ label: "200-day average price", price: Math.round(snap.sma200 * 100) / 100, kind: "reference" });
  const out = [...saved];
  for (const r of rolling) {
    if (out.some((l) => Math.abs(l.price - r.price) / r.price < 0.005)) continue;
    out.push(r);
  }
  return out;
}

export function buildActionable(
  snap: Snapshot,
  levels: Level[],
  qqq: Snapshot | null,
  isHolding: boolean,
  guardLabel?: string | null,
  downgradeLabel?: string | null,
): z.infer<typeof actionableSchema> {
  const price = snap.price;
  // The pivot is a real pivot level or nothing — never the 9 EMA
  // wearing the pivot's name (Ani's doctrine: EMAs are context, never
  // decision levels; the mislabel was flagged in the 2026-11-25
  // audit). With no pivot on file the headline says so plainly.
  const pivot = levels.find((l) => l.kind === "pivot")?.price ?? null;
  // Trader's read (2026-11-13 pass): a level the price has already
  // cleared is not "next" anything. Resistance = the nearest rung
  // strictly ABOVE price; when none exists the plan says "above all
  // levels" instead of naming a cleared level as the target (QQQ at
  // $688 was being told "next resistance 662.41 · close >662.41 →
  // confirmed" — both already true, so the plan read as stale). The
  // lose-ladder likewise uses only rungs strictly BELOW price, and a
  // saved 200-day reference (kind "reference", label names it) counts
  // as a rung — it is the gate level a trader watches (QQQ's ladder
  // quoted 647.05 while the 200-day at 680.89 sat 1% under price).
  // The calculated 21 EMA reference row is NOT a rung (a moving line,
  // excluded from the chart lines for the same reason).
  const resistance = price != null
    ? levels.filter((l) => l.kind === "resistance").map((l) => l.price).filter((p) => p > price).sort((a, b) => a - b)[0] ?? null
    : levels.filter((l) => l.kind === "resistance").map((l) => l.price).sort((a, b) => a - b)[0] ?? null;
  const ladderBelow = price != null
    ? [...new Set(
        levels
          .filter((l) => l.price < price && (l.kind === "support" || (l.kind === "reference" && /200/.test(l.label))))
          .map((l) => l.price),
      )].sort((a, b) => b - a)
    : [];
  const support = ladderBelow[0] ?? null;
  const support2 = ladderBelow[1] ?? (snap.swingLow20 != null && (support == null || snap.swingLow20 < support) ? snap.swingLow20 : null);
  // The lowest DECISION support: calculated pivot-family levels
  // (labels carry "(calc)") are rolling references, not decision
  // levels — IREN's calc S1 at 11.76 sat under its $14.95 support
  // zone and silently became the "lowest support", which is why the
  // below-support read never fired there. The 20-day swing low (a
  // grounded extreme, no "(calc)" tag) still counts for names whose
  // levels are all calculated.
  const lowestSupport = levels.filter((l) => l.kind === "support" && !l.label.includes("(calculated)")).map((l) => l.price).sort((a, b) => a - b)[0] ?? null;
  const breakeven = levels.find((l) => l.kind === "breakeven")?.price ?? null;
  const qqqUp = qqq != null && (qqq.changePercent ?? 0) > 0;
  let signals = 0;
  if (price != null && snap.ema9 != null && price > snap.ema9) signals++;
  if (price != null && snap.ema21 != null && price > snap.ema21) signals++;
  if (snap.ema9 != null && snap.ema21 != null && snap.ema9 > snap.ema21) signals++;
  if ((snap.ret5d ?? 0) > 0) signals++;
  if ((snap.volRatio ?? 0) > 1.2) signals++;
  let strength = signals >= 2 ? `Strong setup — ${signals} signs agree` : signals === 1 ? "Weak setup — only one sign" : "Weak setup — no confirming signs";
  if (guardLabel) strength = `Wait — big event window (${guardLabel})`;
  else if (downgradeLabel) strength = `Wait — downgraded (${downgradeLabel})`;

  // Verdict-first lines (Ani, 2026-11-13: clear, concise, confident —
  // one decisive verb, the levels, the trigger; uncertainty lives in
  // the WAIT state + its named level, never in hedged wording; no
  // per-card disclaimer — that lives once in the board footer).
  let headline: string;
  if (price == null) headline = "No price yet — tap Refresh.";
  else if (breakeven != null && price >= breakeven) headline = `TRIM — above break-even ${fmt(breakeven)}`;
  // Below EVERY saved support outranks the pivot branches: the pivot
  // here can be the rolling calculated one (a reference recomputed
  // from the latest bar), and a headline of "HOLD — above pivot
  // 12.43" for a name sitting under its decision support zone
  // contradicted the board's own "Below support — risk-off" status
  // word on the same row (IREN at $12.85 vs the $14.95 zone low,
  // 2026-11-26). The zone state is the decision fact; it leads.
  else if (lowestSupport != null && price < lowestSupport)
    headline = `${isHolding ? "HOLD" : "WAIT"} — below its lowest price floor ${fmt(lowestSupport)}`;
  else if (pivot != null && price >= pivot)
    headline = `${isHolding ? "HOLD" : "WAIT"} — above the middle price line ${fmt(pivot)} · ${breakeven != null ? `next break-even ${fmt(breakeven)}` : resistance != null ? `next price ceiling ${fmt(resistance)}` : "above all levels"}`;
  // A held name below its pivot is a HOLD with an exit trigger, not a
  // WAIT — WAIT is the non-holder's verb, and the action panel's chip
  // for the same position already says HOLD; the two must never
  // contradict (2026-11-13 trader's pass).
  else if (pivot != null) headline = `${isHolding ? "HOLD" : "WAIT"} — below the middle price line ${fmt(pivot)}`;
  else headline = `${isHolding ? "HOLD" : "WAIT"} — no middle price line on file${support != null ? ` · nearest price floor ${fmt(support)}` : ""}`;

  const lines: string[] = [headline];
  if (pivot != null && resistance != null)
    lines.push(`If it holds above ${fmt(pivot)} for 15–30 minutes and QQQ stays ${qqqUp ? "up" : "firm"}, next ceiling is ${fmt(resistance)}`);
  if (breakeven != null && resistance != null && resistance > breakeven)
    lines.push(`Close above ${fmt(breakeven)} with QQQ up — trim between ${fmt(breakeven)} and ${fmt(resistance)}`);
  else if (resistance != null)
    lines.push(`Close above ${fmt(resistance)} confirms the move (${isHolding ? "trim into strength above there" : "hold; do not chase a touch"})`);
  else if (breakeven != null)
    lines.push(`Close above ${fmt(breakeven)} — trim into strength`);
  if (support != null)
    lines.push(`Falls below ${fmt(support)} — weak${support2 != null ? ` · next floor ${fmt(support2)}` : ""}`);
  if (lowestSupport != null && price != null && price < lowestSupport)
    lines.push(`Below ${fmt(lowestSupport)} — under every price floor`);
  if (guardLabel)
    lines.push(`Big event window (${guardLabel}) — wait to buy until it passes, even if price recovers`);
  else if (downgradeLabel)
    lines.push(`Downgraded (${downgradeLabel}) — wait until this clears`);
  return { headline, strength, lines };
}


// Detail levels (one code path): saved levels + rolling pivots when
// the ticker has saved rows, calculated otherwise; the actionable
// box's rungs come from the zones file when it carries the name.
export function levelsForTicker(settings: { levels: Level[] } | null, snap: Snapshot, points: Bar[]): { levels: Level[]; levelsSource: string } {
  const userLevels = settings?.levels ?? [];
  return userLevels.length > 0
    ? { levels: mergeRollingLevels(userLevels, snap, points), levelsSource: "Your saved levels + calculated price lines" }
    : { levels: calculatedLevels(snap, points), levelsSource: "Calculated from its own recent price data" };
}
export function actionableLevelsFor(levels: Level[], zonesTrendlines: ZonesTrendlinesPayload | null): Level[] {
  if (!zonesTrendlines || zonesTrendlines.source !== "file") return levels;
  // Congestion-support gap (2026-12-17, see downsideReferences): when
  // the first daily support zone sits >10% below the close, its low
  // edge must not be the box's first/only downside rung — the nearer
  // references (daily pivot levels, weekly inside-zone low) enter as
  // the first support rungs and the far zone is labelled the deeper
  // floor. Its price is unchanged, so the lowest-support read still
  // rests on the same zone; only the ladder order/framing changes.
  const downside = downsideReferences(zonesTrendlines);
  return [
    ...levels.filter((l) => l.kind !== "support" && l.kind !== "resistance"),
    ...(zonesTrendlines.insideZone
      ? [{ label: `Price floor ${fmt(zonesTrendlines.insideZone.lo)}–${fmt(zonesTrendlines.insideZone.hi)}`, price: zonesTrendlines.insideZone.lo, kind: "support" }]
      : []),
    ...(downside
      ? downside.near.map((v, i) => ({
          label: i === 0 ? `First downside ${fmt(v)}` : `Next downside ${fmt(v)}`,
          price: v,
          kind: "support",
        }))
      : []),
    ...zonesTrendlines.supportZones.map((z) => ({
      label:
        downside && z.lo === downside.deeper.lo && z.hi === downside.deeper.hi
          ? `Deeper floor ${fmt(z.lo)}–${fmt(z.hi)}`
          : `Price floor ${fmt(z.lo)}–${fmt(z.hi)}`,
      price: z.lo,
      kind: "support",
    })),
    ...zonesTrendlines.resistanceZones.map((z) => ({ label: `Price ceiling ${fmt(z.lo)}–${fmt(z.hi)}`, price: z.hi, kind: "resistance" })),
  ];
}
