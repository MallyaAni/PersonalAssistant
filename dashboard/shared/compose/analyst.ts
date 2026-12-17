// Analyst reason sentences, shared verbatim.
import { z } from "zod";
import { toneReleaseFileSchema, type AnalystReasons, type ToneRecord } from "./grades";
import { PEER_GROUPS, ETF_TICKERS, medianOf, metricValueOf, type PeerGroup } from "./peers";
import type { Snapshot } from "./snapshot";
import { fmt } from "./technicals";

export function pickToneRecord(content: string, asOfDate: string | null): ToneRecord | null {
  let parsed: z.infer<typeof toneReleaseFileSchema>;
  try {
    parsed = toneReleaseFileSchema.parse(JSON.parse(content));
  } catch {
    return null;
  }
  const sorted = [...parsed.records].sort((a, b) => a.reaction_date.localeCompare(b.reaction_date));
  let pick: ToneRecord | null = null;
  for (const r of sorted) {
    if (asOfDate == null || r.reaction_date <= asOfDate) pick = r;
  }
  return pick;
}

export function moneyM(millions: number): string {
  const abs = Math.abs(millions);
  if (abs >= 1000) return `$${fmt(millions / 1000, abs >= 10000 ? 0 : 1)}B`;
  return `$${fmt(millions, 0)}M`;
}

export function signedPct(v: number, digits = 0): string {
  return `${v < 0 ? "−" : "+"}${fmt(Math.abs(v), digits)}%`;
}

export function capSentence(s: string): string {
  const t = s.trim();
  if (!t) return t;
  const c = t.charAt(0).toUpperCase() + t.slice(1);
  return /[.!?…]$/.test(c) ? c : `${c}.`;
}

export function fundReason(snap: Snapshot, rec: ToneRecord | null): string {
  if (rec && (rec.revenue_usd_m != null || rec.net_income_usd_m != null || rec.gross_margin_pct != null)) {
    const parts: string[] = [];
    if (rec.revenue_usd_m != null) parts.push(`${moneyM(rec.revenue_usd_m)} revenue`);
    if (rec.gross_margin_pct != null) parts.push(`${fmt(rec.gross_margin_pct, rec.gross_margin_pct % 1 === 0 ? 0 : 1)}% gross margin`);
    if (rec.net_income_usd_m != null)
      parts.push(rec.net_income_usd_m >= 0 ? `${moneyM(rec.net_income_usd_m)} net income` : `a ${moneyM(Math.abs(rec.net_income_usd_m))} net loss`);
    return capSentence(`last reported quarter: ${parts.join(", ")}`);
  }
  const parts: string[] = [];
  if (snap.revenueGrowth != null)
    parts.push(`revenue ${snap.revenueGrowth >= 0 ? "up" : "down"} ${fmt(Math.abs(snap.revenueGrowth), 0)}% year over year`);
  if (snap.profitMargin != null && snap.profitMargin !== 0)
    parts.push(snap.profitMargin > 0 ? `profitable, ${fmt(snap.profitMargin, 0)}% net margin` : `loss-making, ${fmt(snap.profitMargin, 0)}% net margin`);
  if (parts.length > 0) return capSentence(parts.join("; "));
  return "No recent filing figures on file.";
}

export function multS(v: number): string {
  return `${fmt(v, 1)}×`;
}

// Value reason (2026-12-15 audit): cite the name's own display
// metric (peers.ts — EV/Fwd Sales neoclouds, Fwd P/E profitable,
// EV/EBITDA energy, P/E + P/B JPM) against its true peer-group
// MEDIAN (anchor median for the two-name EDA/software groups,
// labelled). It states the multiple and the comparison only; it
// does not claim the display metric produced the value stance —
// the stance is the grades run's, on the aligned metric. Missing
// multiple = n/a and neutral, never a substituted basis.
export function valueReason(snap: Snapshot, group: PeerGroup | null): string {
  if (ETF_TICKERS.has(snap.ticker)) return "Fund (ETF) — no single-company value score; treated as neutral.";
  if (!group) return "No similar companies on file to compare; treated as neutral.";
  const verdictOf = (r: number): string =>
    r <= 0.55 ? "far cheaper than its peers" : r <= 0.85 ? "cheaper than its peers" : r <= 1.15 ? "about in line with its peers" : r <= 1.6 ? "pricier than its peers" : "far pricier than its peers";
  if (group.metric === "bank") {
    const pe = snap.peForward != null ? `${multS(snap.peForward)} price vs expected earnings` : "price vs expected earnings not available";
    const pb = snap.priceBook != null ? `${multS(snap.priceBook)} price vs book value` : "price vs book value not available";
    return capSentence(`${pe} and ${pb}; no similar banks on this board to compare — treated as neutral`);
  }
  const value = metricValueOf(snap, group.metric);
  const metricName =
    group.metric === "evSalesForward" ? "price vs expected sales" : group.metric === "evEbitda" ? "price vs operating profit" : "price vs expected earnings";
  if (value == null) {
    return capSentence(`${group.metricLabel} not available — no reliable figure on file; treated as neutral, nothing substituted`);
  }
  const memoryTail =
    group.id === "memory"
      ? snap.evEbitda != null
        ? `; price vs operating profit ${multS(snap.evEbitda)} — peak earnings can make it look cheaper than it is`
         : "; peak earnings can make it look cheaper than it is"
      : "";
  if (group.noPeers || group.median == null) {
    return capSentence(`${multS(value)} ${metricName}; ${group.note?.toLowerCase() ?? "no similar companies to compare"} — treated as neutral${memoryTail}`);
  }
  const anchor = group.anchorLabel ? ` (${group.anchorLabel.toLowerCase()})` : "";
  return capSentence(
    `${multS(value)} ${metricName} vs ${multS(group.median)} for the middle ${group.label} company${anchor} — ${verdictOf(value / group.median)}${memoryTail}`,
  );
}

export function rotReason(ticker: string, snap: Snapshot, allSnaps: Snapshot[]): string {
  if (snap.ret1m == null) return "No recent relative-performance data on file.";
  const group = PEER_GROUPS.find((g) => g.tickers.includes(ticker)) ?? null;
  let refLabel: string | null = null;
  let refNoun = "similar companies";
  let refMedian: number | null = null;
  if (group) {
    const rets = group.tickers
      .map((t) => allSnaps.find((s) => s.ticker === t)?.ret1m ?? null)
      .filter((v): v is number => v != null);
    if (rets.length >= 3) {
      refMedian = medianOf(rets);
      refLabel = `similar ${group.label} companies`;
    }
  }
  if (refMedian == null) {
    // Market reference: QQQ for every other name; for QQQ itself,
    // SPY (a name is never compared against itself).
    const refTicker = ticker === "QQQ" ? "SPY" : "QQQ";
    const ref = allSnaps.find((s) => s.ticker === refTicker);
    if (ref && ref.ret1m != null) {
      refMedian = ref.ret1m;
      refLabel = refTicker;
      refNoun = "the market";
    }
  }
  if (refMedian == null || refLabel == null) return "No recent relative-performance data on file.";
  const diff = snap.ret1m - refMedian;
  const verdict = diff >= 3 ? `leading ${refNoun}` : diff <= -3 ? `lagging ${refNoun}` : `moving with ${refNoun}`;
  return capSentence(
    `${snap.ret1m >= 0 ? "up" : "down"} ${fmt(Math.abs(snap.ret1m), 0)}% over the past month vs ${signedPct(refMedian)} for ${refLabel} — ${verdict}`,
  );
}

export function sentReason(rec: ToneRecord | null): { text: string; date: string | null } {
  if (!rec || !rec.summary || rec.summary.trim() === "")
    return { text: "No earnings release has been scored for this name yet.", date: null };
  let s = rec.summary.trim();
  if (s.length > 220) {
    const cut = s.slice(0, 220);
    const sp = cut.lastIndexOf(" ");
    s = `${(sp > 120 ? cut.slice(0, sp) : cut).trim()}…`;
  }
  return { text: s, date: rec.reaction_date };
}

// The analyst strip composition (one code path): grade + veto cap +
// one reason sentence per analyst from served facts + tone record.
export function buildAnalyst(args: {
  ticker: string;
  entry: {
    grade: string;
    vetoCap: string | null;
    action?: string | null;
    lookthroughReasons?: { fund: string; value: string; rot: string; sent: string } | null;
  } | null;
  snap: Snapshot;
  allSnaps: Snapshot[];
  valuationPeerGroup: PeerGroup | null;
  toneRec: ToneRecord | null;
  toneStale: boolean;
}): {
  grade: string;
  vetoCap: string | null;
  toneStale: boolean;
  action: string | null;
  reasons: AnalystReasons;
} | null {
  if (!args.entry) return null;
  // Look-through fund (DRAM / SMH): the grading run's reasons are
  // the explanation — graded by what it holds, coverage disclosed.
  // The generic composed fund wording ("no filing figures",
  // "treated as neutral") would contradict the grade.
  if (args.entry.lookthroughReasons) {
    return {
      grade: args.entry.grade,
      vetoCap: args.entry.vetoCap,
      toneStale: args.toneStale,
      action: args.entry.action ?? null,
      reasons: { ...args.entry.lookthroughReasons, sentDate: null },
    };
  }
  const sent = sentReason(args.toneRec);
  return {
    grade: args.entry.grade,
    vetoCap: args.entry.vetoCap,
    toneStale: args.toneStale,
    action: null,
    reasons: {
      fund: fundReason(args.snap, args.toneRec),
      value: valueReason(args.snap, args.valuationPeerGroup),
      rot: rotReason(args.ticker, args.snap, args.allSnaps),
      sent: sent.text,
      sentDate: sent.date,
    },
  };
}
