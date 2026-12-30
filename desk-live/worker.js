// desk-live — live quote proxy for desk.deep-matter.com (Ani, Dec 12 2026:
// everything on DeepMatter desk updates live as per the stock system).
// Routes: desk.deep-matter.com/api/* (Workers route beats Pages for these
// path). Gated by the same Cloudflare Access Ani-only app as the desk
// hostname; workers.dev subdomain disabled in wrangler.toml so there is no
// ungated bypass. Tickers ONLY — no holdings/positions ever pass through
// here; holdings live in the Access-gated snapshot.json.
// Source: Yahoo chart API server-side (same source the stock system uses),
// 15s edge cache. Grades/zones/decisions are NOT computed here — they come
// from the close snapshot (parity rule); this layer is labelled LIVE prices.
import { APP_CSS, APP_JS } from "./bundle.generated.js";
const CACHE_TTL_S = 15;
const HISTORY_TTL_S = 300;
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
    regular_price: meta.regularMarketPrice ?? null,
    prev_close: prevClose,
    pct: prevClose ? (price / prevClose - 1) * 100 : null,
    quote_time: ts ? new Date(ts * 1000).toISOString() : null,
    market_state: meta.marketState || null,
    day_high: meta.regularMarketDayHigh ?? null,
    day_low: meta.regularMarketDayLow ?? null,
    week52_high: meta.fiftyTwoWeekHigh ?? null,
    week52_low: meta.fiftyTwoWeekLow ?? null,
    currency: meta.currency || null,
    name: meta.longName || meta.shortName || null,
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

// Yahoo chart payload -> OHLCV bars. Pure; unit-tested.
export function parseYahooBars(payload) {
  const r = payload?.chart?.result?.[0];
  if (!r) return null;
  const q = r.indicators?.quote?.[0] || {};
  const stamps = r.timestamp || [];
  const bars = [];
  for (let i = 0; i < stamps.length; i++) {
    bars.push({
      ts: new Date(stamps[i] * 1000).toISOString(),
      open: q.open?.[i] ?? null,
      high: q.high?.[i] ?? null,
      low: q.low?.[i] ?? null,
      close: q.close?.[i] ?? null,
      volume: q.volume?.[i] ?? null,
    });
  }
  return {
    name: r.meta?.longName || r.meta?.shortName || null,
    price: r.meta?.regularMarketPrice ?? null,
    bars,
  };
}

async function fetchBars(ticker, range, interval, fetchFn, ttl) {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(ticker)}` +
    `?range=${range}&interval=${interval}&includePrePost=true`;
  const res = await fetchFn(url, {
    headers: { "user-agent": "Mozilla/5.0 (desk-live)" },
    signal: AbortSignal.timeout(10000),
    cf: { cacheTtl: ttl, cacheEverything: true },
  });
  if (!res.ok) throw new Error(`yahoo ${res.status}`);
  const parsed = parseYahooBars(await res.json());
  if (!parsed) throw new Error("no bars in payload");
  return parsed;
}

function parseTicker(raw) {
  const t = (raw || "").trim().toUpperCase();
  return TICKER_RE.test(t) ? t : null;
}

async function cachedJson(request, cache, ttl, produce, ctx) {
  const cacheKey = new Request(request.url);
  if (cache) {
    const hit = await cache.match(cacheKey);
    if (hit) return hit;
  }
  const body = await produce();
  const res = json(body, 200, { "cache-control": `private, max-age=${ttl}` });
  if (cache) {
    const put = cache.put(cacheKey, res.clone());
    if (ctx?.waitUntil) ctx.waitUntil(put); else await put;
  }
  return res;
}

// Canonical entry (Ani, Dec 12 2026): ONLY https://deep-matter.com/#desk.
// Root site is the older SPA whose own #desk hash view is NOT the stock
// dashboard. Hashes never reach the server, so the worker injects this
// bootstrap first in <head> of the root HTML: at #desk it mounts the exact
// shared-UI dashboard in place (URL stays deep-matter.com/#desk), loading
// gated assets/snapshot/live API from /desk/* (Cloudflare Access Ani-only).
// Unauthenticated: bounce through Access login at /desk, which returns to
// /#desk. Other root views untouched. /desk and the desk subdomain are
// internal only and silently resolve back to /#desk.
export const DESK_HASH_SCRIPT = `<script>(function(){
function isDesk(){var h=location.hash;return h==='#desk'||h.indexOf('#desk/')===0||h.indexOf('#desk?')===0;}
function mount(){
  document.documentElement.innerHTML='<head><meta charset="utf-8">'+
  '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, user-scalable=no">'+
  '<meta name="color-scheme" content="light dark"><link rel="icon" href="data:,">'+
  '<title>Stock Dashboard</title><link rel="stylesheet" href="/desk/assets/app.css"></head>'+
  '<body><div data-desk-root=""></div></body>';
  var s=document.createElement('script');s.type='module';s.src='/desk/assets/app.js';document.body.appendChild(s);
}
function go(){
  if(!isDesk()||document.querySelector('[data-desk-root]'))return;
  var st=document.createElement('style');st.textContent='body{visibility:hidden}';
  (document.head||document.documentElement).appendChild(st);
  fetch('/desk/auth-check',{redirect:'manual',cache:'no-store'}).then(function(r){
    if(r.status===200)mount();else location.replace('/desk');
  }).catch(function(){location.replace('/desk');});
}
go();addEventListener('hashchange',function(){if(isDesk())location.reload();});
})();</script>`;

export function injectDeskRedirect(html) {
  if (html.includes("/desk/auth-check")) return html;
  if (html.includes("<head>")) return html.replace("<head>", "<head>" + DESK_HASH_SCRIPT);
  return DESK_HASH_SCRIPT + html;
}

async function handleRoot(request, deps) {
  const originFetch = deps.originFetch || fetch;
  const res = await originFetch(request);
  const type = res.headers.get("content-type") || "";
  if (!type.includes("text/html")) return res;
  const headers = new Headers(res.headers);
  headers.delete("content-length");
  headers.delete("etag");
  headers.set("cache-control", "no-store");
  return new Response(injectDeskRedirect(await res.text()),
    { status: res.status, headers });
}

// Gated /desk/* on apex (Access app covers deep-matter.com/desk*):
// auth-check, embedded dashboard bundle, KV snapshot, live API.
async function handleDeskPath(request, url, deps) {
  if (url.pathname === "/desk" || url.pathname === "/desk/")
    return Response.redirect("https://deep-matter.com/#desk", 302);
  if (url.pathname === "/desk/auth-check")
    return json({ ok: true }, 200, { "cache-control": "no-store" });
  if (url.pathname === "/desk/assets/app.js")
    return new Response(APP_JS, { headers: {
      "content-type": "text/javascript; charset=utf-8",
      "cache-control": "private, no-store" } });
  if (url.pathname === "/desk/assets/app.css")
    return new Response(APP_CSS, { headers: {
      "content-type": "text/css; charset=utf-8",
      "cache-control": "private, no-store" } });
  if (url.pathname === "/desk/snapshot.json") {
    const kv = deps.env?.SNAPSHOT_KV;
    const snap = kv ? await kv.get("snapshot.json") : null;
    if (!snap) return json({ error: "snapshot not published" }, 503);
    return new Response(snap, { headers: {
      "content-type": "application/json", "cache-control": "private, no-store" } });
  }
  if (url.pathname.startsWith("/desk/api/")) {
    const inner = new URL(request.url);
    inner.pathname = url.pathname.slice("/desk".length);
    return handleLive(new Request(inner, request), deps);
  }
  return json({ error: "not found" }, 404);
}

export async function handleLive(request, deps = {}) {
  const fetchFn = deps.fetchFn || fetch;
  const cache = deps.cache !== undefined ? deps.cache
    : (typeof caches !== "undefined" ? caches.default : null);
  const url = new URL(request.url);
  if (url.hostname === "deep-matter.com" && url.pathname === "/")
    return handleRoot(request, deps);
  if (url.hostname === "deep-matter.com" &&
      (url.pathname === "/desk" || url.pathname.startsWith("/desk/")))
    return handleDeskPath(request, url, deps);
  if (url.hostname === "desk.deep-matter.com" && url.pathname === "/")
    return Response.redirect("https://deep-matter.com/#desk", 302);
  if (request.method !== "GET") return json({ error: "GET only" }, 405);
  if (url.pathname === "/api/history" || url.pathname === "/api/intraday" || url.pathname === "/api/live-session") {
    const ticker = parseTicker(url.searchParams.get("ticker"));
    if (!ticker) return json({ error: "bad ticker" }, 400);
    try {
      if (url.pathname === "/api/history") {
        const interval = url.searchParams.get("interval") || "1d";
        const ranges = { "1d": "2y", "1wk": "10y", "1mo": "10y" };
        if (!ranges[interval]) return json({ error: "bad interval" }, 400);
        return await cachedJson(request, cache, HISTORY_TTL_S, async () => ({
          ticker, interval, ...(await fetchBars(ticker, ranges[interval], interval, fetchFn, HISTORY_TTL_S)),
        }), deps.ctx);
      }
      if (url.pathname === "/api/intraday") {
        return await cachedJson(request, cache, CACHE_TTL_S, async () => {
          const [bars15, bars1] = await Promise.all([
            fetchBars(ticker, "5d", "15m", fetchFn, CACHE_TTL_S),
            fetchBars(ticker, "5d", "1m", fetchFn, CACHE_TTL_S),
          ]);
          return { ticker, name: bars15.name, bars15: bars15.bars, bars1: bars1.bars };
        }, deps.ctx);
      }
      return await cachedJson(request, cache, CACHE_TTL_S, async () => {
        const parsed = await fetchBars(ticker, "1d", "1m", fetchFn, CACHE_TTL_S);
        return { ticker, name: parsed.name, bars: parsed.bars };
      }, deps.ctx);
    } catch (e) {
      return json({ error: String(e?.message || e) }, 502);
    }
  }
  if (url.pathname !== "/api/live") return json({ error: "not found" }, 404);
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
  fetch(request, env, ctx) { return handleLive(request, { ctx, env }); },
};
