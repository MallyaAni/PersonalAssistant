// Live decision strip + held/risk-transfer parsing, shared verbatim.
import { z } from "zod";
import { extSessionOf } from "./time";
import type { PriceSnapshot } from "./types";
import type { ZonesTrendlinesPayload } from "./zones";
import { analystStateSchema } from "./delta";

export const DECISION_PROXIMITY_ATR = 0.5;

export type DecisionZone = { lo: number; hi: number; touches: number };
export function decisionQuality(touches: number): "fragile" | "developing" | "established" {
  // trim_context.quality_label: <=1 fragile, <3 developing, else established.
  return touches <= 1 ? "fragile" : touches < 3 ? "developing" : "established";
}

export const decisionStripSchema = z.object({
  // TRIM_ON_CONFIRMED_CLOSE stays in the enum only so a desk
  // snapshot published before test #142 still parses; buildDecisionStrip
  // never emits it (confirmed-close break = information only).
  classification: z.enum(["WAIT", "TRIM_INTO_STRENGTH", "TRIM_ON_CONFIRMED_CLOSE"]),
  // The price every number below was computed from, with the session
  // it belongs to and that print's own time (null in the regular
  // session, where the board's Live stamp carries the poll time, and
  // for the Close fallback, where the zones as-of date names the
  // close). "Close" = no live session print: the last regular close.
  price: z.number(),
  priceSession: z.enum(["Live", "Pre-market", "After-hours", "Overnight", "Close"]),
  priceAt: z.string().nullable(),
  atr14: z.number(),
  // Operative support relative to the live price: the zone the price
  // sits inside ("inside"), the nearest zone below it ("above"), or —
  // price under every support zone — the nearest zone overhead
  // ("below": the price is below the zone). Distance is to the
  // zone's near edge, and 0 when inside (trim_context semantics).
  support: z
    .object({
      lo: z.number(),
      hi: z.number(),
      touches: z.number(),
      quality: z.enum(["fragile", "developing", "established"]),
      state: z.enum(["inside", "above", "below"]),
    })
    .nullable(),
  distUsd: z.number().nullable(),
  distPct: z.number().nullable(),
  distAtr: z.number().nullable(),
  // Nearest strength (resistance) zone: "below" = overhead, not yet
  // reached; "inside" / "above" = at or beyond it.
  strength: z
    .object({
      lo: z.number(),
      hi: z.number(),
      touches: z.number(),
      quality: z.enum(["fragile", "developing", "established"]),
      state: z.enum(["inside", "above", "below"]),
    })
    .nullable(),
  // ATR-scaled 1-day expected range around the live price.
  rangeLow: z.number(),
  rangeHigh: z.number(),
  // Information only (2026-12-29, test #142): the regular close that
  // closed below the prior session's support zone, and that zone.
  // A confirmed-close break is NEVER a trim instruction — the rule
  // lost to holding (−1.12pp/20 sessions after costs, 416 unseen
  // names) — so this rides beside a WAIT (or a strength trim the
  // live price earns on its own) as context, never as the call.
  brokenClose: z.object({ close: z.number(), lo: z.number(), hi: z.number() }).nullable(),
  // The risk-transfer mechanism's LIVE armed step for this name
  // (Ani, 2026-12-06; live-only since the 2026-12-29 conflicting-
  // signals fix): read from risk-transfer-state.json on the same
  // per-serve path as the holdings/zones reads — never computed
  // here, and attached only when liveRiskTransfers passes it (real
  // destination, in force). A trim-to-CASH arm (no eligible
  // destination = hold) and an expired/undated arm attach nothing,
  // so no "→ CASH 15%" suffix ever sits beside a WAIT chip. pct is
  // step_pct as a whole percent. Null when no live transfer entry
  // names this ticker (the normal state) or the state file is
  // missing/unreadable.
  transfer: z.object({ dest: z.string(), pct: z.number() }).nullable(),
  // Delta risk analyst live state (adopted 2026-12-13): attached from
  // delta-analyst-state.json like transfer; null when no state yet.
  analyst: analystStateSchema.nullable(),
});
export type DecisionStrip = z.infer<typeof decisionStripSchema>;

// The held set: the ticker keys of current-holdings.json, parsed
// tolerantly — a malformed file yields an empty set (no strips),
// never a guessed position.
export function parseHeldTickers(content: string): Set<string> {
  try {
    // position_details ONLY (2026-12-13): the notes `tickers` keys
    // carried stale names (CRWV/TSLL/RKLB/NXT) into POSITIONS.
    const raw = JSON.parse(content) as { position_details?: Record<string, { kind?: string }> };
    const out = new Set<string>();
    for (const [k, v] of Object.entries(raw.position_details ?? {}))
      if (!k.startsWith("_") && v?.kind && v.kind !== "none") out.add(k.toUpperCase());
    return out;
  } catch {
    return new Set<string>();
  }
}

export function buildDecisionStrip(zt: ZonesTrendlinesPayload | null, snap: PriceSnapshot, now: Date = new Date()): DecisionStrip | null {
  if (!zt || zt.source !== "file" || !(zt.atr14 > 0)) return null;
  const atr = zt.atr14;
  // The live price — resolved exactly as the chart's live line
  // resolves it (DetailView / ExtLine): regular session → the live
  // regular price; an extended session → its stored trade, only
  // when the stored session IS the live one; otherwise the last
  // regular close, labelled "Close".
  const session = extSessionOf(now);
  let price: number | null = null;
  let priceSession: DecisionStrip["priceSession"] = "Close";
  let priceAt: string | null = null;
  if (session === "regular") {
    price = snap.price;
    priceSession = "Live";
  } else if (session === "pre" || session === "post" || session === "overnight") {
    const label = session === "pre" ? "Pre-market" : session === "post" ? "After-hours" : "Overnight";
    if (snap.extPrice != null && snap.extSession === label) {
      price = snap.extPrice;
      priceSession = label;
      priceAt = snap.extAsOf;
    } else {
      price = snap.price;
    }
  } else {
    price = snap.price;
  }
  if (price == null || !(price > 0)) return null;
  const p = price;
  const r2 = (n: number) => Math.round(n * 100) / 100;

  // Support-side zones: the file's support list plus the zone the
  // file's close sits inside (trim_context treats inside_zone as
  // support-side context — while price holds in/above it, it is the
  // operative support). Resistance-side: the resistance list.
  const supZones: DecisionZone[] = [
    ...zt.supportZones.map((z) => ({ lo: z.lo, hi: z.hi, touches: z.touches })),
    ...(zt.insideZone ? [{ lo: zt.insideZone.lo, hi: zt.insideZone.hi, touches: zt.insideZone.touches }] : []),
  ];
  const resZones: DecisionZone[] = zt.resistanceZones.map((z) => ({ lo: z.lo, hi: z.hi, touches: z.touches }));
  const inZone = (z: DecisionZone) => p >= z.lo && p <= z.hi;

  const supInside = supZones.find(inZone) ?? null;
  const supBelow = supZones.filter((z) => z.hi < p).sort((a, b) => b.hi - a.hi)[0] ?? null;
  const supAbove = supZones.filter((z) => z.lo > p).sort((a, b) => a.lo - b.lo)[0] ?? null;
  const supportZone = supInside ?? supBelow ?? supAbove;
  const supportState: "inside" | "above" | "below" | null = !supportZone
    ? null
    : supInside
      ? "inside"
      : supBelow
        ? "above"
        : "below";
  // Distance to the support's near edge (trim_context: above a zone
  // the near edge is its high edge and the distance is price − hi;
  // below it, lo − price; INSIDE the zone the distance is 0 — the
  // price is at the level, tested-not-broken).
  let distUsd: number | null = null;
  if (supportZone && supportState) {
    distUsd = supportState === "inside" ? 0 : supportState === "above" ? p - supportZone.hi : supportZone.lo - p;
  }

  const resInside = resZones.find(inZone) ?? null;
  const resAbove = resZones.filter((z) => z.lo > p).sort((a, b) => a.lo - b.lo)[0] ?? null;
  const resBelow = resZones.filter((z) => z.hi < p).sort((a, b) => b.hi - a.hi)[0] ?? null;
  const strengthZone = resInside ?? resAbove ?? resBelow;
  const strengthState: "inside" | "above" | "below" | null = !strengthZone
    ? null
    : resInside
      ? "inside"
      : resAbove
        ? "below"
        : "above";

  // Confirmed-close break, INFORMATION ONLY since test #142
  // (2026-12-29): off the last regular CLOSE only
  // (zt.lastClose, the zones payload's verified close — a completed
  // session's close by construction, never an in-progress bar: see
  // buildZonesTrendlinesPayload / lastCompletedDailyBar): the close
  // below the nearest support-side zone overhead of it. The live
  // price plays no part in this branch — closes decide.
  const close = zt.lastClose;
  // Judge the break vs PRIOR session support when the payload
  // carries it (2026-12-29): same-close rebuilt zones relabel broken
  // support as resistance, so supZones can never contain a zone
  // overhead of the close it was built from.
  const priorSup = (zt.priorSupportZones ?? []).map((z) => ({ lo: z.lo, hi: z.hi, touches: z.touches }));
  const breakZones = priorSup.length > 0 ? priorSup : supZones;
  const brokenZone = breakZones.filter((z) => z.lo > close).sort((a, b) => a.lo - b.lo)[0] ?? null;
  const brokenClose = brokenZone ? { close, lo: brokenZone.lo, hi: brokenZone.hi } : null;

  // Classification precedence. trim_context judges ONE level per
  // call; the strip judges both operative levels at once, so when
  // the two proximity bands overlap the SUPPORT gate wins — that is
  // the gate's whole purpose (no trim language within 0.5 ATR above
  // an unbroken support), and it is what reproduces the verified
  // cases: IREN at $14.48 sits 0.45 ATR above the $13.56 support
  // AND 0.23 ATR below the $14.95–16.09 strength zone, and the
  // verified read is WAIT (selling into support), not a strength
  // trim. A price that has actually REACHED the strength zone
  // (inside / beyond it) is a different state — the sanctioned
  // execution — and outranks the proximity gate.
  // Test #142 (2026-12-29): the confirmed-close trim lost to
  // holding, so a broken close no longer classifies as a trim at
  // all — it is recorded in brokenClose as information and the
  // call stays WAIT unless the live price has reached strength,
  // which is a separate, sanctioned execution. A narrower break
  // rule may return only through the branch + backtest gate.
  let classification: DecisionStrip["classification"];
  if (strengthZone && (strengthState === "inside" || strengthState === "above")) {
    classification = "TRIM_INTO_STRENGTH";
  } else {
    // Everything else is WAIT: inside a support zone
    // (tested-not-broken); within the proximity band above an
    // unbroken support (the ATR gate — selling there is selling
    // into support); below a support on a live print the close has
    // not confirmed; or merely NEAR the strength zone without
    // entering it — proximity to strength is a watch, never an
    // entry, even within PROXIMITY_ATR of its near edge (Ani's
    // decision-label discipline, 2026-12-08: the pre-fix strip
    // printed TRIM_INTO_STRENGTH off that band, e.g. SNDK falling
    // ~0.4 ATR under its strength zone on 2026-12-08).
    classification = "WAIT";
  }

  const pub = (z: DecisionZone, state: "inside" | "above" | "below") => ({
    lo: z.lo,
    hi: z.hi,
    touches: z.touches,
    quality: decisionQuality(z.touches),
    state,
  });
  return {
    classification,
    price: p,
    priceSession,
    priceAt,
    atr14: atr,
    support: supportZone && supportState ? pub(supportZone, supportState) : null,
    distUsd: distUsd != null ? r2(distUsd) : null,
    distPct: distUsd != null ? r2((distUsd / p) * 100) : null,
    distAtr: distUsd != null ? r2(distUsd / atr) : null,
    strength: strengthZone && strengthState ? pub(strengthZone, strengthState) : null,
    rangeLow: r2(p - atr),
    rangeHigh: r2(p + atr),
    brokenClose,
    // Attached by getDashboard from the risk-transfer state file;
    // the strip computation itself never knows about transfers.
    transfer: null,
    analyst: null,
  };
}

// Parse risk-transfer-state.json into per-source armed steps, keyed
// by the SOURCE ticker (uppercased). Tolerant by design: a malformed
// doc, a missing transfers array, or an entry without a usable
// source / step_pct / action simply contributes nothing — the chip
// then renders exactly as it did before the mechanism existed.
// "transfer" needs a non-empty destination ticker; "trim_to_cash"
// (destination null) reads as CASH. pct is step_pct rounded to the
// nearest whole percent (a halved 7.5% step reads 8%).
export function parseRiskTransfers(content: string): Map<string, { dest: string; pct: number }> {
  const out = new Map<string, { dest: string; pct: number }>();
  let doc: unknown;
  try {
    doc = JSON.parse(content);
  } catch {
    return out;
  }
  if (!doc || typeof doc !== "object") return out;
  const transfers = (doc as Record<string, unknown>).transfers;
  if (!Array.isArray(transfers)) return out;
  for (const raw of transfers) {
    if (!raw || typeof raw !== "object") continue;
    const e = raw as Record<string, unknown>;
    const source = typeof e.source === "string" ? e.source.trim().toUpperCase() : "";
    const stepPct = typeof e.step_pct === "number" && Number.isFinite(e.step_pct) ? e.step_pct : null;
    if (!source || stepPct == null) continue;
    const pct = Math.round(stepPct * 100);
    if (e.action === "transfer") {
      const dest = typeof e.destination === "string" ? e.destination.trim().toUpperCase() : "";
      if (!dest) continue;
      out.set(source, { dest, pct });
    } else if (e.action === "trim_to_cash") {
      out.set(source, { dest: "CASH", pct });
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Rotation donut (Ani, 2026-12-06: "make the rotation like a pie chart
// or some sort of easy visual on the main screen") — where Ani's equity
// actually sits right now, one segment per held SHARES position, sized
// by share of total held equity. ACCOUNT SCOPE (Ani, 2026-12-07:
// "just consider the individual account for the chart. Because there
// are no leveraged products in it"): the donut counts ONLY the
// Individual account — share counts are the per-account Individual
// splits from current-holdings.json's `position_details[].accounts`
// (IREN 8,405 of 8,514; the 109 HSA shares are out), so IRE — held
// only in the Roth / Rollover accounts — is excluded outright rather
// than folded, and the total is Individual-account equity only. The
// 2026-12-06 IRE fold in buildRotation remains only as the guard for
// an entry with no `accounts` split. Sources, all read fresh on the
// same per-serve path as the decision chips: share counts from
// current-holdings.json's structured `position_details` (the holdings
// file of record — kind "shares" only; short puts and "none" entries
// are not equity segments), prices from the board's own snapshots
// resolved exactly as the decision strip resolves them (the live
// session's price while a session is live, the regular close
// otherwise) with the zones file's verified last_close as the
// fallback for held names the board carries no snapshot for —
// never the overnight writer file, whose IRE entry merely
// repeats IREN's price. Cash is a segment only when the holdings file
// carries a structured cash figure (a top-level cash / cash_usd
// number or a position_details entry of kind "cash"); the file
// carries none today, so no cash segment renders — cash is never
// parsed out of the free-text position notes. NEVER SHOWN (Ani,
// restated 2026-12-07): AVAV and any position of one share or fewer
// are excluded outright — never a segment, never folded into
// "Other", never in the total, and skipped before pricing so they
// can never hide the donut. Remaining micro positions (under
// $1,000 — Ani's own small-position line) fold into one "Other"
// slice. If ANY in-scope shares position has no usable price
// the whole payload is null: the visual hides rather than show wrong
// weights. The flow overlay is the risk-transfer state file verbatim
// (armed transfers; brake removed 2026-12-14); the basket label is the #72 track's own
// stance (strategyTrack), falling back to the state file's regime
// block — never invented.
// ---------------------------------------------------------------------------
