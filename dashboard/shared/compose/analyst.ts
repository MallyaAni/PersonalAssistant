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

// Compressed detail wording (Ani, 2026-12-25: "too much going on
// in the ticker details… try to compress, for all tickers"): one
// short clause per factor, numbers live in the valuation strip
// only — never repeated in the Value line.
export function fundReason(snap: Snapshot, rec: ToneRecord | null): string {
  if (rec && (rec.revenue_usd_m != null || rec.net_income_usd_m != null || rec.gross_margin_pct != null)) {
    const parts: string[] = [];
    if (rec.revenue_usd_m != null) parts.push(`${moneyM(rec.revenue_usd_m)} revenue`);
    if (rec.gross_margin_pct != null) parts.push(`${fmt(rec.gross_margin_pct, rec.gross_margin_pct % 1 === 0 ? 0 : 1)}% gross margin`);
    if (rec.net_income_usd_m != null)
      parts.push(rec.net_income_usd_m >= 0 ? `${moneyM(rec.net_income_usd_m)} profit` : `${moneyM(Math.abs(rec.net_income_usd_m))} loss`);
    return `${parts.join(", ")} last quarter`;
  }
  const parts: string[] = [];
  if (snap.revenueGrowth != null)
    parts.push(`revenue ${snap.revenueGrowth >= 0 ? "up" : "down"} ${fmt(Math.abs(snap.revenueGrowth), 0)}% from a year ago`);
  if (snap.profitMargin != null && snap.profitMargin !== 0)
    parts.push(`${fmt(snap.profitMargin, 0)}% net margin`);
  if (parts.length > 0) return capSentence(parts.join(", ")).replace(/\.$/, "");
  return "No filing figures on file";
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
// Verdict only — the multiples themselves are in the valuation
// strip directly below; repeating them here was the duplication
// Ani flagged (2026-12-25).
export function valueReason(snap: Snapshot, group: PeerGroup | null): string {
  if (ETF_TICKERS.has(snap.ticker)) return "Fund — no single-company value; neutral";
  if (!group) return "No peer group on file; neutral";
  const verdictOf = (r: number): string =>
    r <= 0.55 ? "Far cheaper than peers" : r <= 0.85 ? "Cheaper than peers" : r <= 1.15 ? "About in line with peers" : r <= 1.6 ? "Pricier than peers" : "Far pricier than peers";
  if (group.metric === "bank") return "No peer banks on board; neutral";
  const value = metricValueOf(snap, group.metric);
  if (value == null) return `${group.metricLabel} unavailable; neutral`;
  const memoryTail = group.id === "memory" ? " — peak earnings can flatter it" : "";
  if (group.noPeers || group.median == null) return `No peers on board to compare; neutral${memoryTail}`;
  return `${verdictOf(value / group.median)}${memoryTail}`;
}

export function rotReason(ticker: string, snap: Snapshot, allSnaps: Snapshot[]): string {
  if (snap.ret1m == null) return "No recent comparison data";
  const group = PEER_GROUPS.find((g) => g.tickers.includes(ticker)) ?? null;
  let refLabel: string | null = null;
  let refNoun = "peers";
  let refMedian: number | null = null;
  if (group) {
    const rets = group.tickers
      .map((t) => allSnaps.find((s) => s.ticker === t)?.ret1m ?? null)
      .filter((v): v is number => v != null);
    if (rets.length >= 3) {
      refMedian = medianOf(rets);
      refLabel = "peers";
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
  if (refMedian == null || refLabel == null) return "No recent comparison data";
  const diff = snap.ret1m - refMedian;
  const verdict = diff >= 3 ? `leading ${refNoun}` : diff <= -3 ? `lagging ${refNoun}` : `moving with ${refNoun}`;
  return `${signedPct(snap.ret1m)} past month vs ${signedPct(refMedian)} ${refLabel} — ${verdict}`;
}

export function sentReason(rec: ToneRecord | null): { text: string; date: string | null } {
  if (!rec || !rec.summary || rec.summary.trim() === "")
    return { text: "No release scored yet", date: null };
  // Drop long parenthetical asides, then cap at ~175 chars on a
  // word boundary — verdict + key number survive, detail goes.
  let s = rec.summary.trim().replace(/\s*\([^)]{25,}\)/g, "");
  if (s.length > 175) {
    const cut = s.slice(0, 175);
    const sp = cut.lastIndexOf(" ");
    s = `${(sp > 100 ? cut.slice(0, sp) : cut).trim().replace(/[,;:]$/, "")}…`;
  }
  return { text: s, date: rec.reaction_date };
}

// Look-through reasons arrive as full sentences from the grading
// run; compress the boilerplate for display (2026-12-25) while
// keeping holdings, weights, coverage and low-coverage warnings.
export function compressLookthrough(r: { fund: string; value: string; rot: string; sent: string }): {
  fund: string; value: string; rot: string; sent: string;
} {
  const fund = r.fund
    .replace(/^Graded by what it holds(?: \([^)]*\))?:\s*/, "Holdings: ")
    .replace(/(\d+)% of the fund is (?:counted as )?graded(?: from the listed holdings)?; the other \d+% counts as neutral[^.]*\./, "$1% graded, rest neutral.")
    .replace(/Coverage is low, so this grade is only a weak read on the fund, not a full judgment\./, "Low coverage — weak read only.")
    .replace(/None of the listed largest holdings is graded, so this C is a no-opinion, not a judgment that the fund is weak\./, "No graded holdings — C is no-opinion, not weak.")
    .replace(/\.$/, "");
  const value = r.value
    .replace(/^No single valuation multiple for a fund — the value read is the weighted value stance of its graded holdings\.?$/, "From graded holdings, by weight")
    .replace(/^No single valuation multiple for a fund, and none of its listed largest holdings is graded, so there is no value read\.?$/, "No graded holdings — no value read")
    .replace(/\.$/, "");
  const rot = r.rot
    .replace(/^Rotation read comes from its graded holdings, weighted by fund weight\.?$/, "From graded holdings, by weight")
    .replace(/^No graded holdings in the listed largest holdings, so there is no rotation read\.?$/, "No graded holdings — no read")
    .replace(/\.$/, "");
  const sent = r.sent
    .replace(/^Earnings read is the weighted earnings stance of its graded holdings;?\s*/, "")
    .replace(/^No graded holdings in the listed largest holdings, so there is no earnings read\.?$/, "No graded holdings — no read")
    .replace(/^./, (c) => c.toUpperCase())
    .replace(/\.$/, "");
  return { fund, value, rot, sent: sent === "" ? "From graded holdings, by weight" : sent };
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
      reasons: { ...compressLookthrough(args.entry.lookthroughReasons), sentDate: null },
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
