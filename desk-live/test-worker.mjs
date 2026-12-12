// Local mock test for desk-live worker. Run: node desk-live/test-worker.mjs
import { handleLive, parseTickers, parseYahoo, parseYahooBars } from "./worker.js";
import assert from "node:assert";

// Mock Yahoo chart payload (IREN-like): last 1m close wins over meta price.
const mockPayload = { chart: { result: [{
  meta: { regularMarketPrice: 12.50, previousClose: 13.74,
          regularMarketTime: 1797000000, marketState: "REGULAR", currency: "USD" },
  timestamp: [1797000000, 1797000060, 1797000120],
  indicators: { quote: [{ close: [12.40, 12.45, null] }] },
}], error: null } };

const q = parseYahoo("IREN", mockPayload);
assert.equal(q.price, 12.45);
assert.equal(q.prev_close, 13.74);
assert.ok(Math.abs(q.pct - (12.45 / 13.74 - 1) * 100) < 1e-9);
assert.equal(q.quote_time, new Date(1797000060 * 1000).toISOString());
assert.equal(parseYahoo("X", { chart: { result: null } }), null);
console.log("parseYahoo ok", q);

assert.deepEqual(parseTickers("iren, SNDK,iren").tickers, ["IREN", "SNDK"]);
assert.ok(parseTickers("").error);
assert.ok(parseTickers("BAD TICKER!").error);
assert.ok(parseTickers(Array(81).fill("AAA").map((t, i) => t + i).join(",")).error);
console.log("parseTickers ok");

// Mock fetch + mock Cache API: second identical poll must hit cache (15s TTL).
let fetches = 0;
const fetchFn = async (url) => {
  fetches++;
  assert.ok(url.includes("query1.finance.yahoo.com/v8/finance/chart/"));
  if (url.includes("/FAIL")) return new Response("nope", { status: 404 });
  return Response.json(mockPayload);
};
const store = new Map();
const cache = {
  match: async (req) => store.get(req.url)?.clone(),
  put: async (req, res) => store.set(req.url, res),
};
const req = () => new Request("https://desk.deep-matter.com/api/live?tickers=SNDK,IREN");
let res = await handleLive(req(), { fetchFn, cache });
assert.equal(res.status, 200);
assert.equal(res.headers.get("cache-control"), "private, max-age=15");
let body = await res.json();
assert.equal(body.quotes.IREN.price, 12.45);
assert.equal(body.failed, 0);
assert.ok(body.generated_at && body.label.includes("LIVE"));
assert.equal(fetches, 2);
res = await handleLive(new Request(
  "https://desk.deep-matter.com/api/live?tickers=IREN,SNDK"), { fetchFn, cache });
assert.equal(res.status, 200);
assert.equal(fetches, 2, "reordered tickers must hit normalized cache");
console.log("cache ok: 2 fetches for 2 polls (2nd cached)");

// Partial failure: one bad ticker -> null quote, others still served.
res = await handleLive(new Request(
  "https://desk.deep-matter.com/api/live?tickers=IREN,FAIL"), { fetchFn, cache: null });
body = await res.json();
assert.equal(body.quotes.FAIL, null);
assert.equal(body.quotes.IREN.price, 12.45);
assert.equal(body.failed, 1);
console.log("partial failure ok");

// Routing/validation guards.
assert.equal((await handleLive(new Request(
  "https://desk.deep-matter.com/other"), { fetchFn, cache: null })).status, 404);
assert.equal((await handleLive(new Request(
  "https://desk.deep-matter.com/api/live"), { fetchFn, cache: null })).status, 400);
// History/intraday endpoints: bars parsed, bad ticker rejected.
const barsPayload = { chart: { result: [{
  meta: { regularMarketPrice: 12.5, longName: "IREN Limited" },
  timestamp: [1797000000, 1797086400],
  indicators: { quote: [{ open: [12, 12.4], high: [12.6, 12.5], low: [11.9, 12.1], close: [12.4, 12.45], volume: [100, 200] }] },
}], error: null } };
assert.equal(parseYahooBars(barsPayload).bars.length, 2);
assert.equal(parseYahooBars(barsPayload).name, "IREN Limited");
const barsFetch = async () => Response.json(barsPayload);
res = await handleLive(new Request("https://desk.deep-matter.com/api/history?ticker=IREN&interval=1d"), { fetchFn: barsFetch, cache: null });
assert.equal(res.status, 200);
body = await res.json();
assert.equal(body.bars[1].close, 12.45);
res = await handleLive(new Request("https://desk.deep-matter.com/api/intraday?ticker=IREN"), { fetchFn: barsFetch, cache: null });
body = await res.json();
assert.equal(body.bars15.length, 2);
assert.equal(body.bars1.length, 2);
assert.equal((await handleLive(new Request("https://desk.deep-matter.com/api/history?ticker=BAD!"), { fetchFn: barsFetch, cache: null })).status, 400);
assert.equal((await handleLive(new Request("https://desk.deep-matter.com/api/history?ticker=IREN&interval=3mo"), { fetchFn: barsFetch, cache: null })).status, 400);
console.log("history/intraday ok");

console.log("ALL desk-live worker tests PASS");
