// Analyst reason sentences, shared verbatim.
import { z } from "zod";
import { toneReleaseFileSchema, type AnalystReasons, type ToneRecord } from "./grades";
import { PEER_GROUPS, medianOf, type PeerGroup } from "./peers";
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

export function valueReason(snap: Snapshot, group: PeerGroup | null): string {
  if (snap.evSalesForward != null && group) {
    const vals = group.peers.map((p) => p.evSalesForward).filter((v): v is number => v != null);
    if (vals.length >= 2) {
      const avg = vals.reduce((a, b) => a + b, 0) / vals.length;
      const r = snap.evSalesForward / avg;
      const verdict =
        r <= 0.55 ? "far cheaper than its peers" : r <= 0.85 ? "cheaper than its peers" : r <= 1.15 ? "about in line with its peers" : r <= 1.6 ? "pricier than its peers" : "far pricier than its peers";
      return capSentence(`${multS(snap.evSalesForward)} forward sales vs a ${multS(avg)} peer average — ${verdict}`);
    }
  }
  if (snap.evSales != null && group?.medianEvSales != null) {
    const r = snap.evSales / group.medianEvSales;
    const verdict =
      r <= 0.55 ? "far cheaper than its peers" : r <= 0.85 ? "cheaper than its peers" : r <= 1.15 ? "about in line with its peers" : r <= 1.6 ? "pricier than its peers" : "far pricier than its peers";
    return capSentence(`${multS(snap.evSales)} trailing sales vs a ${multS(group.medianEvSales)} peer median — ${verdict}`);
  }
  if (snap.evSalesForward != null && snap.evHistAvg != null && snap.evHistAvg > 0) {
    const r = snap.evSalesForward / snap.evHistAvg;
    return capSentence(`${multS(snap.evSalesForward)} forward sales vs its own ${multS(snap.evHistAvg)} history average — ${r < 0.85 ? "cheaper than its own history" : r > 1.15 ? "pricier than its own history" : "in line with its own history"}`);
  }
  if (snap.evSalesForward != null) return capSentence(`${multS(snap.evSalesForward)} forward sales; no peer or history anchor on file`);
  return "No reliable sales multiple to compare with peers.";
}

export function rotReason(ticker: string, snap: Snapshot, allSnaps: Snapshot[]): string {
  if (snap.ret1m == null) return "No recent relative-performance data on file.";
  const group = PEER_GROUPS.find((g) => g.tickers.includes(ticker)) ?? null;
  let refLabel: string | null = null;
  let refNoun = "its basket";
  let refMedian: number | null = null;
  if (group) {
    const rets = group.tickers
      .map((t) => allSnaps.find((s) => s.ticker === t)?.ret1m ?? null)
      .filter((v): v is number => v != null);
    if (rets.length >= 3) {
      refMedian = medianOf(rets);
      refLabel = `the ${group.label} basket`;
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
  entry: { grade: string; vetoCap: string | null } | null;
  snap: Snapshot;
  allSnaps: Snapshot[];
  valuationPeerGroup: PeerGroup | null;
  toneRec: ToneRecord | null;
  toneStale: boolean;
}): { grade: string; vetoCap: string | null; toneStale: boolean; reasons: AnalystReasons } | null {
  if (!args.entry) return null;
  const sent = sentReason(args.toneRec);
  return {
    grade: args.entry.grade,
    vetoCap: args.entry.vetoCap,
    toneStale: args.toneStale,
    reasons: {
      fund: fundReason(args.snap, args.toneRec),
      value: valueReason(args.snap, args.valuationPeerGroup),
      rot: rotReason(args.ticker, args.snap, args.allSnaps),
      sent: sent.text,
      sentDate: sent.date,
    },
  };
}
