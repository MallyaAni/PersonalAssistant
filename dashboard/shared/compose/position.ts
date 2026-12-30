// Position header math — ONE source: current-holdings.json
// position_details (shares/contracts) + recorded cost bases below.
// Never seeded/DB settings: a stale settings row once showed IRE's
// 45,600 sh on IREN and a wrong SNDK avg (2026-12-13). Cost bases:
// IREN avg-cost blended Dec 16, 2026: Individual 8,405 @ $22.46
// (Plaid Nov 25) + 3,595 @ $11.5586 (Dec 14 eConfirm) = 12,000 @
// $19.1941; Dec 15 sale of 4,000 leaves 8,000 at that average
// (avg-cost relief; fill price does not change per-share average),
// plus 109 HSA @ $19.97. SNDK $82.85: the Dec 15 re-entry lot
// (700 sh, Ani-reported; prior 600 @ $94.3867 sold Dec 14 — that
// basis is retired and must never display again). IRE ~$69,800 /
// 45,600; AVAV $145.98;
// ASTS short puts ~$27,880 credit / 30 contracts.
// cost bases recorded below (Plaid/eConfirm).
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
  // Test #146 equal-risk size (info only, no trim rule): weight if
  // each share holding carried equal risk (1/swing, swing=ATR14/close
  // proxy supplied by caller), and the share count that weight implies
  // at the same book value. Null when swing/book/close unavailable.
  equalRiskPct: number | null;
  equalRiskShares: number | null;
}
export const POSITION_COSTS: Record<string, number> = {
  IREN: (8000 * ((8405 * 22.46 + 3595 * 11.5586) / 12000) + 109 * 19.97) / 8109,
  SNDK: 82.85,
  IRE: 69800 / 45600,
  AVAV: 145.98,
  ASTS: 27880 / 3000,
};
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
    const avgCost = POSITION_COSTS[ticker] ?? null;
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
      bookValue: 0, pctBook: null, equalRiskPct: null, equalRiskShares: null,
    });
  }
  const book = rows.reduce((a, r) => a + (r.value ?? 0), 0);
  for (const r of rows) {
    r.bookValue = book;
    r.pctBook = r.value != null && book > 0 ? (r.value / book) * 100 : null;
  }
  const inv = rows.map((r) => {
    const sw = swings.get(r.ticker) ?? null;
    // IRE folds into IREN (counting both double-counts one bet); sub-$1k excluded.
    return r.ticker !== "IRE" && r.kind === "shares" && r.value != null && r.value >= 1000 && sw != null && sw > 0 ? 1 / sw : null;
  });
  const invSum = inv.reduce((a: number, x) => a + (x ?? 0), 0);
  const eqBook = rows.reduce((a, r, i) => a + (inv[i] != null ? (r.value ?? 0) : 0), 0);
  rows.forEach((r, i) => {
    if (inv[i] != null && invSum > 0 && eqBook > 0) {
      r.equalRiskPct = (inv[i]! / invSum) * 100;
      r.equalRiskShares = r.close != null && r.close > 0 ? Math.round((eqBook * r.equalRiskPct) / 100 / r.close) : null;
    }
  });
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
