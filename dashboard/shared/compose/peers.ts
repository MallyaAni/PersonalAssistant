// Peer groups + per-ticker valuation metric, shared verbatim.
import { z } from "zod";
import type { Snapshot } from "./snapshot";

// ---------------------------------------------------------------------------
// Per-ticker valuation metric + true peer group (2026-12-15 audit,
// Ani-approved display fix; grade value analyst aligns in the grades
// pipeline — this module is display composition only and computes no
// grade or stance). The old display priced EVERY name on EV/Forward
// Sales vs 9 group means: PLTR inflated the big-tech mean, ANET/CLS/
// ETN shared a group across 40%/7%/12% margins, JPM/NEE sat in
// industrials, UNH vs pharma, staples vs retail. Now each name is
// shown on the metric its economics are priced on, against true
// peers, at the MEDIAN (one outlier must not move the bar for all):
//   loss-making neoclouds  EV / Forward Sales (no earnings to price)
//   profitable names       Forward P/E
//   energy                 EV / EBITDA (DD&A + capital structure)
//   JPM (bank)             Forward P/E + P/B, no in-universe peers
//   NEE (utility)          Forward P/E, no in-universe peers
//   ETFs                   none
// Two-name groups (EDA, software) anchor their median to a wider
// pool, labelled as an anchor, never passed off as a peer median.
// Singleton splits (ANET networking / CLS EMS / ETN electrical, UNH
// payer) carry no peer comparison at all — neutral, honestly
// labelled, peers never invented. A missing multiple is n/a; a
// different-basis multiple is never substituted.
// ---------------------------------------------------------------------------
export const valuationMetricSchema = z.enum(["evSalesForward", "peForward", "evEbitda", "bank", "none"]);
export type ValuationMetric = z.infer<typeof valuationMetricSchema>;

export interface PeerGroupDef {
  id: string;
  label: string;
  metric: ValuationMetric;
  metricLabel: string;
  tickers: string[];
  // Wider pool whose median anchors a two-name group (labelled).
  anchorTickers?: string[];
  anchorLabel?: string;
  // Honest caveat rendered with the metric (cyclical, debt, split).
  note?: string;
  // True when the group has no in-universe peers to compare against.
  noPeers?: boolean;
}

const BIG_TECH = ["MSFT", "GOOGL", "META", "AAPL", "AMZN", "NFLX"];
const SOFTWARE = ["PLTR", "ORCL"];

export const PEER_GROUPS: PeerGroupDef[] = [
  {
    id: "neoclouds", label: "AI data centers", metric: "evSalesForward", metricLabel: "Price vs expected sales",
    tickers: ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"],
    note: "Includes debt — shareholders can still lose everything",
  },
  {
    id: "memory", label: "Memory", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["MU", "WDC", "STX", "SNDK"],
    note: "Earnings are near a cycle peak, so this can look cheaper than it is — also check price vs operating profit",
  },
  {
    id: "semis", label: "Chips & equipment", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC", "LRCX", "COHR", "GLW", "CRDO"],
  },
  {
    id: "eda", label: "Chip design software", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["SNPS", "CDNS"], anchorTickers: SOFTWARE, anchorLabel: "Software middle value",
    note: "Only two companies here — compared with software instead",
  },
  {
    id: "networking", label: "Networking", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["ANET"], noPeers: true, note: "No similar companies on this board to compare — treated as neutral",
  },
  {
    id: "ems", label: "Electronics manufacturing", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["CLS"], noPeers: true, note: "No similar companies on this board to compare — treated as neutral",
  },
  {
    id: "electrical", label: "Electrical", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["ETN"], noPeers: true, note: "No similar companies on this board to compare — treated as neutral",
  },
  { id: "big-tech", label: "Big tech & platforms", metric: "peForward", metricLabel: "Price vs expected earnings", tickers: BIG_TECH },
  {
    id: "software", label: "Software", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: SOFTWARE, anchorTickers: BIG_TECH, anchorLabel: "Big-tech middle value",
    note: "Only two companies here — compared with big tech instead",
  },
  {
    id: "energy", label: "Energy", metric: "evEbitda", metricLabel: "Price vs operating profit",
    tickers: ["XOM", "CVX", "COP", "EOG", "SLB"], note: "SLB provides oilfield services; it does not produce oil",
  },
  { id: "pharma", label: "Pharma", metric: "peForward", metricLabel: "Price vs expected earnings", tickers: ["JNJ", "LLY"] },
  {
    id: "payer", label: "Health insurance", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["UNH"], noPeers: true, note: "No similar companies on this board to compare — treated as neutral",
  },
  { id: "staples", label: "Consumer staples", metric: "peForward", metricLabel: "Price vs expected earnings", tickers: ["PG", "KO"] },
  { id: "retail", label: "Retail", metric: "peForward", metricLabel: "Price vs expected earnings", tickers: ["WMT", "COST", "HD"] },
  { id: "industrials", label: "Industrials", metric: "peForward", metricLabel: "Price vs expected earnings", tickers: ["GE", "CAT", "LIN"] },
  {
    id: "bank", label: "Bank", metric: "bank", metricLabel: "Price vs expected earnings + book value",
    tickers: ["JPM"], noPeers: true, note: "No similar companies on this board to compare — treated as neutral",
  },
  {
    id: "utility", label: "Utility", metric: "peForward", metricLabel: "Price vs expected earnings",
    tickers: ["NEE"], noPeers: true, note: "No similar companies on this board to compare — treated as neutral",
  },
];

// ETFs carry no valuation multiple and no peer group.
export const ETF_TICKERS = new Set(["QQQ", "SPY", "XLE", "SCHD", "VIXY", "DRAM", "SMH", "VOO", "SCHG", "QUAL", "MOAT", "DGRO", "AVUV"]);

export function medianOf(vals: number[]): number | null {
  if (vals.length === 0) return null;
  const s = [...vals].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 === 1 ? s[m]! : Math.round(((s[m - 1]! + s[m]!) / 2) * 100) / 100;
}

// The display multiple for a metric off a snapshot-shaped row. Bank
// headlines on forward P/E with P/B beside it (see priceBook).
export function metricValueOf(
  row: { evSalesForward: number | null; peForward: number | null; evEbitda: number | null },
  metric: ValuationMetric,
): number | null {
  switch (metric) {
    case "evSalesForward": return row.evSalesForward;
    case "peForward": return row.peForward;
    case "evEbitda": return row.evEbitda;
    case "bank": return row.peForward;
    case "none": return null;
  }
}

export const peerGroupSchema = z.object({
  id: z.string(),
  label: z.string(),
  // Legacy field kept for payload compatibility: the metric key.
  primary: z.string(),
  tickers: z.array(z.string()),
  metric: valuationMetricSchema.default("peForward"),
  metricLabel: z.string().default("Price vs expected earnings"),
  // Median of the group's metric (anchor pool when anchored; null
  // for no-peer singletons — a name is never its own peer median).
  median: z.number().nullable().default(null),
  anchorLabel: z.string().nullable().default(null),
  note: z.string().nullable().default(null),
  noPeers: z.boolean().default(false),
  medianPeForward: z.number().nullable(),
  medianPeTrailing: z.number().nullable(),
  medianEvSales: z.number().nullable(),
  medianEvEbitda: z.number().nullable(),
  medianPriceSales: z.number().nullable(),
  basis: z.enum(["forward", "trailing"]).default("trailing"),
  medianEvSalesForward: z.number().nullable().default(null),
  peers: z.array(
    z.object({
      ticker: z.string(),
      peForward: z.number().nullable(),
      peTrailing: z.number().nullable(),
      evSales: z.number().nullable(),
      evEbitda: z.number().nullable(),
      priceSales: z.number().nullable(),
      priceBook: z.number().nullable().default(null),
      evSalesForward: z.number().nullable().default(null),
      evHistAvg: z.number().nullable().default(null),
    }),
  ),
});
export type PeerGroup = z.infer<typeof peerGroupSchema>;

export function buildPeerGroups(snaps: Snapshot[]): PeerGroup[] {
  const byTicker = new Map(snaps.map((s) => [s.ticker, s]));
  const out: PeerGroup[] = [];
  for (const g of PEER_GROUPS) {
    const members = g.tickers.map((t) => byTicker.get(t)).filter((s): s is Snapshot => s != null);
    if (members.length === 0) continue;
    const med = (rows: Snapshot[], f: (s: Snapshot) => number | null): number | null =>
      medianOf(rows.map(f).filter((v): v is number => v != null));
    const anchorMembers = (g.anchorTickers ?? [])
      .map((t) => byTicker.get(t))
      .filter((s): s is Snapshot => s != null);
    const median = g.noPeers
      ? null
      : med(anchorMembers.length > 0 ? anchorMembers : members, (s) => metricValueOf(s, g.metric));
    out.push({
      id: g.id,
      label: g.label,
      primary: g.metric,
      tickers: g.tickers,
      metric: g.metric,
      metricLabel: g.metricLabel,
      median,
      anchorLabel: g.anchorLabel ?? null,
      note: g.note ?? null,
      noPeers: g.noPeers ?? false,
      medianPeForward: med(members, (s) => s.peForward),
      medianPeTrailing: med(members, (s) => s.peTrailing),
      medianEvSales: med(members, (s) => s.evSales),
      medianEvEbitda: med(members, (s) => s.evEbitda),
      medianPriceSales: med(members, (s) => s.priceSales),
      basis: members.filter((s) => s.evSalesForward != null).length >= 3 ? ("forward" as const) : ("trailing" as const),
      medianEvSalesForward: med(members, (s) => s.evSalesForward),
      peers: members.map((s) => ({
        ticker: s.ticker,
        peForward: s.peForward,
        peTrailing: s.peTrailing,
        evSales: s.evSales,
        evEbitda: s.evEbitda,
        priceSales: s.priceSales,
        priceBook: s.priceBook ?? null,
        evSalesForward: s.evSalesForward,
        evHistAvg: s.evHistAvg,
      })),
    });
  }
  return out;
}

export function peerGroupFor(ticker: string, groups: PeerGroup[]): PeerGroup | null {
  return groups.find((g) => g.tickers.includes(ticker)) ?? null;
}
