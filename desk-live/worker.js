// desk-live — live quote proxy for desk.deep-matter.com (Ani, Dec 12 2026:
// everything on DeepMatter desk updates live as per the stock system).
// Route: desk.deep-matter.com/api/live* (Workers route beats Pages for this
// path). Gated by the same Cloudflare Access Ani-only app as the desk
// hostname; workers.dev subdomain disabled in wrangler.toml so there is no
// ungated bypass. Tickers ONLY — no holdings/positions ever pass through
// here; holdings live in the Access-gated snapshot.json.
// Source: Yahoo chart API server-side (same source the stock system uses),
// 15s edge cache. Grades/zones/decisions are NOT computed here — they come
// from the close snapshot (parity rule); this layer is labelled LIVE prices.
const CACHE_TTL_S = 15;
const MAX_TICKERS = 80;
const TICKER_RE = /^[A-Z][A-Z0-9.\-]{0,9}$/;

export function parseTickers(raw) {
  if (!raw) return { error: "tickers query param required" };
  const seen = new Set(); const out = [];
  for (const part of raw.split(",")) {
    const t = part.trim().toUpperCase();
    if (!t) continue;
    if (!TICKER_RE.test(t)) return { error: `bad ticker: ${t}` };
    if (!seen.has(t)) { seen.add(t); out.push(t); }
  }
  if (!out.length) return { error: "no tickers" };
  if (out.length > MAX_TICKERS) return { error: `max ${MAX_TICKERS} tickers` };
  return { tickers: out };
}

// Yahoo v8 chart payload -> quote. Pure; unit-tested with mock payload.
export function parseYahoo(ticker, payload) {
  const r = payload?.chart?.result?.[0];
  const meta = r?.meta;
  if (!meta) return null;
  const closes = r.indicators?.quote?.[0]?.close || [];
  const stamps = r.timestamp || [];
  let last = null, lastTs = null;
  for (let i = closes.length - 1; i >= 0; i--) {
    if (closes[i] != null) { last = closes[i]; lastTs = stamps[i]; break; }
  }
  const price = last ?? meta.regularMarketPrice ?? null;
  if (price == null) return null;
  const prevClose = meta.previousClose ?? meta.chartPreviousClose ?? null;
  const ts = lastTs ?? meta.regularMarketTime ?? null;
  return {
    ticker, price,
    prev_close: prevClose,
    pct: prevClose ? (price / prevClose - 1) * 100 : null,
    quote_time: ts ? new Date(ts * 1000).toISOString() : null,
    market_state: meta.marketState || null,
    currency: meta.currency || null,
  };
}

async function fetchQuote(ticker, fetchFn) {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(ticker)}` +
    `?range=1d&interval=1m&includePrePost=true`;
  const res = await fetchFn(url, {
    headers: { "user-agent": "Mozilla/5.0 (desk-live)" },
    signal: AbortSignal.timeout(8000),
    cf: { cacheTtl: CACHE_TTL_S, cacheEverything: true },
  });
  if (!res.ok) throw new Error(`yahoo ${res.status}`);
  const q = parseYahoo(ticker, await res.json());
  if (!q) throw new Error("no quote in payload");
  return q;
}

export async function handleLive(request, deps = {}) {
  const fetchFn = deps.fetchFn || fetch;
  const cache = deps.cache !== undefined ? deps.cache
    : (typeof caches !== "undefined" ? caches.default : null);
  const url = new URL(request.url);
  if (url.pathname === "/desk" || url.pathname.startsWith("/desk/"))
    return Response.redirect("https://desk.deep-matter.com/", 302);
  if (url.pathname !== "/api/live") return json({ error: "not found" }, 404);
  if (request.method !== "GET") return json({ error: "GET only" }, 405);
  const parsed = parseTickers(url.searchParams.get("tickers"));
  if (parsed.error) return json({ error: parsed.error }, 400);
  const tickers = parsed.tickers;
  // Normalized cache key: sorted tickers, so poll order never busts cache.
  const cacheKey = new Request(
    `${url.origin}/api/live?tickers=${[...tickers].sort().join(",")}`);
  if (cache) {
    const hit = await cache.match(cacheKey);
    if (hit) return hit;
  }
  const settled = await Promise.allSettled(tickers.map(t => fetchQuote(t, fetchFn)));
  const quotes = {}; let failed = 0;
  settled.forEach((s, i) => {
    if (s.status === "fulfilled") quotes[tickers[i]] = s.value;
    else { quotes[tickers[i]] = null; failed++; }
  });
  const body = {
    generated_at: new Date().toISOString(),
    source: "yahoo-chart via desk-live worker",
    label: "LIVE prices only; grades/zones/decisions from close snapshot",
    cache_ttl_s: CACHE_TTL_S, failed, quotes,
  };
  const res = json(body, 200, { "cache-control": `private, max-age=${CACHE_TTL_S}` });
  if (cache && failed < tickers.length) {
    const put = cache.put(cacheKey, res.clone());
    if (deps.ctx?.waitUntil) deps.ctx.waitUntil(put); else await put;
  }
  return res;
}

function json(obj, status = 200, extra = {}) {
  return new Response(JSON.stringify(obj), {
    status, headers: { "content-type": "application/json", ...extra },
  });
}

export default {
  fetch(request, env, ctx) { return handleLive(request, { ctx }); },
};
