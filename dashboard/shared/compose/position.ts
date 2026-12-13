// Position header math — ONE source: current-holdings.json
// position_details (shares/contracts) + recorded cost bases below.
// Never seeded/DB settings: a stale settings row once showed IRE's
// 45,600 sh on IREN and a wrong SNDK avg (2026-12-13). Cost bases:
// IREN blended 8,405 @ $22.46 + 109 @ $19.97 (Plaid Nov 25);
// SNDK $94.3867 eConfirm; IRE ~$69,800 / 45,600; AVAV $145.98;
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
}
export const POSITION_COSTS: Record<string, number> = {
  IREN: (8405 * 22.46 + 109 * 19.97) / 8514,
  SNDK: 94.3867,
  IRE: 69800 / 45600,
  AVAV: 145.98,
  ASTS: 27880 / 3000,
};
export function buildPositionHeaders(
  holdingsContent: string,
  closes: Map<string, number | null>,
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
      pctVsCost: avgCost && close != null ? (close / avgCost - 1) * 100 : null,
      value: shares != null && close != null ? shares * close : null,
      bookValue: 0, pctBook: null,
    });
  }
  const book = rows.reduce((a, r) => a + (r.value ?? 0), 0);
  for (const r of rows) {
    r.bookValue = book;
    r.pctBook = r.value != null && book > 0 ? (r.value / book) * 100 : null;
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
