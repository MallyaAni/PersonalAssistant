// Extended-hours + day-change base, shared verbatim.
import { ET_DATE_FMT, etParts, extSessionOf, isNyseSession, lastCompletedSessionDate, liveExtPrint, shiftDateStr } from "./time";
import type { ExtSession } from "./types";
import type { Bar, Snapshot } from "./snapshot";
import { getYahooAuth, yahooApi, YAHOO_UA } from "./yahoo";

//
// Root cause of the report: no source the board read carried an
// extended-hours trade at all. The managed provider's instrument has
// no pre/post-market fields (its schema carries price / change /
// high / low / as-of only) and the Yahoo chart API's
// regularMarketPrice freezes at the 16:00 close — so after 20:00 ET
// every "successful" poll rewrote the same close under a fresh
// timestamp. The fix is a separate, labelled extended-hours line
// stored next to the close (snapshot ext* fields); every decision on
// the board — triggers, scenarios, valuations, day change — keeps
// running on the regular-session price, unchanged.
//
// Sources, probed live on 2026-11-17 at 20:02–20:15 ET (IREN had
// just reported; regular close $15.805, after-hours last trade
// $17.41 at 19:59:56 ET, +10.14%):
// - Pre-market / after-hours: Yahoo Finance v7 quote (the cookie +
//   crumb flow fetchYahooValuations already uses) — one batched call
//   returns preMarketPrice / preMarketTime / postMarketPrice /
//   postMarketTime per symbol. CNBC's quote API (below) is the
//   fallback for a name Yahoo missed.
// - Overnight (20:00–04:00 ET): Yahoo carries no overnight session.
//   From 2026-11-17 to 2026-12-06 the source was CNBC's quote API
//   (quote.cnbc.com restQuote, batched, keyless): its
//   ExtendedMktQuote carries the live extended session's last sale
//   with a full ISO timestamp, and its regular close matched the
//   board's verified close on every name probed (QQQ 656.95,
//   IREN 15.81, AAPL 351.91, META 618.87, CRWV 49.89, SPY 732.44).
//   CNBC remains the pre/post fallback only.
// - Overnight from 2026-12-06 (Ani: "does dashboard show sunday
//   prices? it should work like the market never closes"): the
//   source is the overnight price writer's file,
//   hidden_files/overnight-prices.json in the stock goal workspace,
//   read through the privileged layer on every poll / refresh that
//   lands in the overnight session. Format: per-ticker
//   { price, pct_vs_prior_close, read_at_et, session: "overnight" }
//   — BOATS reads (Sun 20:00–Fri 04:00 ET) written by a separate
//   job. The file is the ONLY overnight source: a missing file, a
//   missing entry, or a read stamped outside the live session
//   stores NO overnight line rather than an invented or carried
//   price. A read inside the session but older than ~40 minutes is
//   still stored — the client renders it visibly aged (muted, with
//   its read time), never as live.
// - REJECTED source: the Nasdaq public quote API
//   (api.nasdaq.com/api/quote/<SYM>/info). Probed the same evening,
//   its primaryData was incoherent with the board's verified closes
//   on multiple names — QQQ $754.12 (+15.0% over its own secondary
//   close $655.78), META $589.25 (−4.8% vs its $618.87 close while
//   CNBC/Yahoo showed +0.67%), and an AAPL record ~24% off the
//   board's close on both its primary and secondary figures. A
//   source that prints phantom extended prices is worse than no
//   line at all, so it is not used anywhere here.
// - Coherence gate (both sources): a source's extended print is
//   accepted only when that source's own regular close for the name
//   sits within 2% of the board's fresh regular price — the same
//   right-instrument discipline the valuation gate applies.
//
// Honesty rules: a quote is stored only when its own trade timestamp
// falls inside the extended session in progress right now — the
// start boundary is exact, no slack, because a finished session's
// final prints land fractions of a second before the next session
// opens and must never be presented as that session's trades —
// and outside the extended sessions the fields are cleared to
// null. A name that has not traded yet in the live session simply
// has no line.
// ---------------------------------------------------------------------------
export type ExtQuote = { price: number; changePercent: number | null; session: string; asOf: string };
export type YahooExt = {
  regularPrice: number | null;
  prePrice: number | null;
  preTime: number | null;
  postPrice: number | null;
  postTime: number | null;
};
export type CnbcExt = { close: number | null; price: number | null; atMs: number | null };
// One ticker's entry from the overnight price writer's file:
// the BOATS price, the writer's own % vs the prior close (the
// resolver prefers it; it falls back to computing against the
// board's regular price), and the read instant (ms).
export type OvernightFileQuote = { price: number; pct: number | null; atMs: number };

// UTC instant (ms) of an ET wall-clock time on a given ET date
// (YYYY-MM-DD). Two-pass offset resolution via Intl, so the offset
// actually in force that day (EST vs EDT) is what applies.
export function etWallMs(dateKey: string, hh: number, mm: number): number {
  const [y = 1970, mo = 1, da = 1] = dateKey.split("-").map(Number);
  const guess = Date.UTC(y, mo - 1, da, hh, mm);
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
  const parts = fmt.formatToParts(new Date(guess));
  const gy = Number(parts.find((p) => p.type === "year")?.value ?? y);
  const gm = Number(parts.find((p) => p.type === "month")?.value ?? mo);
  const gd = Number(parts.find((p) => p.type === "day")?.value ?? da);
  const gh = Number(parts.find((p) => p.type === "hour")?.value ?? hh) % 24;
  const gmn = Number(parts.find((p) => p.type === "minute")?.value ?? mm);
  const renderedAsUtc = Date.UTC(gy, gm - 1, gd, gh, gmn);
  return guess + (guess - renderedAsUtc);
}

// Start instant (ms) of the extended session in progress at `now`.
export function extSessionStartMs(session: ExtSession, now: Date): number {
  const { key, minutes: t } = etParts(now);
  if (session === "pre") return etWallMs(key, 4, 0);
  if (session === "post") return etWallMs(key, 16, 0);
  if (session === "overnight") {
    if (t >= 1200) return etWallMs(key, 20, 0);
    // Morning continuation — the session started yesterday evening.
    const y = new Date(now.getTime() - 24 * 3600 * 1000);
    return etWallMs(ET_DATE_FMT.format(y), 20, 0);
  }
  return 0;
}

// Batched Yahoo v7 quote read of just the extended-hours fields —
// one call per 25 symbols through the same crumb flow as
// fetchYahooValuations. An auth failure returns an empty map and the
// resolver falls back to the CNBC batch.
export async function fetchYahooExtended(tickers: string[]): Promise<Map<string, YahooExt>> {
  const out = new Map<string, YahooExt>();
  const auth = await getYahooAuth();
  if (!auth) return out;
  const crumbQ = `crumb=${encodeURIComponent(auth.crumb)}`;
  const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
  for (let i = 0; i < tickers.length; i += 25) {
    const chunk = tickers.slice(i, i + 25);
    const body = (await yahooApi(`/v7/finance/quote?symbols=${chunk.map(encodeURIComponent).join(",")}&${crumbQ}`, auth)) as {
      quoteResponse?: { result?: Record<string, unknown>[] };
    } | null;
    for (const q of body?.quoteResponse?.result ?? []) {
      const sym = typeof q.symbol === "string" ? q.symbol : null;
      if (!sym) continue;
      out.set(sym, {
        regularPrice: num(q.regularMarketPrice),
        prePrice: num(q.preMarketPrice),
        preTime: num(q.preMarketTime),
        postPrice: num(q.postMarketPrice),
        postTime: num(q.postMarketTime),
      });
    }
  }
  return out;
}

// Batched CNBC quote read: one call per 25 symbols (pipe-joined)
// returns each name's regular close plus its ExtendedMktQuote —
// the live extended session's last sale with a full ISO timestamp
// (offset included, so no wall-clock parsing). The session the
// print belongs to is decided by the resolver from that timestamp,
// never from CNBC's own session label.
export async function fetchCnbcExtended(tickers: string[]): Promise<Map<string, CnbcExt>> {
  const out = new Map<string, CnbcExt>();
  const num = (v: unknown): number | null => {
    const n = typeof v === "string" ? Number(v.replace(/[$,]/g, "")) : typeof v === "number" ? v : null;
    return n != null && Number.isFinite(n) ? n : null;
  };
  for (let i = 0; i < tickers.length; i += 25) {
    const chunk = tickers.slice(i, i + 25);
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 12000);
      try {
        const res = await fetch(
          `https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=${chunk.map(encodeURIComponent).join("%7C")}&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json`,
          { headers: { "User-Agent": YAHOO_UA }, signal: ctrl.signal },
        );
        if (!res.ok) continue;
        const body = (await res.json()) as {
          FormattedQuoteResult?: {
            FormattedQuote?: Array<{
              symbol?: string;
              last?: string;
              ExtendedMktQuote?: { last?: string; last_time?: string };
            }>;
          };
        } | null;
        for (const q of body?.FormattedQuoteResult?.FormattedQuote ?? []) {
          const sym = typeof q.symbol === "string" ? q.symbol : null;
          if (!sym) continue;
          const atMsRaw = q.ExtendedMktQuote?.last_time ? Date.parse(q.ExtendedMktQuote.last_time) : NaN;
          out.set(sym, {
            close: num(q.last),
            price: num(q.ExtendedMktQuote?.last),
            atMs: Number.isFinite(atMsRaw) ? atMsRaw : null,
          });
        }
      } finally {
        clearTimeout(timer);
      }
    } catch {
      /* chunk missed — those names simply get no CNBC figure */
    }
  }
  return out;
}

// The writer's read_at_et → an instant (ms). Accepted shapes: an
// epoch number (s or ms); an ISO string carrying its own zone
// (parsed directly); a naive "YYYY-MM-DD HH:MM[:SS]" (an ET wall
// time — resolved through etWallMs, never the host's local zone);
// and a bare ET wall time "HH:MM[:SS]" (today's ET date, or
// yesterday's when today's reading would land in the future —
// the post-midnight continuation of an evening session). Anything
// else is unparseable and the entry is dropped: a read whose time
// cannot be placed is never shown.
export function overnightReadMs(v: unknown, now: Date): number | null {
  if (typeof v === "number" && Number.isFinite(v)) return v < 1e12 ? v * 1000 : v;
  if (typeof v !== "string") return null;
  const s = v.trim();
  if (!s) return null;
  const timeOnly = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(s);
  if (timeOnly) {
    const hh = Number(timeOnly[1]);
    const mm = Number(timeOnly[2]);
    const ss = Number(timeOnly[3] ?? 0);
    let ms = etWallMs(ET_DATE_FMT.format(now), hh, mm) + ss * 1000;
    if (ms > now.getTime() + 2 * 60 * 1000) {
      ms = etWallMs(ET_DATE_FMT.format(new Date(now.getTime() - 24 * 3600 * 1000)), hh, mm) + ss * 1000;
    }
    return ms;
  }
  const naive = /^(\d{4}-\d{2}-\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(s);
  if (naive) return etWallMs(naive[1]!, Number(naive[2]), Number(naive[3])) + Number(naive[4] ?? 0) * 1000;
  const parsed = Date.parse(s);
  return Number.isFinite(parsed) ? parsed : null;
}

// Parse the overnight price writer's file into per-ticker quotes.
// The documented shape is a flat per-ticker map; a `prices` /
// `tickers` wrapper object is also accepted. Entries with no
// usable price, a non-overnight session tag, or an unplaceable
// read time are skipped — the resolver's session-window rule then
// decides what is actually shown.
export function parseOvernightPrices(content: string, now: Date): Map<string, OvernightFileQuote> {
  const out = new Map<string, OvernightFileQuote>();
  let doc: unknown;
  try {
    doc = JSON.parse(content);
  } catch {
    return out;
  }
  if (!doc || typeof doc !== "object") return out;
  const root = doc as Record<string, unknown>;
  const wrapped =
    root.prices && typeof root.prices === "object"
      ? (root.prices as Record<string, unknown>)
      : root.tickers && typeof root.tickers === "object"
        ? (root.tickers as Record<string, unknown>)
        : root;
  for (const [key, raw] of Object.entries(wrapped)) {
    if (!raw || typeof raw !== "object") continue;
    const e = raw as Record<string, unknown>;
    const price = typeof e.price === "number" && Number.isFinite(e.price) ? e.price : null;
    if (price == null || price <= 0) continue;
    if (typeof e.session === "string" && e.session.toLowerCase() !== "overnight") continue;
    const atMs = overnightReadMs(e.read_at_et ?? e.read_at ?? e.as_of, now);
    if (atMs == null) continue;
    const pctRaw = e.pct_vs_prior_close ?? e.pct;
    const pct = typeof pctRaw === "number" && Number.isFinite(pctRaw) ? pctRaw : null;
    out.set(key.toUpperCase(), { price, pct, atMs });
  }
  return out;
}


// Resolve one ticker's extended-hours quote for the session in
// progress at `now` from the pre-fetched Yahoo and CNBC batches —
// or, in the overnight session, from the writer file's entry.
// regularPrice is the name's fresh regular-session price — the
// close every decision on the board runs on: the extended change
// percent is measured against it, and a source's print is accepted
// only when that source's own regular close for the name coheres
// with it (within 2% — the coherence gate above). Returns null
// outside the extended sessions, and null inside one until the
// name has actually traded in it.
export function resolveExtQuote(
  regularPrice: number | null,
  yahoo: YahooExt | undefined,
  cnbc: CnbcExt | undefined,
  file: OvernightFileQuote | undefined,
  session: ExtSession,
  now: Date,
): ExtQuote | null {
  if (session !== "pre" && session !== "post" && session !== "overnight") return null;
  const startMs = extSessionStartMs(session, now);
  const nowMs = now.getTime();
  // The lower bound IS the session start, no slack: CNBC stamps
  // the after-hours session's final prints at 19:59:59.x, so even
  // 30 seconds of slack presented them as overnight trades on the
  // first live poll — before the names had traded overnight at
  // all. (The upper bound keeps 2 minutes for source clock skew.)
  const inWindow = (ms: number) => ms >= startMs && ms <= nowMs + 2 * 60 * 1000;
  const coherent = (srcClose: number | null | undefined) =>
    srcClose != null && regularPrice != null && regularPrice > 0 && Math.abs(srcClose - regularPrice) / regularPrice <= 0.02;
  const build = (price: number, atMs: number, label: string): ExtQuote | null => {
    if (!(price > 0) || !inWindow(atMs)) return null;
    return {
      price: Math.round(price * 10000) / 10000,
      changePercent:
        regularPrice != null && regularPrice > 0 ? Math.round(((price - regularPrice) / regularPrice) * 10000) / 100 : null,
      session: label,
      asOf: new Date(atMs).toISOString(),
    };
  };
  const label = session === "pre" ? "Pre-market" : session === "post" ? "After-hours" : "Overnight";
  // Overnight: the writer's file is the ONLY source (2026-12-06 —
  // see the block comment above). The same session-window rule
  // applies to the read's own timestamp: a read stamped before
  // this session opened belongs to a finished session and is
  // never carried into this one. A read inside the session is
  // stored however old it is — ageing is a display treatment
  // (the client mutes a read older than ~40 minutes and keeps its
  // read time on the line), not a reason to hide the last real
  // price the writer saw.
  if (session === "overnight") {
    if (!file || !inWindow(file.atMs)) return null;
    return {
      price: Math.round(file.price * 10000) / 10000,
      changePercent:
        file.pct != null
          ? Math.round(file.pct * 100) / 100
          : regularPrice != null && regularPrice > 0
            ? Math.round(((file.price - regularPrice) / regularPrice) * 10000) / 100
            : null,
      session: label,
      asOf: new Date(file.atMs).toISOString(),
    };
  }
  // Yahoo first for pre-market / after-hours (the consolidated
  // tape); it carries no overnight session at all.
  if (session === "pre" && yahoo?.prePrice != null && yahoo?.preTime != null && coherent(yahoo.regularPrice)) {
    const q = build(yahoo.prePrice, yahoo.preTime * 1000, label);
    if (q) return q;
  }
  if (session === "post" && yahoo?.postPrice != null && yahoo?.postTime != null && coherent(yahoo.regularPrice)) {
    const q = build(yahoo.postPrice, yahoo.postTime * 1000, label);
    if (q) return q;
  }
  // CNBC: the pre/post fallback for a name Yahoo missed or failed
  // the coherence gate. (Its overnight prints are no longer read —
  // the writer's file owns the overnight session, above.)
  if (cnbc?.price != null && cnbc?.atMs != null && coherent(cnbc.close)) {
    const q = build(cnbc.price, cnbc.atMs, label);
    if (q) return q;
  }
  return null;
}

// ---------------------------------------------------------------------------
// Day-change base (2026-12-06 correctness fix). Every day-change %
// and "vs prior close" figure on the board — board rows/cards, the
// Now panel, detail headers, decision strips — must run off ONE
// base: the prior regular close taken from the name's own daily
// series, the close the zones file records as last_close for the
// most recent completed session (the stored daily bars carry the
// identical value; verified 2026-12-06 against zones_trendlines.json
// as_of 2026-12-04 — IREN 14.48, ORCL 97.52, QQQ 654.41).
//
// The quote providers' own change fields are NOT a safe base, and
// neither is a prevClose derived from them: the managed provider
// computes its change against its history's last bar, and when that
// history lags a session (verified 2026-12-06: IREN's price was the
// Dec 4 close $14.48 while its history stopped at Dec 3, $16.30)
// the stored change — and the prevClose derived from it — sat a
// full session stale: the board showed IREN −12.1% (−1.97 vs
// $16.30) for what was a −1.0% move off the true $14.48 prior
// close, while QQQ's −2.6% came off a different, correct base.
// chartPreviousClose stays banned (it is the close before the
// requested range, never yesterday's close). Both refresh paths
// therefore derive change / changePercent / prevClose from the
// stored daily bars through this one helper:
//
// - changeBase — the close before the session the snapshot's
//   regular price belongs to: the prior bar when the last bar is
//   today's in-progress bar (regular session) or the last completed
//   bar (pre-market / closed: the regular price IS that close, so
//   its day change is that session's own); the series' last bar
//   when the price's session has completed but its bar has not
//   reached the stored series yet (an evening refreshPrices poll —
//   the fresh regular price is that session's close, so the base
//   is the close before it, which is the last stored bar).
// - lastCompletedClose — the most recent completed regular close:
//   the base a live extended-hours print is measured against (a
//   Sunday-night print runs off Friday's close).
//
// The stored prevClose is lastCompletedClose when the snapshot
// carries a live extended print for the name, else changeBase —
// the client measures the displayed live price against prevClose,
// and the regular price's own $ change must equal its change
// field. Returns null when the series cannot support the
// computation (under two usable bars where a prior bar is needed);
// callers then keep their previous fallback rather than invent one.
// ---------------------------------------------------------------------------
export function prevSessionKey(dateKey: string): string {
  let cur = dateKey;
  do cur = shiftDateStr(cur, -1);
  while (!isNyseSession(cur));
  return cur;
}

export function dailySeriesBases(
  points: Bar[],
  regularPrice: number | null,
  now: Date,
): { changeBase: number; lastCompletedClose: number } | null {
  const bars = points.filter((p) => p.close != null && p.close > 0);
  if (bars.length === 0) return null;
  const last = bars[bars.length - 1]!;
  const prev = bars.length >= 2 ? bars[bars.length - 2]! : null;
  const session = extSessionOf(now);
  const { key: todayKey, minutes: t } = etParts(now);
  // regBarIdx — which stored bar the regular price belongs to.
  // bars.length is virtual: the price's session completed after the
  // series' last bar, so the fresh regular price IS that session's
  // close and no stored bar carries it. -1 (regular session only):
  // the price is today's in-progress trade and the last stored bar
  // is the prior session.
  let regBarIdx: number;
  if (session === "regular") {
    regBarIdx = last.date >= todayKey ? bars.length - 1 : -1;
  } else if (session === "pre" || session === "closed") {
    regBarIdx = bars.length - 1;
  } else if (session === "post") {
    regBarIdx = last.date >= todayKey ? bars.length - 1 : bars.length;
  } else if (t >= 1200) {
    // Overnight, evening start: on a trading day the regular session
    // completed today; on a Sunday or a holiday the last completed
    // session is the series' last bar.
    regBarIdx = !isNyseSession(todayKey) || last.date >= todayKey ? bars.length - 1 : bars.length;
  } else {
    // Overnight, morning continuation: the last completed session
    // is the previous trading day's.
    regBarIdx = last.date >= prevSessionKey(todayKey) ? bars.length - 1 : bars.length;
  }
  let changeBase: number;
  let lastCompletedClose: number;
  if (regBarIdx < 0) {
    changeBase = last.close!;
    lastCompletedClose = last.close!;
  } else if (regBarIdx >= bars.length) {
    changeBase = last.close!;
    lastCompletedClose = regularPrice != null && regularPrice > 0 ? regularPrice : last.close!;
  } else {
    if (!prev) return null;
    changeBase = prev.close!;
    lastCompletedClose = session === "regular" ? prev.close! : last.close!;
  }
  if (!(changeBase > 0) || !(lastCompletedClose > 0)) return null;
  return { changeBase, lastCompletedClose };
}

// ---------------------------------------------------------------------------
// Regular-price resolution (2026-12-16 CLS parity failure). Outside
// the regular session the snapshot price IS the last completed
// regular close. The desk builder used to take that close from the
// zones file unconditionally, but the zones file lags the market
// (as_of 2026-12-14 on the Dec 16 evening publish): CLS reverted to
// its Dec 14 close $201.17 after closing Dec 16 at $229.98, and
// applyLiveValuation rescaled EV/fwd sales to the stale price
// (0.56 vs the rich-flag log's 0.67), blocking parity. The dashboard
// meanwhile showed the provider's Dec 16 close — the two surfaces
// disagreed on the same name's price.
//
// One resolver for both surfaces: regular session → live quote;
// otherwise the last completed daily bar's close when that bar is at
// least as current as the zones file (the bar is the official close;
// the v7 regularMarketPrice drifts by cents off extended prints on
// a weekend). When the bar series itself lags a completed session
// and the fresh quote sits materially away from the last bar, the
// quote IS the newer close (an evening poll before the bar lands)
// and wins. The zones close stands only when it is newer than the
// bar series.
// ---------------------------------------------------------------------------
export interface ResolvedRegularPrice {
  price: number | null;
  source: "live-quote" | "completed-bar" | "zones-close" | "chart-quote" | "none";
  completedDate: string | null;
  completedClose: number | null;
}

export function lastCompletedBarOf(
  points: Bar[],
  now: Date,
): { date: string; close: number } | null {
  const bars = points.filter((p) => p.close != null && p.close > 0);
  if (bars.length === 0) return null;
  const last = bars[bars.length - 1]!;
  if (extSessionOf(now) === "regular" && last.date >= etParts(now).key) {
    const prev = bars.length >= 2 ? bars[bars.length - 2]! : null;
    return prev ? { date: prev.date, close: prev.close! } : null;
  }
  return { date: last.date, close: last.close! };
}

export function resolveRegularPrice(args: {
  points: Bar[];
  quotePrice: number | null;
  chartPrice?: number | null;
  zonesEntry?: { as_of: string; last_close: number } | null;
  now: Date;
}): ResolvedRegularPrice {
  const { points, quotePrice, chartPrice, zonesEntry, now } = args;
  const completed = lastCompletedBarOf(points, now);
  const base = {
    completedDate: completed?.date ?? null,
    completedClose: completed?.close ?? null,
  };
  const quote = quotePrice != null && quotePrice > 0 ? quotePrice : null;
  const chart = chartPrice != null && chartPrice > 0 ? chartPrice : null;
  if (extSessionOf(now) === "regular") {
    if (quote != null) return { price: quote, source: "live-quote", ...base };
    if (chart != null) return { price: chart, source: "chart-quote", ...base };
    if (zonesEntry) return { price: zonesEntry.last_close, source: "zones-close", ...base };
    return { price: completed?.close ?? null, source: completed ? "completed-bar" : "none", ...base };
  }
  // Zones file newer than the bar series: its verified close stands.
  if (zonesEntry && (!completed || zonesEntry.as_of > completed.date)) {
    // ...unless the fresh quote is materially away from it, which
    // means a newer session has completed since the zones run.
    if (quote != null && Math.abs(quote / zonesEntry.last_close - 1) > 0.005)
      return { price: quote, source: "live-quote", ...base };
    return { price: zonesEntry.last_close, source: "zones-close", ...base };
  }
  if (completed) {
    // Bar series lags a completed session (evening poll, bar not yet
    // stored): the fresh quote is that session's close, however small
    // the move (2026-12-30: under 0.5% the board kept the day-before
    // close and read 0.0% until the evening refresh).
    if (quote != null && completed.date < lastCompletedSessionDate(now))
      return { price: quote, source: "live-quote", ...base };
    return { price: completed.close, source: "completed-bar", ...base };
  }
  if (quote != null) return { price: quote, source: "live-quote", ...base };
  if (chart != null) return { price: chart, source: "chart-quote", ...base };
  return { price: null, source: "none", ...base };
}

// ---------------------------------------------------------------------------
// One live quote onto a board row (desk, 2026-12-30), by the same rules as
// the dashboard's price poll: `price` is only ever a regular-session price,
// and a print from before the open or after the close goes to the ext* line,
// with its change measured from the last completed close. Until then the desk
// wrote every print into `price` and left the ext* line at its published
// value, so before the open and after the close it kept showing the price
// from the last publish.
// ---------------------------------------------------------------------------
type LiveRow = Pick<Snapshot, "price" | "change" | "changePercent" | "prevClose" | "extPrice" | "extChangePercent" | "extSession" | "extAsOf">;
export function applyLiveQuote(
  row: LiveRow,
  q: { price: number; regular_price?: number | null; prev_close: number | null; quote_time: string | null },
  now: Date = new Date(),
): LiveRow {
  const session = extSessionOf(now);
  const regular = session === "regular" ? q.price : (q.regular_price ?? row.price);
  if (regular == null) return row;
  const at = q.quote_time ? Date.parse(q.quote_time) / 1000 : null;
  const held = liveExtPrint(row, now); // the published overnight read: the live source has none
  const ext = resolveExtQuote(
    regular,
    { regularPrice: regular, prePrice: q.price, preTime: at, postPrice: q.price, postTime: at },
    undefined,
    held ? { price: held.price, pct: row.extChangePercent, atMs: held.readMs } : undefined,
    session,
    now,
  );
  // Before the open the quote's previous close is this very close, so it
  // says nothing about that session's own move: keep the published one.
  const base = q.prev_close;
  const unknown = base == null || !(base > 0) || (session !== "regular" && Math.abs(regular - base) < 0.005);
  const samePrice = row.price != null && Math.abs(row.price - regular) < 0.005;
  const change = !unknown ? regular - base! : samePrice ? row.change : null;
  const changeBase = change != null ? regular - change : null;
  return {
    price: regular,
    change,
    changePercent: change != null && changeBase! > 0 ? (change / changeBase!) * 100 : null,
    prevClose: ext ? regular : changeBase,
    extPrice: ext?.price ?? null,
    extChangePercent: ext?.changePercent ?? null,
    extSession: ext?.session ?? null,
    extAsOf: ext?.asOf ?? null,
  };
}
