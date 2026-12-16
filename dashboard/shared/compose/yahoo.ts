// Yahoo chart/quote access, shared verbatim (artifact fallback +
// desk snapshot builder primary bar source; desk browser never calls it).
import { ET_DATE_FMT } from "./time";
import type { Bar } from "./snapshot";

// ---------------------------------------------------------------------------
// Instrument-identity guard. The managed resolver sometimes matches a
// symbol to the WRONG instrument: TSM → "Direxion Daily TSM Bear 1X
// ETF" ($7.85 for Taiwan Semi), WULF → "Wulff Yhtiot Oyj" (a Finnish
// namesake of TeraWulf), LRCX → an "IncomeShares … Options ETP", EOG →
// a price ~25× the real stock. Two checks, applied wherever the
// primary is consumed: (1) the returned name brands the instrument as
// a leveraged/inverse wrapper, an ETP, or a foreign namesake of a
// plain US-listed symbol; (2) a price cross-check against Yahoo's
// chart API, which is symbol-exact and serves as the identity anchor
// — a >15% disagreement means the primary resolved a different
// instrument, and Yahoo serves the ticker instead.
// ---------------------------------------------------------------------------
export function primaryLooksWrong(name: string | null | undefined): boolean {
  if (!name) return false;
  return /\b(bear|inverse|leveraged|ETP|yhtiot|yhtiöt)\b/i.test(name) || /\b\d+x\b/i.test(name);
}

// ---------------------------------------------------------------------------
// Fallback quote source — Yahoo Finance chart API (public, keyless),
// reached with a plain fetch from the action worker.
//
// Why: on 2026-11-09 ctx.tool.finance_ticker's resolver stopped resolving
// 11 of the 55 watchlist symbols (QQQ, MU, SPY, NVDA, MSFT, ORCL, NBIS,
// VIXY, JPM, COST, LIN — resolved.matched "none", instrument null), so
// those tickers never updated on the live poll or the full refresh and
// QQQ sat on Friday's $656.10 close. The chart API resolves every
// watchlist symbol and returns the fields the dashboard consumes:
// latest price, day high/low, 52-week range and OHLCV history for
// 1d / 1wk / 1mo. It is a FALLBACK only — the managed provider stays
// primary wherever it resolves, and a ticker is reported failed only
// when both sources miss. Probed live 2026-11-09 (market hours): QQQ
// regularMarketPrice $677.82, +3.31% on the day, regularMarketTime
// current, while finance_ticker returned matched "none"; MU returned
// 500 daily bars over range=2y. Beta and market cap are not in the
// chart API's meta — the full refresh carries a fallback ticker's
// previously stored values forward rather than blanking them.
// ---------------------------------------------------------------------------
export type QuoteData = {
  name: string | null;
  price: number;
  change: number | null;
  changePercent: number | null;
  high: number | null;
  low: number | null;
  week52High: number | null;
  week52Low: number | null;
  asOf: string | null;
  points: Bar[];
};
export type YahooChartBody = {
  chart?: {
    result?: Array<{
      meta?: {
        regularMarketPrice?: number;
        regularMarketDayHigh?: number;
        regularMarketDayLow?: number;
        regularMarketTime?: number;
        fiftyTwoWeekHigh?: number;
        fiftyTwoWeekLow?: number;
        longName?: string;
        shortName?: string;
      };
      timestamp?: number[];
      indicators?: {
        quote?: Array<{
          open?: (number | null)[];
          high?: (number | null)[];
          low?: (number | null)[];
          close?: (number | null)[];
          volume?: (number | null)[];
        }>;
      };
    } | null> | null;
  } | null;
};
export function mondayOf(dateStr: string): string {
  const d = new Date(`${dateStr}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
}
export async function fetchYahoo(ticker: string, interval: "1d" | "1wk" | "1mo", range: string): Promise<QuoteData | null> {
  for (const host of ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 12000);
      let body: YahooChartBody | null = null;
      try {
        const res = await fetch(`https://${host}/v8/finance/chart/${encodeURIComponent(ticker)}?range=${range}&interval=${interval}`, {
          headers: { "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" },
          signal: ctrl.signal,
        });
        if (!res.ok) continue;
        body = (await res.json()) as YahooChartBody;
      } finally {
        clearTimeout(timer);
      }
      const result = body?.chart?.result?.[0];
      const meta = result?.meta;
      if (!result || !meta || typeof meta.regularMarketPrice !== "number" || !Number.isFinite(meta.regularMarketPrice)) continue;
      const quote = result.indicators?.quote?.[0] ?? {};
      const stamps = Array.isArray(result.timestamp) ? result.timestamp : [];
      const points: Bar[] = [];
      for (let i = 0; i < stamps.length; i++) {
        let close = quote.close?.[i];
        let date = ET_DATE_FMT.format(new Date(stamps[i]! * 1000));
        if (close == null || !Number.isFinite(close)) {
          // Yahoo leaves the final daily bar's close null after the
          // session ends (OHLV present, close only in meta.
          // regularMarketPrice) — 2026-12-15: dropping it made desk
          // EMA21/ATR14 one session stale vs zones_trendlines.json,
          // which builds that bar from meta, and parity blocked the
          // publish (23 findings). Synthesize ONLY for a completed
          // session: a past ET date, or today at/after 16:00 ET.
          // Intraday the bar stays dropped, so technicals never read
          // an in-progress bar as a close.
          const etHour = Number(new Intl.DateTimeFormat("en-US", {
            timeZone: "America/New_York", hour: "2-digit", hour12: false,
          }).format(new Date()));
          const completed = date < ET_DATE_FMT.format(new Date())
            || (date === ET_DATE_FMT.format(new Date()) && etHour >= 16);
          if (interval === "1d" && i === stamps.length - 1 && completed
            && quote.open?.[i] != null && quote.high?.[i] != null && quote.low?.[i] != null) {
            close = meta.regularMarketPrice;
          } else continue;
        }
        // Match the managed provider's bar keys: weekly bars keyed by
        // their Monday, monthly bars by their month start.
        if (interval === "1wk") date = mondayOf(date);
        else if (interval === "1mo") date = `${date.slice(0, 7)}-01`;
        points.push({ date, open: quote.open?.[i] ?? null, high: quote.high?.[i] ?? null, low: quote.low?.[i] ?? null, close, volume: quote.volume?.[i] ?? null });
      }
      points.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
      // Session change from the last two bars — the final bar is
      // today's in-progress bar while the market is open. (The meta's
      // chartPreviousClose is the close before the requested RANGE,
      // not yesterday's close, so it is never used for the day change.)
      let change: number | null = null;
      let changePercent: number | null = null;
      if (points.length >= 2) {
        const prev = points[points.length - 2]!.close!;
        if (prev > 0) {
          change = Math.round((meta.regularMarketPrice - prev) * 10000) / 10000;
          changePercent = (change / prev) * 100;
        }
      }
      return {
        name: meta.longName ?? meta.shortName ?? null,
        price: meta.regularMarketPrice,
        change,
        changePercent,
        high: typeof meta.regularMarketDayHigh === "number" ? meta.regularMarketDayHigh : null,
        low: typeof meta.regularMarketDayLow === "number" ? meta.regularMarketDayLow : null,
        week52High: typeof meta.fiftyTwoWeekHigh === "number" ? meta.fiftyTwoWeekHigh : null,
        week52Low: typeof meta.fiftyTwoWeekLow === "number" ? meta.fiftyTwoWeekLow : null,
        asOf: typeof meta.regularMarketTime === "number" ? new Date(meta.regularMarketTime * 1000).toISOString() : null,
        points,
      };
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return null;
}

// ---------------------------------------------------------------------------
// Extended-hours quotes (2026-11-17, Ani: "why dashboard isnt updating
// overnight prices" → "Fix it — add overnight prices" → "it should

// Intraday bars from the same Yahoo chart API. The managed quote source
// (ctx.tool.finance_ticker) offers only 1m / 30m intraday — 15m errors
// ("Invalid Date") and 1m returns 0 points (both probed 2026-11-11) —
// while Yahoo serves real 15-minute bars (IREN: 115 bars over range=5d,
// probed 2026-11-11). Bars keep their full ISO timestamps (no date
// keying): the intraday chart keys bars by timestamp so bars within a
// day stay distinct, exactly like the managed provider's 30m points.
// ---------------------------------------------------------------------------
export type IntradayBar = { ts: string; open: number | null; high: number | null; low: number | null; close: number | null; volume: number | null };
export async function fetchYahooIntraday(ticker: string, interval: "1m" | "15m" | "30m", range: string): Promise<IntradayBar[]> {
  for (const host of ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 12000);
      let body: YahooChartBody | null = null;
      try {
        const res = await fetch(`https://${host}/v8/finance/chart/${encodeURIComponent(ticker)}?range=${range}&interval=${interval}`, {
          headers: { "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" },
          signal: ctrl.signal,
        });
        if (!res.ok) continue;
        body = (await res.json()) as YahooChartBody;
      } finally {
        clearTimeout(timer);
      }
      const result = body?.chart?.result?.[0];
      if (!result) continue;
      const quote = result.indicators?.quote?.[0] ?? {};
      const stamps = Array.isArray(result.timestamp) ? result.timestamp : [];
      const bars: IntradayBar[] = [];
      for (let i = 0; i < stamps.length; i++) {
        const close = quote.close?.[i];
        if (close == null || !Number.isFinite(close)) continue;
        bars.push({
          ts: new Date(stamps[i]! * 1000).toISOString(),
          open: quote.open?.[i] ?? null,
          high: quote.high?.[i] ?? null,
          low: quote.low?.[i] ?? null,
          close,
          volume: quote.volume?.[i] ?? null,
        });
      }
      bars.sort((a, b) => (a.ts < b.ts ? -1 : a.ts > b.ts ? 1 : 0));
      if (bars.length > 0) return bars;
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return [];
}

// Regular-session VWAP from 1-minute bars (Ani's standing
// definition: cumulative typical price x volume, 09:30-16:00 ET,
// today's session only). Null when no usable bar today — never a
// stale session's VWAP.
export function sessionVwap(bars: IntradayBar[], today: string): number | null {
  let cumPV = 0;
  let cumV = 0;
  for (const b of bars) {
    if (b.close == null || b.volume == null || b.volume <= 0) continue;
    const d = new Date(b.ts);
    if (ET_DATE_FMT.format(d) !== today) continue;
    const hm = new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hour12: false }).format(d);
    if (hm < "09:30" || hm >= "16:00") continue;
    cumPV += (((b.high ?? b.close) + (b.low ?? b.close) + b.close) / 3) * b.volume;
    cumV += b.volume;
  }
  return cumV > 0 ? cumPV / cumV : null;
}

// Last-good intraday series per ticker|interval|range (2026-12-09
// live-chart pass): the detail view now polls the intraday endpoints
// every few seconds during the regular session, so a transient Yahoo
// miss must not flip the chart to its fallback source or blank the
// forming bar — on an empty fetch, the previous real series is served
// again while it is under 2 minutes old. Stale beyond that, the
// honest empty result stands.
const intradayCache = new Map<string, { at: number; bars: IntradayBar[] }>();
export async function fetchYahooIntradayCached(ticker: string, interval: "1m" | "15m" | "30m", range: string): Promise<IntradayBar[]> {
  const key = `${ticker}|${interval}|${range}`;
  const fresh = await fetchYahooIntraday(ticker, interval, range);
  if (fresh.length > 0) {
    intradayCache.set(key, { at: Date.now(), bars: fresh });
    return fresh;
  }
  const cached = intradayCache.get(key);
  return cached && Date.now() - cached.at < 120_000 ? cached.bars : [];
}

// ---------------------------------------------------------------------------
// Valuation multiples — Yahoo Finance quote + quoteSummary (Ani's ask,
// 2026-11-13: for each stock, the metrics it is valued on — P/E and
// forward P/E, and for the loss-making builders EV/Sales — read against
// its sector, so a name trading cheap while the market values the

export const YAHOO_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36";
let yahooAuthCache: { cookie: string; crumb: string; at: number } | null = null;

export async function getYahooAuth(): Promise<{ cookie: string; crumb: string } | null> {
  if (yahooAuthCache && Date.now() - yahooAuthCache.at < 10 * 60 * 1000) return yahooAuthCache;
  try {
    const r1 = await fetch("https://fc.yahoo.com", { headers: { "User-Agent": YAHOO_UA } });
    const setCookies = typeof r1.headers.getSetCookie === "function" ? r1.headers.getSetCookie() : [];
    const cookie = setCookies.map((c) => c.split(";")[0]).filter(Boolean).join("; ");
    if (!cookie) return null;
    const r2 = await fetch("https://query2.finance.yahoo.com/v1/test/getcrumb", {
      headers: { "User-Agent": YAHOO_UA, Cookie: cookie },
    });
    if (!r2.ok) return null;
    const crumb = (await r2.text()).trim();
    if (!crumb || crumb.length > 64) return null;
    yahooAuthCache = { cookie, crumb, at: Date.now() };
    return yahooAuthCache;
  } catch {
    return null;
  }
}

export async function yahooApi(path: string, auth: { cookie: string; crumb: string }): Promise<unknown | null> {
  for (const host of ["query2.finance.yahoo.com", "query1.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 15000);
      try {
        const res = await fetch(`https://${host}${path}`, {
          headers: { "User-Agent": YAHOO_UA, Cookie: auth.cookie },
          signal: ctrl.signal,
        });
        if (res.status === 401 || res.status === 403) {
          yahooAuthCache = null;
          return null;
        }
        if (!res.ok) continue;
        return await res.json();
      } finally {
        clearTimeout(timer);
      }
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return null;
}

// Batched Yahoo v7 quote read (beta / market cap / name / day range /
// 52-week range) through the same crumb flow as valuations. The
// artifact's primary provider supplies these fields; the desk builder
// reads them here so both hosts show the same instrument facts.
export interface YahooQuoteRow {
  name: string | null; price: number | null; beta: number | null;
  marketCap: number | null; dayHigh: number | null; dayLow: number | null;
  week52High: number | null; week52Low: number | null;
}
export async function fetchYahooQuotes(tickers: string[]): Promise<Map<string, YahooQuoteRow>> {
  const out = new Map<string, YahooQuoteRow>();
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
        name: typeof q.longName === "string" ? q.longName : typeof q.shortName === "string" ? q.shortName : null,
        price: num(q.regularMarketPrice),
        beta: num(q.beta),
        marketCap: num(q.marketCap),
        dayHigh: num(q.regularMarketDayHigh),
        dayLow: num(q.regularMarketDayLow),
        week52High: num(q.fiftyTwoWeekHigh),
        week52Low: num(q.fiftyTwoWeekLow),
      });
    }
  }
  return out;
}
