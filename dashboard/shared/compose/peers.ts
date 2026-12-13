// Peer groups, shared verbatim.
import { z } from "zod";
import type { Snapshot } from "./snapshot";

// ---------------------------------------------------------------------------
// Sector (peer) groups for the valuation read. The group's MEDIAN
// multiple is the sector's going rate — the market's price for that
// kind of name — and each name's discount / premium is measured
// against it (the client renders "Sector 24.6× fwd P/E · this name
// 18.2× · 26% below sector — CHEAP"). Membership is by business, not
// by the #72 baskets, except Memory which is the same four names.
// `primary` is the metric the sector is priced on: EV/Sales for the
// loss-making builders (Ani's standing rule: no forward P/E for
// loss-making neoclouds — EV/Sales, EV/EBITDA), forward P/E elsewhere.
// ETFs (QQQ / SPY / XLE / SCHD / VIXY) belong to no group and carry no
// sector read.
// ---------------------------------------------------------------------------
export const PEER_GROUPS: { id: string; label: string; primary: "peForward" | "evSales"; tickers: string[] }[] = [
  { id: "neoclouds", label: "Neoclouds", primary: "evSales", tickers: ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"] },
  { id: "memory", label: "Memory", primary: "peForward", tickers: ["MU", "WDC", "STX", "SNDK"] },
  {
    id: "semis",
    label: "Semis & equipment",
    primary: "peForward",
    tickers: ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC", "LRCX", "SNPS", "CDNS", "COHR", "CRDO"],
  },
  { id: "ai-hardware", label: "AI hardware & networking", primary: "peForward", tickers: ["ANET", "CLS", "ETN"] },
  { id: "big-tech", label: "Big tech & platforms", primary: "peForward", tickers: ["MSFT", "GOOGL", "META", "AAPL", "ORCL", "PLTR"] },
  { id: "energy", label: "Energy", primary: "peForward", tickers: ["XOM", "CVX", "COP", "EOG", "SLB"] },
  { id: "healthcare", label: "Healthcare", primary: "peForward", tickers: ["JNJ", "UNH", "LLY"] },
  { id: "consumer", label: "Consumer & retail", primary: "peForward", tickers: ["PG", "KO", "WMT", "COST", "HD"] },
  { id: "industrials", label: "Industrials & diversified", primary: "peForward", tickers: ["GE", "CAT", "NEE", "LIN", "JPM"] },
];

export function medianOf(vals: number[]): number | null {
  if (vals.length === 0) return null;
  const s = [...vals].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 === 1 ? s[m]! : Math.round(((s[m - 1]! + s[m]!) / 2) * 100) / 100;
}

export const peerGroupSchema = z.object({
  id: z.string(),
  label: z.string(),
  primary: z.enum(["peForward", "evSales"]),
  tickers: z.array(z.string()),
  medianPeForward: z.number().nullable(),
  medianPeTrailing: z.number().nullable(),
  medianEvSales: z.number().nullable(),
  medianEvEbitda: z.number().nullable(),
  medianPriceSales: z.number().nullable(),
  // Same-basis rule (2026-11-13): the group's comparison basis is
  // "forward" (EV / fwd sales, NTM) when ≥3 members carry a reliable
  // forward multiple, else the WHOLE group — headline and median
  // together — falls back to trailing EV/S. medianEvSalesForward is
  // computed ONLY from members that have a forward multiple; a peer
  // without one is excluded from the median (shown n/a in the
  // table), never substituted with its trailing figure.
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
    const med = (f: (s: Snapshot) => number | null): number | null =>
      medianOf(members.map(f).filter((v): v is number => v != null));
    out.push({
      id: g.id,
      label: g.label,
      primary: g.primary,
      tickers: g.tickers,
      medianPeForward: med((s) => s.peForward),
      medianPeTrailing: med((s) => s.peTrailing),
      medianEvSales: med((s) => s.evSales),
      medianEvEbitda: med((s) => s.evEbitda),
      medianPriceSales: med((s) => s.priceSales),
      basis: members.filter((s) => s.evSalesForward != null).length >= 3 ? ("forward" as const) : ("trailing" as const),
      medianEvSalesForward: med((s) => s.evSalesForward),
      peers: members.map((s) => ({
        ticker: s.ticker,
        peForward: s.peForward,
        peTrailing: s.peTrailing,
        evSales: s.evSales,
        evEbitda: s.evEbitda,
        priceSales: s.priceSales,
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
