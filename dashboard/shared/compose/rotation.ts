// Rotation donut + holdings/risk-state parsing, shared verbatim.
import { z } from "zod";
import { extSessionOf, nextNyseSession, todayET } from "./time";
import type { PriceSnapshot } from "./types";
import { regimeOnOf, type StrategyTrack } from "./strategy";
import type { ZonesFileEntry } from "./zones";

export const rotationSegmentSchema = z.object({
  // Ticker, or "CASH" / "OTHER" for the folded slices.
  ticker: z.string(),
  value: z.number(),
  // Share of total held equity, percent (0–100, 2dp).
  pct: z.number(),
});
export const rotationSchema = z.object({
  // The chart's account scope (Ani, 2026-12-07): the Individual
  // account only — it holds no leveraged products, so the leveraged
  // IRE (Roth / Rollover only) never enters the chart at all, and
  // IREN counts at its Individual shares (8,405 of 8,514; 109 sit in
  // the HSA). Segments and total are Individual-account equity only.
  scope: z.literal("individual"),
  segments: z.array(rotationSegmentSchema),
  total: z.number(),
  transfers: z.array(z.object({ source: z.string(), dest: z.string(), pct: z.number() })),
  // The #72 rotation's active basket, e.g. "QQQ (risk-off)"; null
  // when neither the track nor the state file names one.
  basketLabel: z.string().nullable(),
  // The risk-transfer state file's own as-of date (YYYY-MM-DD).
  asOf: z.string().nullable(),
});
export type Rotation = z.infer<typeof rotationSchema>;

// ---------------------------------------------------------------------------
// Status pill (Ani, 2026-12-06: "will you be having a status indicator
// that matches the alerts?") — ONE state at the very top of the main
// board, composed from the SAME state files the alert system itself
// runs on, never from a separate computation, so the board can never
// disagree with an alert Ani received:
//   1. armed transfer — risk-transfer-state.json's transfers list
//      (the file the arm alerts read): "→ ORCL 15%".
//   2. VWAP extension fired — the iren-vwap-fade-alerts hook's own
//      state file, which records the ET times it actually sent an
//      extension alert; shown only when its date IS today's ET session
//      ("VWAP ext · fired 10:31"). An unreadable state file removes
//      this state silently — no VWAP is ever computed here.
//   3. otherwise the calm default: "Wait".
// (Drawdown brake removed by Ani 2026-12-14.)
// Staleness: a risk-transfer state whose as_of is before today's ET
// date renders muted + dated (stale=true) — the engine arms on a
// close, so a prior-close arm is the one in force for the next
// session. It stops being a live instruction only when it has
// expired or names no destination (liveRiskTransfers below,
// 2026-12-29 conflicting-signals fix).
// ---------------------------------------------------------------------------

export function parseHoldingsPositions(content: string): {
  shares: Map<string, number>;
  individual: Map<string, number>;
  cash: number | null;
} {
  const shares = new Map<string, number>();
  const individual = new Map<string, number>();
  let cash: number | null = null;
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    const topCash = raw.cash_usd ?? raw.cash;
    if (typeof topCash === "number" && Number.isFinite(topCash) && topCash > 0) cash = topCash;
    const details = raw.position_details;
    if (details && typeof details === "object" && !Array.isArray(details)) {
      for (const [k, v] of Object.entries(details as Record<string, unknown>)) {
        if (!v || typeof v !== "object") continue;
        const e = v as Record<string, unknown>;
        if (e.kind === "shares" && typeof e.shares === "number" && Number.isFinite(e.shares) && e.shares > 0) {
          const ticker = k.toUpperCase();
          shares.set(ticker, e.shares);
          const accounts = e.accounts;
          if (accounts && typeof accounts === "object" && !Array.isArray(accounts)) {
            const ind = (accounts as Record<string, unknown>).individual;
            if (typeof ind === "number" && Number.isFinite(ind) && ind > 0) individual.set(ticker, ind);
          } else {
            individual.set(ticker, e.shares);
          }
        } else if (e.kind === "cash") {
          const amt = typeof e.value === "number" ? e.value : typeof e.amount === "number" ? e.amount : null;
          if (amt != null && Number.isFinite(amt) && amt > 0) cash = amt;
        }
      }
    }
  } catch {
    /* malformed holdings file → no positions, donut hidden */
  }
  return { shares, individual, cash };
}

export type RiskTransferDoc = {
  transfers: { source: string; dest: string; pct: number }[];
  asOf: string | null;
  leader: string | null;
  gateOn: boolean | null;
};

// The risk-transfer state file as a whole doc (armed transfers
// as a LIST, regime) — the donut's flow overlay. Same tolerant rules
// as parseRiskTransfers; a malformed doc contributes nothing.
export function parseRiskTransferDoc(content: string): RiskTransferDoc | null {
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return null;
    const regime = raw.regime as Record<string, unknown> | null;
    const leader =
      regime != null && typeof regime === "object" && typeof regime.leader === "string" && regime.leader ? regime.leader : null;
    const gateOn = regime != null && typeof regime === "object" && typeof regime.gate_on === "boolean" ? regime.gate_on : null;
    const asOf = typeof raw.as_of === "string" ? raw.as_of : null;
    const transfers: RiskTransferDoc["transfers"] = [];
    if (Array.isArray(raw.transfers)) {
      for (const item of raw.transfers) {
        if (!item || typeof item !== "object") continue;
        const e = item as Record<string, unknown>;
        const source = typeof e.source === "string" ? e.source.trim().toUpperCase() : "";
        const stepPct = typeof e.step_pct === "number" && Number.isFinite(e.step_pct) ? e.step_pct : null;
        if (!source || stepPct == null) continue;
        const pct = Math.round(stepPct * 100);
        if (e.action === "transfer") {
          const dest = typeof e.destination === "string" ? e.destination.trim().toUpperCase() : "";
          if (!dest) continue;
          transfers.push({ source, dest, pct });
        } else if (e.action === "trim_to_cash") {
          transfers.push({ source, dest: "CASH", pct });
        }
      }
    }
    return { transfers, asOf, leader, gateOn };
  } catch {
    return null;
  }
}

// Which armed transfers may render as a live instruction today
// (Ani, 2026-12-29: "stock dashboard showing conflicting signals" —
// the pill said "Move 15% to CASH", the queue said TRIM → CASH and
// TAKE PROFIT, while the decision strip said WAIT/HOLD). One rule,
// every surface (pill, queue, chip suffix, rotation payload):
//   - A trim-to-CASH arm is NEVER a live instruction. It means the
//     engine found no eligible destination, and Ani's call is hold
//     (2026-12-14: "Stop telling me to go to cash. I can't go to
//     cash") — the pill reads "Hold — no eligible destination"
//     instead (cashArmInForce), and no TRIM row or "→ CASH" suffix
//     renders anywhere.
//   - An arm is in force from the close it was armed on through the
//     NEXT NYSE session only (D4, 2026-12-29 review — the old
//     4-calendar-day window kept a Monday arm live on Thursday):
//     the engine evaluates at EOD and the arm governs the following
//     session (pre-close check: "its armed transfers are the ones
//     in force going into today's close"), so a prior-close
//     destination arm IS live today, muted + dated, across a
//     weekend/holiday gap (Thu Dec 24 → Mon Dec 28; Thu Dec 31 →
//     Mon Jan 4 over New Year's Day). Past that session at least
//     one intervening EOD evaluation never landed: expired, renders
//     nowhere. An undated or future-dated arm is never live.
function armInForce(riskDoc: RiskTransferDoc | null, today: string): boolean {
  if (!riskDoc?.asOf || !/^\d{4}-\d{2}-\d{2}$/.test(riskDoc.asOf)) return false;
  return today >= riskDoc.asOf && today <= nextNyseSession(riskDoc.asOf);
}

// Destinations OFF until Test #143 passes (Ani delegated the call,
// 2026-12-29 evening; canonical engine commit a91af449): Test #144
// showed both destination rules fail vs holding (at-support
// -0.15pp, breakout -0.61pp, unseen 2010-2014), so no destination
// is named at all — not even at a price floor, not after the
// catalyst guard lifts — until the grade evidence itself (Test
// #143, split-corrected, memory removed) passes through the
// branch + backtest gate. The engine stops arming destinations;
// this gate keeps a stale arm in the state file from rendering as
// a Move beside the engine note's Hold. Re-enable by flipping
// this constant only on a passed gate + Ani approval. Callers
// never pass destinationsOff; tests pass false to keep the
// transfer mechanics (pill/queue/extension gate) covered.
export const DESTINATIONS_OFF_UNTIL_TEST_143 = true;

// Destination eligibility on the board (Ani's best-call delegation,
// 2026-12-29, after Claude's review):
//   - Catalyst guard: while a guard event is armed (chip law
//     through Mon Jan 4, 2027), NO rotation destination may be
//     named as a buy — the same WAIT Best Buys shows. A transfer
//     is a buy of the destination, so the guard holds it whole.
//   - Breakout destinations are OFF until a registered backtest
//     passes: only a destination AT a price floor (last close
//     inside a support/inside zone, or within 0.5 ATR above its
//     top — the strip's proximity band) may be named. The engine
//     picks destinations "at support or breaking out", so a
//     destination the zones file cannot verify at a floor is the
//     untested breakout kind — or unverifiable, and missing data
//     is never permission. Either way it holds, with the reason
//     named on the pill (heldTransferReason), never silently.
export interface TransferGateOpts {
  guardActive?: boolean;
  zonesFile?: { tickers: Map<string, ZonesFileEntry> } | null;
  destinationsOff?: boolean;
}
export function destinationAtPriceFloor(
  dest: string,
  zonesFile: TransferGateOpts["zonesFile"],
): boolean {
  const entry = zonesFile?.tickers.get(dest.toUpperCase());
  if (!entry || !(entry.last_close > 0)) return false;
  const atr = entry.atr14 && entry.atr14 > 0 ? entry.atr14 : 0;
  const close = entry.last_close;
  return [...entry.support_zones, ...entry.inside_zone].some(
    (z) => close >= z.lo && close <= z.hi + 0.5 * atr,
  );
}
export function liveRiskTransfers(
  riskDoc: RiskTransferDoc | null,
  today: string,
  opts: TransferGateOpts = {},
): RiskTransferDoc["transfers"] {
  if (!armInForce(riskDoc, today)) return [];
  if (opts.destinationsOff ?? DESTINATIONS_OFF_UNTIL_TEST_143) return [];
  if (opts.guardActive) return [];
  return (riskDoc?.transfers ?? []).filter(
    (t) => t.dest !== "CASH" && destinationAtPriceFloor(t.dest, opts.zonesFile),
  );
}
// Why an in-force arm is being held instead of named, for the
// status pill — one honest hold line, never a silent disappearance.
// Null when nothing is held (no arm, expired arm, or every
// destination arm is live).
export function heldTransferReason(
  riskDoc: RiskTransferDoc | null,
  today: string,
  opts: TransferGateOpts = {},
): "guard" | "destinations-off" | "breakout" | "cash" | null {
  if (!armInForce(riskDoc, today)) return null;
  const transfers = riskDoc?.transfers ?? [];
  if (transfers.length === 0) return null;
  if (opts.guardActive) return "guard";
  if ((opts.destinationsOff ?? DESTINATIONS_OFF_UNTIL_TEST_143) && transfers.some((t) => t.dest !== "CASH"))
    return "destinations-off";
  if (transfers.some((t) => t.dest !== "CASH" && !destinationAtPriceFloor(t.dest, opts.zonesFile)))
    return "breakout";
  if (transfers.some((t) => t.dest === "CASH")) return "cash";
  return null;
}
export function cashArmInForce(riskDoc: RiskTransferDoc | null, today: string): boolean {
  return armInForce(riskDoc, today) && (riskDoc?.transfers ?? []).some((t) => t.dest === "CASH");
}
// Sources whose in-force arm is trim-to-CASH (no eligible
// destination = hold). Every surface follows the pill's hold rule
// for these names (D5): no TRIM / TAKE PROFIT row beside the Hold.
export function cashArmSources(riskDoc: RiskTransferDoc | null, today: string): Set<string> {
  if (!armInForce(riskDoc, today)) return new Set();
  return new Set((riskDoc?.transfers ?? []).filter((t) => t.dest === "CASH").map((t) => t.source));
}

// The price the board itself would show for a name right now — the
// decision strip's resolution, verbatim: regular session → the live
// regular price; an extended session → its stored trade only when
// the stored session IS the live one; otherwise the regular close.
export function livePriceOf(snap: PriceSnapshot, now: Date = new Date()): number | null {
  const session = extSessionOf(now);
  if (session === "pre" || session === "post" || session === "overnight") {
    const label = session === "pre" ? "Pre-market" : session === "post" ? "After-hours" : "Overnight";
    if (snap.extPrice != null && snap.extSession === label) return snap.extPrice;
  }
  return snap.price;
}

export function buildRotation(args: {
  positions: Map<string, number>;
  cash: number | null;
  byTicker: Map<string, PriceSnapshot>;
  zonesFile: { tickers: Map<string, ZonesFileEntry> } | null;
  riskDoc: RiskTransferDoc | null;
  track: StrategyTrack | null;
  guardActive?: boolean;
  now?: Date;
}): Rotation | null {
  if (args.positions.size === 0) return null;
  const r2 = (n: number) => Math.round(n * 100) / 100;
  const valued: { ticker: string; value: number }[] = [];
  for (const [ticker, shares] of args.positions) {
    // Never shown (Ani, restated 2026-12-07: "I told you not to show
    // AVAV or things that are literally just one share"): AVAV is
    // excluded outright, and any position of one share or fewer is
    // excluded outright — skipped BEFORE pricing, so it is never a
    // segment, never folded into "Other", never counted in the
    // total, and an unpriceable one can never hide the whole donut.
    if (ticker === "AVAV" || shares <= 1) continue;
    const snap = args.byTicker.get(ticker);
    let price: number | null = snap ? livePriceOf(snap, args.now ?? new Date()) : null;
    if (price == null || !(price > 0)) {
      const entry = args.zonesFile?.tickers.get(ticker);
      price = entry && entry.last_close > 0 ? entry.last_close : null;
    }
    // One unpriceable position would falsify every weight — hide.
    if (price == null || !(price > 0)) return null;
    valued.push({ ticker, value: r2(shares * price) });
  }
  // IRE fold (Ani, 2026-12-06; mostly superseded by the
  // Individual-account scope, 2026-12-07): positions here are
  // Individual-account shares only, and IRE is held solely in the
  // Roth / Rollover accounts, so IRE normally never reaches this
  // loop. The fold stays as the guard for a position_details entry
  // with no `accounts` split (the parse fallback counts its total
  // shares): IRE is a leveraged product derived from IREN — the
  // board keys off the non-leveraged reference name, so it never
  // renders as its own segment; its value (priced at IRE's own
  // last close above) merges into the IREN segment.
  const ireIdx = valued.findIndex((v) => v.ticker === "IRE");
  if (ireIdx >= 0) {
    const ire = valued[ireIdx]!;
    valued.splice(ireIdx, 1);
    const iren = valued.find((v) => v.ticker === "IREN");
    if (iren) iren.value = r2(iren.value + ire.value);
    else valued.push({ ticker: "IREN", value: ire.value });
  }
  valued.sort((a, b) => b.value - a.value);
  // Remaining micro positions (Ani's <$1,000 small-position line;
  // one-share positions never reach here — they are excluded
  // outright in the loop above) fold into "Other".
  const MICRO_USD = 1000;
  const main = valued.filter((v) => v.value >= MICRO_USD);
  const microTotal = valued.filter((v) => v.value < MICRO_USD).reduce((s, v) => s + v.value, 0);
  const slices: { ticker: string; value: number }[] = [...main];
  if (args.cash != null && args.cash > 0) slices.push({ ticker: "CASH", value: r2(args.cash) });
  slices.sort((a, b) => b.value - a.value);
  if (microTotal > 0) slices.push({ ticker: "OTHER", value: r2(microTotal) });
  const total = slices.reduce((s, v) => s + v.value, 0);
  if (!(total > 0) || slices.length === 0) return null;
  const segments = slices.map((s) => ({ ticker: s.ticker, value: s.value, pct: Math.round((s.value / total) * 10000) / 100 }));
  // The #72 active basket: the track's own stance first, through the
  // shared regimeOnOf derivation (VOL + ledger riskOn is risk-on, the
  // same read the donut and buy gate use; the basket the ledger row
  // actually held wins over the next-session leader note), the
  // risk-transfer state file's regime block as the fallback.
  let basketLabel: string | null = null;
  const track = args.track;
  const regimeOn = regimeOnOf(track);
  if (regimeOn === false) basketLabel = "QQQ (safer holding)";
  else if (regimeOn === true && track) {
    const lastRow = track.series[track.series.length - 1] ?? null;
    const basket =
      lastRow?.basket && lastRow.basket !== "QQQ" ? lastRow.basket : track.nextLeader?.group ?? null;
    basketLabel = basket ? `${basket} (leading group)` : null;
  }
  if (basketLabel == null && args.riskDoc) {
    if (args.riskDoc.gateOn === false) basketLabel = "QQQ (safer holding)";
    else if (args.riskDoc.leader) basketLabel = `${args.riskDoc.leader} (leading group)`;
  }
  return {
    scope: "individual" as const,
    segments,
    total: r2(total),
    transfers: liveRiskTransfers(args.riskDoc, todayET(args.now ?? new Date()), { guardActive: args.guardActive, zonesFile: args.zonesFile }),
    basketLabel,
    asOf: args.riskDoc?.asOf ?? null,
  };
}

// The board's "Today" strip: only what changed / matters today, each
// line omitted when its data does not exist. Composed server-side from
// payloads the board already serves (Desk tracker, #33 track state,
// IREN settings) — no new computation of any strategy. Desk grades
// only (Ani, 2026-11-11): there is deliberately no local-changes line.
// Rule-change annotations (2026-12-09 audit fix): grade moves that
// came from a grading-RULE change, not from the market. On
// 2026-12-09 Ani adopted the SOFT veto (one bearish analyst caps at
// A, two or more cap at B — tests #92/#93; completed_grades.py) and
// the evening snapshot was rebuilt under it: SNDK, MU and CRWV moved
// B → A on the rule change alone. The rebuild also re-baselined the
// tracker, overwriting those names' prior grades to A in
// grades.json — so the ordinary change detection (which anchors on
// prior_grade / the previous snapshot) can no longer be relied on
// to show or label the crossings, and where the tracker diff does
// still surface them they read as market upgrades. The crossings
// are therefore carried as an explicit annotation, keyed to the
// Desk snapshot date they belong to: while the board's Desk doc is
// the 2026-12-09 snapshot, the Today strip serves these moves
// labelled as rule changes alongside (and merged with) the genuine
// changes. A second block was added 2026-12-10 for the test #101
// adoption (technical analyst removed) — ten more crossings on the
// same Dec 9 close. Frozen history is never rewritten — this is an
// added annotation on the serve, nothing in the tracker files or
// grades.json changes.

// ---------------------------------------------------------------------------
// Rotation donut (Ani, 2026-12-13, overriding the 2026-12-07 holdings
// donut): the donut is #72 ROTATION ONLY — basket/regime allocation,
// never Ani's holdings and never buy candidates. Slices come from the
// strategy track's own recorded stance (lastRegime + lastW + the last
// ledger row's basket), with the risk-transfer doc's regime block as
// fallback only. Risk-off (INDEX / RISK-OFF, or gate off) = one 100%
// QQQ slice. Risk-on = leader basket at w, QQQ at 1-w (a slice under
// 0.05% is dropped, so w=1 renders one basket slice). Unknown stance
// = null: the panel hides rather than invent an allocation. This is
// display derivation from recorded state only — no trading rule,
// grade, or level is computed or changed here.
// ---------------------------------------------------------------------------
export type RotationDonutSlice = { label: string; pct: number; ticker: string | null };
export type RotationDonut = {
  regime: "RISK-ON" | "RISK-OFF";
  basket: string;
  slices: RotationDonutSlice[];
  asOf: string | null;
};

export function buildRotationDonut(args: {
  track: StrategyTrack | null;
  riskDoc?: RiskTransferDoc | null;
  basketLabel?: string | null;
}): RotationDonut | null {
  const { track } = args;
  const lastRow = track?.series[track.series.length - 1] ?? null;
  // Shared regime derivation (strategy.ts regimeOnOf): explicit
  // INDEX/RISK-OFF/RISK-ON labels win; VOL/unknown/missing labels
  // defer to the last ledger row's riskOn, then the risk-transfer
  // doc's gate. Unknown stance hides rather than inventing slices.
  const regimeOn = regimeOnOf(track, args.riskDoc?.gateOn);
  if (regimeOn == null) return null;
  const riskOff = !regimeOn;
  const asOf = track?.lastProcessedDate ?? lastRow?.date ?? null;
  if (riskOff) {
    return { regime: "RISK-OFF", basket: "QQQ", slices: [{ label: "QQQ", pct: 100, ticker: "QQQ" }], asOf };
  }
  const basket =
    (lastRow?.basket && lastRow.basket !== "QQQ" ? lastRow.basket : null) ??
    args.riskDoc?.leader ??
    (args.basketLabel?.match(/^(Builders|Chips|Memory)\b/)?.[1] ?? null) ??
    "Leader";
  const wRaw = track?.lastW ?? lastRow?.w ?? null;
  const w = wRaw == null || !Number.isFinite(wRaw) ? 1 : Math.min(1, Math.max(0, wRaw));
  const slices: RotationDonutSlice[] = [
    { label: basket, pct: Math.round(w * 10000) / 100, ticker: null },
    { label: "QQQ", pct: Math.round((1 - w) * 10000) / 100, ticker: "QQQ" },
  ].filter((s) => s.pct >= 0.05);
  if (slices.length === 0) return null;
  return { regime: "RISK-ON", basket, slices, asOf };
}
