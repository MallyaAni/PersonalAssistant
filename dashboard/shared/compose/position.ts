import { lastCompletedSessionDate } from "./time";

// Position header math — ONE source: current-holdings.json
// position_details (shares/contracts/avg_cost, private file).
// Purchase prices/share counts never live in this public repo.
export interface PositionHeader {
  ticker: string;
  kind: string;
  shares: number | null;
  contracts: number | null;
  strike: number | null;
  expiry: string | null;
  avgCost: number | null;
  close: number | null;
  pctVsCost: number | null;
  value: number | null;
  bookValue: number;
  pctBook: number | null;
  // Test #146 equal-risk size, information only, no trim rule. Both
  // are shares of the same base, the stocks held: what each would be
  // at equal risk (1 / dailySwing) and what it is now. A leveraged
  // fund counts inside the stock it follows, at its multiple. Null
  // for all when any held stock has no swing.
  equalRiskPct: number | null;
  equalRiskNowPct: number | null;
}

// The measure Test #146 used and passed with: standard deviation of
// daily log returns over the last 60 completed sessions. Null with
// fewer than 50. ATR14 is a different, shorter measure: not tested.
export function dailySwing(
  bars: readonly { date: string; close: number | null }[],
  now: Date = new Date(),
): number | null {
  const cutoff = lastCompletedSessionDate(now);
  const closes = bars
    .filter((b) => b.date <= cutoff && b.close != null && b.close > 0)
    .sort((a, b) => a.date.localeCompare(b.date))
    .slice(-61)
    .map((b) => b.close!);
  const moves = closes.slice(1).map((c, i) => Math.log(c / closes[i]!));
  if (moves.length < 50) return null;
  const mean = moves.reduce((a, x) => a + x, 0) / moves.length;
  return Math.sqrt(moves.reduce((a, x) => a + (x - mean) ** 2, 0) / (moves.length - 1));
}

const FOLLOWS: Record<string, { stock: string; times: number }> = { IRE: { stock: "IREN", times: 2 } };
export function buildPositionHeaders(
  holdingsContent: string,
  closes: Map<string, number | null>,
  swings: Map<string, number | null> = new Map(),
): Record<string, PositionHeader> {
  let details: Record<string, Record<string, unknown>> = {};
  try {
    details = (JSON.parse(holdingsContent).position_details ?? {}) as typeof details;
  } catch { return {}; }
  const rows: PositionHeader[] = [];
  for (const [ticker, p] of Object.entries(details)) {
    if (ticker.startsWith("_") || p.kind === "none") continue;
    const shares = typeof p.shares === "number" ? p.shares : null;
    const close = closes.get(ticker) ?? null;
    const avgCost = typeof p.avg_cost === "number" ? p.avg_cost : null;
    rows.push({
      ticker, kind: String(p.kind ?? ""),
      shares,
      contracts: typeof p.contracts === "number" ? p.contracts : null,
      strike: typeof p.strike === "number" ? p.strike : null,
      expiry: typeof p.expiry === "string" ? p.expiry : null,
      avgCost, close,
      // Short puts: avgCost is premium credit/share; underlying close
      // vs credit is not a return — pctVsCost stays null (2026-12-16).
      pctVsCost: avgCost && close != null && p.kind === "shares" ? (close / avgCost - 1) * 100 : null,
      value: shares != null && close != null ? shares * close : null,
      bookValue: 0, pctBook: null, equalRiskPct: null, equalRiskNowPct: null,
    });
  }
  const book = rows.reduce((a, r) => a + (r.value ?? 0), 0);
  for (const r of rows) {
    r.bookValue = book;
    r.pctBook = r.value != null && book > 0 ? (r.value / book) * 100 : null;
  }
  const atWork = new Map<string, number>();
  for (const r of rows) {
    if (r.kind !== "shares" || r.value == null || r.value < 1000) continue;
    const f = FOLLOWS[r.ticker];
    const t = f?.stock ?? r.ticker;
    atWork.set(t, (atWork.get(t) ?? 0) + r.value * (f?.times ?? 1));
  }
  const calm = new Map<string, number>();
  for (const t of atWork.keys()) {
    const s = swings.get(t);
    if (s != null && s > 0) calm.set(t, 1 / s);
  }
  if (atWork.size >= 2 && calm.size === atWork.size) {
    const total = [...atWork.values()].reduce((a, x) => a + x, 0);
    const calmTotal = [...calm.values()].reduce((a, x) => a + x, 0);
    for (const r of rows) {
      const c = calm.get(r.ticker);
      if (c == null || r.kind !== "shares") continue;
      r.equalRiskPct = (c / calmTotal) * 100;
      r.equalRiskNowPct = (atWork.get(r.ticker)! / total) * 100;
    }
  }
  return Object.fromEntries(rows.map((r) => [r.ticker, r]));
}

// Board POSITIONS list (2026-12-13): actual holdings only, from
// position_details. IRE folds as a tag on IREN (never a row); one-share
// positions (AVAV) excluded; kind "none" (QQQ cash) excluded. Stale
// settings/notes names can never enter — this is the only source.
export interface PositionRow {
  ticker: string; kind: string; shares: number | null;
  contracts: number | null; strike: number | null; expiry: string | null;
  close: number | null;
}
export function buildPositionsList(holdingsContent: string, closes: Map<string, number | null>): PositionRow[] {
  const headers = buildPositionHeaders(holdingsContent, closes);
  return Object.values(headers)
    .filter((h) => h.ticker !== "IRE" && !(h.shares != null && h.shares <= 1))
    .map((h) => ({ ticker: h.ticker, kind: h.kind, shares: h.shares, contracts: h.contracts, strike: h.strike, expiry: h.expiry, close: h.close }))
    .sort((a, b) => a.ticker.localeCompare(b.ticker));
}
