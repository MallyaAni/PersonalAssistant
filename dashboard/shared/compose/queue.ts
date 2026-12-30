// Action queue + catalyst timeline composition, shared verbatim.
import { z } from "zod";
import { shiftDateStr, todayET } from "./time";
import type { DecisionStrip } from "./decision";
import { cashArmSources, heldTransferReason, liveRiskTransfers, type RiskTransferDoc } from "./rotation";
import type { ZonesFileEntry } from "./zones";

export const actionQueueRowSchema = z.object({
  kind: z.enum(["confirmed_trim", "transfer", "strength_trim", "destination", "vwap", "earnings"]),
  // The verb chip text ("TRIM", "WATCH", "ENTER", "DECIDE").
  verb: z.string(),
  ticker: z.string(),
  // The one essential number/label after the ticker ("→ ORCL 15%",
  // "15%", "· VWAP ext", "· at support", "· earnings Mon").
  detail: z.string(),
});
export type ActionQueueRow = z.infer<typeof actionQueueRowSchema>;

// The standing trim step (Ani, 2026-11-10: TRIM 15% at a confirmed
// decision point) — the pct a strip-classified trim row carries when
// no armed transfer names its own step for the name.
export const TRIM_STEP_PCT = 15;

// Lead decision Dec 29, 2026: legacy IREN VWAP fade TAKE PROFIT is
// INFO-ONLY, same rationale as main-cell (#136 clock-fixed rerun
// pooled +5 negative, BULL negative). Detection/logging continue;
// queue row reads WATCH info, never a trim instruction. Re-enable
// only on a pre-registered retest beating holding after costs.
export const VWAP_TAKE_PROFIT_ENABLED = false;

// Destination extension gate (Ani, 2026-12-16: "why does it ask to
// move to CRWV when its already up" — CRWV +12% in 2 sessions,
// +3.8% above VWAP, while the Now queue printed an unconditional
// TRIM IREN -> CRWV). An armed transfer is a destination DECISION,
// not a chase order: when the destination is extended intraday the
// row reads WAIT with the pullback price instead of move-now.
// Extended = any of: >3% above session VWAP; up >1 ATR14 on the
// day (price - prevClose); inside / within 0.5 ATR below a
// resistance zone; or inside a known index-removal window (forced
// index selling ahead — CRWV leaves the Nasdaq-100 effective
// 2026-12-21, recorded Dec 16; window = 5 calendar days before
// through the effective date). Pullback price = nearest
// support-side zone top below price (inside zone first — the
// breakout-retest level), else VWAP, else null (WAIT with no price
// invented).
export const INDEX_REMOVALS: Record<string, string> = { CRWV: "2026-12-21" };
export type DestinationQuote = {
  price: number | null;
  prevClose: number | null;
  vwap?: number | null;
};
export type DestinationGate = { extended: boolean; reason: string | null; pullback: number | null; missing?: boolean };
export function destinationGate(
  dest: string,
  quote: DestinationQuote | undefined,
  zonesEntry: ZonesFileEntry | null | undefined,
  today: string,
): DestinationGate {
  const price = quote?.price ?? null;
  const atr = zonesEntry?.atr14 && zonesEntry.atr14 > 0 ? zonesEntry.atr14 : null;
  // D6 (2026-12-29 review): missing data is not permission. With no
  // current price, or no zones/ATR to judge extension against, the
  // gate cannot clear a move — it reads WAIT with the reason named,
  // never an unconditional TRIM / "Move 15%".
  if (price == null || !(price > 0)) {
    return { extended: true, reason: `no current price for ${dest}`, pullback: null, missing: true };
  }
  if (!zonesEntry || atr == null) {
    return { extended: true, reason: `price zones missing for ${dest}`, pullback: null, missing: true };
  }
  let pullback: number | null = null;
  if (price != null && zonesEntry) {
    const tops = [...zonesEntry.inside_zone, ...zonesEntry.support_zones]
      .map((z) => z.hi)
      .filter((hi) => hi < price)
      .sort((a, b) => b - a);
    pullback = tops[0] ?? null;
  }
  if (pullback == null && quote?.vwap != null && price != null && quote.vwap < price) pullback = Math.round(quote.vwap * 100) / 100;
  const reasons: string[] = [];
  if (price != null && quote?.vwap != null && quote.vwap > 0) {
    const dist = (price / quote.vwap - 1) * 100;
    if (dist > 3) reasons.push(`${dist.toFixed(1)}% above today's average price`);
  }
  if (price != null && quote?.prevClose != null && atr != null) {
    const atrDay = (price - quote.prevClose) / atr;
    if (atrDay > 1) reasons.push(`up ${atrDay.toFixed(1)}× its usual daily move today`);
  }
  if (price != null && zonesEntry && atr != null) {
    const near = zonesEntry.resistance_zones.some((z) => price >= z.lo - 0.5 * atr && price <= z.hi);
    if (near) reasons.push("at a price ceiling");
  }
  const removal = INDEX_REMOVALS[dest.toUpperCase()];
  if (removal && today <= removal && shiftDateStr(today, 5) >= removal) {
    reasons.push(`leaves the Nasdaq-100 ${removal.slice(5).replace("-", "/")} — forced selling ahead`);
  }
  return { extended: reasons.length > 0, reason: reasons[0] ?? null, pullback };
}

// Next trading day (Mon–Fri) after dateStr (YYYY-MM-DD). The
// earnings-eve checker's holiday table lives in market-calendar.sh,
// which the server cannot run; weekday stepping is the checker's
// own first gate and a holiday falling on the candidate day only
// ever delays a print's eve, never invents one.
export function nextTradingDayStr(dateStr: string): string {
  let cur = shiftDateStr(dateStr, 1);
  for (let i = 0; i < 7; i++) {
    const dow = new Date(`${cur}T12:00:00Z`).getUTCDay();
    if (dow !== 0 && dow !== 6) return cur;
    cur = shiftDateStr(cur, 1);
  }
  return cur;
}

// dateStr + N calendar months, day clamped to the target month's
// length (the earnings-eve checker's add_months, for its 12-month
// long-put exclusion horizon).
export function addMonthsStr(dateStr: string, months: number): string {
  const [y = 1970, m = 1, d = 1] = dateStr.split("-").map(Number);
  const total = y * 12 + (m - 1) + months;
  const ny = Math.floor(total / 12);
  const nm = (total % 12) + 1;
  const lastDay = new Date(Date.UTC(ny, nm, 0)).getUTCDate();
  const nd = Math.min(d, lastDay);
  return `${ny}-${String(nm).padStart(2, "0")}-${String(nd).padStart(2, "0")}`;
}

export function weekdayShort(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  return weekdays[d.getUTCDay()] ?? "";
}

// Structured position details from current-holdings.json, for the
// earnings-eve exclusions: per-ticker kind plus the fields the
// checker gates on (shares, put expiry). Tolerant — a malformed
// file yields an empty map (no exclusions applied, exactly as the
// checker treats a name with no structured details).
export function parsePositionDetails(content: string): Map<string, { kind: string | null; shares: number | null; expiry: string | null }> {
  const out = new Map<string, { kind: string | null; shares: number | null; expiry: string | null }>();
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    const details = raw.position_details;
    if (details && typeof details === "object" && !Array.isArray(details)) {
      for (const [k, v] of Object.entries(details as Record<string, unknown>)) {
        if (!v || typeof v !== "object") continue;
        const e = v as Record<string, unknown>;
        out.set(k.toUpperCase(), {
          kind: typeof e.kind === "string" ? e.kind : null,
          shares: typeof e.shares === "number" && Number.isFinite(e.shares) ? e.shares : null,
          expiry: typeof e.expiry === "string" ? e.expiry : null,
        });
      }
    }
  } catch {
    /* malformed holdings file → no structured details */
  }
  return out;
}

// Company-verified earnings dates from earnings_verified.json:
// ticker → its recorded report dates (YYYY-MM-DD). The "_note" key
// and any malformed entry contribute nothing.
export function parseVerifiedEarnings(content: string): Map<string, string[]> {
  const out = new Map<string, string[]>();
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return out;
    for (const [k, v] of Object.entries(raw)) {
      if (k.startsWith("_") || !Array.isArray(v)) continue;
      const dates: string[] = [];
      for (const item of v) {
        if (item && typeof item === "object" && typeof (item as Record<string, unknown>).date === "string") {
          dates.push((item as Record<string, unknown>).date as string);
        }
      }
      if (dates.length > 0) out.set(k.toUpperCase(), dates);
    }
  } catch {
    /* malformed file → no verified dates */
  }
  return out;
}

// Company-verified earnings, full form (date + timing + the
// verification source text) for the Catalysts timeline. Same file
// and tolerance as parseVerifiedEarnings; the "_note" key and any
// malformed entry contribute nothing.
export type VerifiedEarning = { ticker: string; date: string; timing: string | null; source: string | null };
export function parseVerifiedEarningsFull(content: string): VerifiedEarning[] {
  const out: VerifiedEarning[] = [];
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return out;
    for (const [k, v] of Object.entries(raw)) {
      if (k.startsWith("_") || !Array.isArray(v)) continue;
      for (const item of v) {
        if (!item || typeof item !== "object") continue;
        const e = item as Record<string, unknown>;
        if (typeof e.date !== "string") continue;
        out.push({
          ticker: k.toUpperCase(),
          date: e.date,
          timing: typeof e.timing === "string" ? e.timing : null,
          source: typeof e.source === "string" ? e.source : null,
        });
      }
    }
  } catch {
    /* malformed file → no verified earnings */
  }
  return out;
}

// The macro catalyst calendar (catalyst_calendar.json): plain date
// lists per series. Only the four context series the timeline shows
// are read; anything else in the file is ignored.
export function parseCatalystCalendar(content: string): { fomc: string[]; cpi: string[]; jobs: string[]; ppi: string[] } {
  const empty = { fomc: [] as string[], cpi: [] as string[], jobs: [] as string[], ppi: [] as string[] };
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    if (!raw || typeof raw !== "object") return empty;
    const dates = (v: unknown): string[] =>
      Array.isArray(v) ? v.filter((d): d is string => typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d)) : [];
    return { fomc: dates(raw.fomc), cpi: dates(raw.cpi), jobs: dates(raw.jobs), ppi: dates(raw.ppi) };
  } catch {
    return empty;
  }
}

// One Catalysts-timeline entry (2026-12-09 audit): a FUTURE date
// only, from exactly two verified sources — company-verified
// earnings (earnings_verified.json) and the macro calendar
// (catalyst_calendar.json, Fed/BLS schedules). Yahoo-sourced
// earnings_dates.json entries are NEVER timeline entries. Sorted
// soonest-first by date, then by release time (BMO / 08:30 prints
// before the 14:00 FOMC decision before AMC prints).
export const catalystEntrySchema = z.object({
  date: z.string(),
  time: z.string().nullable(),
  label: z.string(),
  kind: z.enum(["earnings", "macro"]),
  source: z.string(),
});
export type CatalystEntry = z.infer<typeof catalystEntrySchema>;

export function buildCatalystTimeline(verified: VerifiedEarning[], cal: { fomc: string[]; cpi: string[]; jobs: string[]; ppi: string[] }, now: Date = new Date()): CatalystEntry[] {
  const today = todayET(now);
  const timeRank = (time: string | null): number => {
    if (time == null) return 999;
    if (time === "BMO") return 420;
    if (time === "08:30") return 510;
    if (time === "14:00") return 840;
    if (time === "AMC") return 1000;
    return 700;
  };
  const out: CatalystEntry[] = [];
  for (const e of verified) {
    // Strictly future: a date that has already reported (AVGO Dec 9
    // AMC, read the same evening) is dropped, never shown as coming.
    if (e.date <= today) continue;
    out.push({ date: e.date, time: e.timing, label: `${e.ticker} earnings`, kind: "earnings", source: e.source ?? "earnings_verified.json" });
  }
  const macro: { dates: string[]; label: string; time: string }[] = [
    { dates: cal.cpi, label: "Inflation (CPI)", time: "08:30" },
    { dates: cal.jobs, label: "Jobs", time: "08:30" },
    { dates: cal.ppi, label: "Producer prices (PPI)", time: "08:30" },
    { dates: cal.fomc, label: "Fed rate decision", time: "14:00" },
  ];
  for (const m of macro) {
    for (const d of m.dates) {
      if (d <= today) continue;
      out.push({ date: d, time: m.time, label: m.label, kind: "macro", source: "Fed/BLS schedules" });
    }
  }
  out.sort((a, b) => a.date.localeCompare(b.date) || timeRank(a.time) - timeRank(b.time) || a.label.localeCompare(b.label));
  return out.slice(0, 8);
}

// The logged scenario calls (scenario-calls-log.md): the tickers
// with a logged call (from the "### #N — TICKER" headings) and call
// #2's tokens, extracted from the file's own correction record —
// the dovish-FOMC override prices ("relief toward $14.72/$15.75")
// and the checkpoint level ("Mon close vs $13.56"; the second
// checkpoint, Wed post-FOMC close, is a token with no number).
// Nothing is extracted that the file does not state. asOf is the
// date the token-carrying record was stated — the correction
// line's own date ("CORRECTION (Dec 6, 19:52, ...)"), falling back
// to the latest "(stated <Mon> <D>" date in a call heading, with
// the year from the file's first 20xx year (its dated headings);
// the detail serve uses it to expire the tokens once the FOMC
// they were written for has passed (see getTickerDetail).
export type ScenarioCallInfo = { tickers: Set<string>; overridePrices: [number, number] | null; checkpointLevel: number | null; asOf: string | null };
export function parseScenarioLog(content: string): ScenarioCallInfo {
  const tickers = new Set<string>();
  for (const m of content.matchAll(/^###\s+#\d+\s+—\s+([A-Z]{1,6})\b/gm)) tickers.add(m[1]!);
  const ov = content.match(/relief toward \$([0-9]+(?:\.[0-9]+)?)\/\$([0-9]+(?:\.[0-9]+)?)/);
  const cp = content.match(/Mon close vs \$([0-9]+(?:\.[0-9]+)?)/);
  const months: Record<string, string> = { Jan: "01", Feb: "02", Mar: "03", Apr: "04", May: "05", Jun: "06", Jul: "07", Aug: "08", Sep: "09", Oct: "10", Nov: "11", Dec: "12" };
  const year = content.match(/\b(20\d{2})\b/)?.[1] ?? null;
  let asOf: string | null = null;
  if (year) {
    const corr = content.match(/CORRECTION \(([A-Z][a-z]{2}) (\d{1,2})/);
    const stated = [...content.matchAll(/\(stated [A-Z][a-z]{2} ([A-Z][a-z]{2}) (\d{1,2})/g)];
    const pick = corr ?? stated[stated.length - 1] ?? null;
    if (pick) {
      const mm = months[pick[1]!] ?? null;
      if (mm) asOf = `${year}-${mm}-${pick[2]!.padStart(2, "0")}`;
    }
  }
  return {
    tickers,
    overridePrices: ov ? [Number(ov[1]), Number(ov[2])] as [number, number] : null,
    checkpointLevel: cp ? Number(cp[1]) : null,
    asOf,
  };
}

// The ticker detail's scenario simulation (2026-12-09, holdings-
// gated per the follow-up): beta paths for a CURRENT Individual-
// account share holding only. The gate is computed per serve from a
// LIVE read of hidden_files/current-holdings.json (the same read
// refreshSources / refreshDashboard trigger on their polls — the
// holdings file is re-read on every getTickerDetail serve, so a
// sold name loses its simulation on the next refresh and a bought
// name gains one; nothing is hard-coded). Scope: kind "shares" in
// the Individual account, more than 1 share (AVAV's single share is
// never shown), never IRE (no Individual shares — it is a tag on
// IREN), never a short_put (ASTS — no price-path simulation for a
// short put). A holding with no snapshot beta gets no simulation.

export function parseDestinationFires(content: string, asOf: string | null): string[] {
  const out: string[] = [];
  if (!asOf) return out;
  try {
    const raw = JSON.parse(content) as Record<string, unknown>;
    const tracked = raw.tracked;
    if (!tracked || typeof tracked !== "object" || Array.isArray(tracked)) return out;
    for (const [key, v] of Object.entries(tracked as Record<string, unknown>)) {
      if (!v || typeof v !== "object" || (v as Record<string, unknown>).fired !== true) continue;
      const parts = key.split("|");
      const dest = parts[1]?.trim().toUpperCase() ?? "";
      const keyAsOf = parts[2] ?? "";
      if (dest && keyAsOf === asOf && !out.includes(dest)) out.push(dest);
    }
  } catch {
    /* malformed state → no destination rows */
  }
  return out;
}

export function buildActionQueue(args: {
  decisionStrips: Record<string, DecisionStrip>;
  riskDoc: RiskTransferDoc | null;
  vwap: { date: string; fireTimes: string[] } | null;
  destinationFires: string[];
  verifiedEarnings: Map<string, string[]>;
  held: Set<string>;
  positionDetails: Map<string, { kind: string | null; shares: number | null; expiry: string | null }>;
  zonesFile: { tickers: Map<string, ZonesFileEntry> } | null;
  destinationQuotes?: Map<string, DestinationQuote>;
  // Catalyst guard armed: no destination may be named as a buy
  // (2026-12-29) — transfers hold whole, exactly like Best Buys.
  guardActive?: boolean;
  destinationsOff?: boolean;
  now?: Date;
}): ActionQueueRow[] {
  const today = todayET(args.now ?? new Date());
  const prio: Record<ActionQueueRow["kind"], number> = {
    confirmed_trim: 0,
    transfer: 1,
    strength_trim: 2,
    destination: 3,
    vwap: 4,
    earnings: 5,
  };
  const rows: ActionQueueRow[] = [];
  // Only a LIVE arm queues or suppresses a strip row (2026-12-29):
  // a trim-to-CASH arm is a hold (no eligible destination), and an
  // expired/undated arm is not an instruction — neither may print
  // TRIM, and neither hides the strip's own trim classification.
  const gateOpts = { guardActive: args.guardActive, zonesFile: args.zonesFile, destinationsOff: args.destinationsOff };
  const liveTransfers = liveRiskTransfers(args.riskDoc, today, gateOpts);
  const transferredSources = new Set(liveTransfers.map((t) => t.source));
  // A destination arm held by the guard or the breakout-off rule
  // is still a pending destination decision: its source must not
  // queue a bare strip TRIM beside the hold (one call per name).
  const heldReason = heldTransferReason(args.riskDoc, today, gateOpts);
  if (heldReason === "guard" || heldReason === "destinations-off" || heldReason === "breakout") {
    for (const t of args.riskDoc?.transfers ?? [])
      if (t.dest !== "CASH") transferredSources.add(t.source);
  }

  // D5 (2026-12-29 review): a trim-to-CASH arm is the pill's "Hold —
  // no eligible destination"; the queue follows the same hold rule
  // for that source instead of printing TRIM 15% beside it.
  const holdSources = cashArmSources(args.riskDoc, today);

  // Strip-classified trims — the strip's own classification, verbatim,
  // except a hold source reads HOLD (D5), never TRIM. A
  // confirmed-close break never queues (test #142, 2026-12-29:
  // information only, it lost to holding) — including a stale desk
  // snapshot still carrying the old classification.
  for (const [ticker, strip] of Object.entries(args.decisionStrips)) {
    if (transferredSources.has(ticker)) continue;
    if (strip.classification === "TRIM_INTO_STRENGTH") {
      if (holdSources.has(ticker)) {
        rows.push({ kind: "strength_trim", verb: "HOLD", ticker, detail: "· no eligible destination" });
      } else {
        rows.push({ kind: "strength_trim", verb: "TRIM", ticker, detail: `${TRIM_STEP_PCT}%` });
      }
    }
  }
  // Armed transfers — destination extension gate: an extended
  // destination reads WAIT + pullback price, never move-now.
  for (const t of liveTransfers) {
    const gate = destinationGate(t.dest, args.destinationQuotes?.get(t.dest), args.zonesFile?.tickers.get(t.dest), today);
    if (gate.extended) {
      const wait = gate.pullback != null ? ` · wait for $${gate.pullback.toFixed(2)} or lower` : gate.missing ? " · wait" : " · wait for a pullback";
      rows.push({ kind: "transfer", verb: "WAIT", ticker: t.source, detail: `→ ${t.dest} ${t.pct}% · ${gate.reason}${wait}` });
    } else {
      rows.push({ kind: "transfer", verb: "TRIM", ticker: t.source, detail: `→ ${t.dest} ${t.pct}%` });
    }
  }
  // Destination at support (fired under the current arming) — same
  // gate: extended never reads ENTER. Only a destination a live arm
  // actually names may queue: a fire left over from an expired or
  // cash arm is not an instruction.
  const liveDests = new Set(liveTransfers.map((t) => t.dest));
  for (const dest of args.destinationFires) {
    if (!liveDests.has(dest)) continue;
    const gate = destinationGate(dest, args.destinationQuotes?.get(dest), args.zonesFile?.tickers.get(dest), today);
    if (gate.extended) {
      const wait = gate.pullback != null ? ` · wait for $${gate.pullback.toFixed(2)} or lower` : gate.missing ? " · wait" : " · wait for a pullback";
      rows.push({ kind: "destination", verb: "WAIT", ticker: dest, detail: `· ${gate.reason}${wait}` });
    } else {
      rows.push({ kind: "destination", verb: "BUY", ticker: dest, detail: "· at a price floor" });
    }
  }
  // VWAP extension fired today — INFO-ONLY since Dec 29 lead
  // decision (VWAP_TAKE_PROFIT_ENABLED=false): WATCH row, no trim
  // instruction. Shown only when the strip itself classifies a
  // strength trim: WAIT, a confirmed-close break (test #142 info
  // only), a missing strip (D6), and a hold source (D5) suppress it.
  if (
    args.vwap && args.vwap.date === today && args.vwap.fireTimes.length > 0 &&
    args.decisionStrips["IREN"]?.classification === "TRIM_INTO_STRENGTH" &&
    !holdSources.has("IREN")
  ) {
    rows.push(VWAP_TAKE_PROFIT_ENABLED
      ? { kind: "vwap", verb: "TAKE PROFIT", ticker: "IREN", detail: "· stretched above today's average price" }
      : { kind: "vwap", verb: "WATCH", ticker: "IREN", detail: "· stretched above today's average price — info only, no trim" });
  }
  // Earnings eve: verified date IS the next trading day, held, and
  // not excluded under the checker's own rules.
  if (args.verifiedEarnings.size > 0) {
    const eve = nextTradingDayStr(today);
    const longPutHorizon = addMonthsStr(today, 12);
    for (const ticker of args.held) {
      const dates = args.verifiedEarnings.get(ticker);
      if (!dates || !dates.includes(eve)) continue;
      const details = args.positionDetails.get(ticker);
      if (details?.kind === "none") continue;
      if (details?.kind === "short_put" && details.expiry && details.expiry > longPutHorizon) continue;
      if (details?.kind === "shares" && details.shares != null) {
        const lastClose = args.zonesFile?.tickers.get(ticker)?.last_close ?? null;
        if (lastClose != null && details.shares * lastClose < 1000) continue;
      }
      rows.push({ kind: "earnings", verb: "DECIDE", ticker, detail: `· earnings ${weekdayShort(eve)} — decide before the report` });
    }
  }
  rows.sort((a, b) => prio[a.kind] - prio[b.kind] || a.ticker.localeCompare(b.ticker));
  return rows.slice(0, 5);
}

// Structured positions from current-holdings.json: share counts per
// ticker (kind "shares" only) plus a structured cash figure when the
// file carries one. Also returns `individual`: the per-ticker share
// count held in the Individual account, from the entry's `accounts`
// split (Schwab live reads of Dec 1-2, 2026; the file's
// position_details note records the splits). An entry whose
// `accounts` split names no Individual shares contributes nothing to
// `individual` (IRE lives only in Roth / Rollover, so it is absent);
// an entry with NO `accounts` split at all falls back to its total
// share count (pre-split file shape — the position's account is then
// unstated, never guessed per-account). Tolerant — a malformed file
// yields no positions (the donut then hides), never guessed ones.
