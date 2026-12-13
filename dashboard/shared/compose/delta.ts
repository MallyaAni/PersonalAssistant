// Delta risk analyst live state (adopted live 2026-12-13, Ani direction).
// Written by the delta-risk-analyst hook to hidden_files/
// delta-analyst-state.json on every evaluation; read verbatim by both
// the dashboard server and the desk snapshot builder (parity: one
// source, one parser). Never computed here.
import { z } from "zod";

export const analystStructureSchema = z.object({
  expiryDays: z.number(),
  strikeDistPct: z.number(),
  sleevePct: z.number(),
  premiumMidPctSpot: z.number().nullable(),
  ddImprovePp: z.number().nullable(),
  assignmentRate: z.number().nullable(),
});

export const analystStateSchema = z.object({
  // CONVERT = strength trigger live; WATCH = held, not triggered.
  state: z.enum(["CONVERT", "WATCH"]),
  price: z.number().nullable(),
  distPct: z.number().nullable(), // % above operative support top
  ret5Pct: z.number().nullable(),
  ext9Pct: z.number().nullable(),
  combinedScore: z.number().nullable(), // Test #111 alignment, -1..1
  // Trigger distance: pp of support-distance still needed (0 = triggered
  // on distance; ret5 leg shown separately).
  distToTriggerPp: z.number().nullable(),
  best: analystStructureSchema.nullable(),
  runnerUp: analystStructureSchema.nullable(),
  asOf: z.string().nullable(),
});
export type AnalystState = z.infer<typeof analystStateSchema>;

const num = (v: unknown): number | null =>
  typeof v === "number" && Number.isFinite(v) ? v : null;

function parseStructure(raw: unknown): z.infer<typeof analystStructureSchema> | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as Record<string, unknown>;
  const expiry = num(r.expiry_days);
  const strike = num(r.strike_dist);
  const sleeve = num(r.sleeve);
  if (expiry == null || strike == null || sleeve == null) return null;
  return {
    expiryDays: expiry,
    strikeDistPct: Math.round(strike * 100),
    sleevePct: Math.round(sleeve * 100),
    premiumMidPctSpot: num(r.premium_mid_pct_spot),
    ddImprovePp: num(r.dd_improve_pp),
    assignmentRate: num(r.assignment_rate),
  };
}

// Parse delta-analyst-state.json: { tickers: { TICKER: {...} } }.
// Tolerant: malformed/missing yields empty map, surfaces render as before.
export function parseAnalystStates(content: string): Map<string, AnalystState> {
  const out = new Map<string, AnalystState>();
  let doc: unknown;
  try {
    doc = JSON.parse(content);
  } catch {
    return out;
  }
  const tickers = (doc as Record<string, unknown>)?.tickers;
  if (!tickers || typeof tickers !== "object") return out;
  for (const [t, raw] of Object.entries(tickers as Record<string, unknown>)) {
    if (!raw || typeof raw !== "object") continue;
    const r = raw as Record<string, unknown>;
    const distPct = num(r.dist_pct);
    const rec = (r.recommendation ?? {}) as Record<string, unknown>;
    out.set(t.toUpperCase(), {
      state: r.trigger === true ? "CONVERT" : "WATCH",
      price: num(r.price),
      distPct,
      ret5Pct: num(r.ret5_pct),
      ext9Pct: num(r.ext9_pct),
      combinedScore: num(r.combined_score),
      distToTriggerPp: distPct == null ? null : Math.max(0, Math.round((10 - distPct) * 10) / 10),
      best: parseStructure(rec.best),
      runnerUp: parseStructure(rec.runner_up),
      asOf: typeof r.ts === "string" ? r.ts : null,
    });
  }
  return out;
}
