// Valuation fetch/gate/live recompute, shared verbatim.
import { getYahooAuth, yahooApi, YAHOO_UA } from "./yahoo";
import type { Snapshot } from "./snapshot";

// auth, but quote / quoteSummary reject requests without Yahoo's
// cookie + crumb pair, so the flow is: GET fc.yahoo.com for cookies,
// GET /v1/test/getcrumb, then call the APIs carrying both. Probed live
// from the action runtime 2026-11-13: NVDA trailing P/E 21.0 / forward
// 10.5 / EV/Sales 13.1 / EV/EBITDA 19.8; IREN forward P/E 72.1,
// EV/Sales 21.5, no trailing P/E (loss-making); MU forward P/E 3.8.
// The auth pair is cached in-module and dropped on a 401/403 so the
// next call re-mints it. Failure of the whole source leaves each name's
// previously stored multiples in place — never invented values.
// The fetch also captures the FUNDAMENTALS behind the multiples
// (anchor price, shares, net debt from enterprise value, TTM
// revenue, implied EBITDA, TTM / forward EPS): between full
// refreshes the multiples are recomputed live from price over those
// stored fundamentals (see applyLiveValuation) — the multiples move
// every 90s poll; the fundamentals move only here.
// Sanitation: a multiple that is not meaningful is stored null —
// trailing P/E absent for loss-makers stays null; a negative forward
// P/E or EV/EBITDA is null; PEG is kept only for profitable names.
// No analyst price targets are read or shown anywhere (Ani: targets
// are a wide range and wrong most of the time).
// ---------------------------------------------------------------------------
export type ValuationData = {
  peTrailing: number | null;
  peForward: number | null;
  peg: number | null;
  priceSales: number | null;
  evSales: number | null;
  evEbitda: number | null;
  priceBook: number | null;
  profitMargin: number | null;
  revenueGrowth: number | null;
  // Fundamentals captured alongside the multiples (see the snapshot
  // schema note): the anchor every live recompute scales from.
  valuationBasePrice: number | null;
  sharesOutstanding: number | null;
  netDebt: number | null;
  totalRevenue: number | null;
  ebitda: number | null;
  epsTtm: number | null;
  epsForward: number | null;
  // Forward-sales read (see the snapshot schema note): NTM consensus
  // revenue, EV / fwd sales and P/S (fwd) at the anchor price, and
  // the name's own historical average EV/S with the number of
  // quarters behind it.
  evSalesForward: number | null;
  priceSalesForward: number | null;
  revenueForward: number | null;
  evHistAvg: number | null;
  evHistQuarters: number | null;
  evHistSeries: EvHistPoint[];
};

// ---------------------------------------------------------------------------
// Valuation validation gate (2026-11-13 repair — Ani's report: ASML
// published "EV / Fwd Sales (NTM) 561× — rich vs sector").
// Root cause, found by auditing all 56 names against the live
// source: ASML's NTM revenue anchor was sound (€56.8B, closing
// against its fiscal-year consensus, 1.44× its TTM revenue) — the
// poison was Yahoo's enterpriseValue for ASML, $31.85 TRILLION
// (55× its market cap). Net debt is derived as EV − market cap, so
// every EV multiple exploded (trailing EV/S 807×; the same EV over
// the NTM anchor = 561×). TSM carries the same disease in milder
// form (EV 6.6× its market cap, an EV struck in TWD scale against
// a USD cap). The gate validates BOTH inputs of every EV multiple
// — the EV itself and the NTM anchor — at fetch time, and mirrors
// the checks at serve time (quarantineStoredValuation) so a stored
// row written before the gate can never display a failed multiple:
//   1. EV integrity: enterprise value must sit within [0.4, 4.0]×
//      market cap. Legitimate range audited live 2026-11-13:
//      0.74× (JPM) to 3.18× (CRWV, genuinely levered). A Yahoo EV
//      that fails is rebuilt from the same source's balance-sheet
//      lines (financialData totalDebt − totalCash) and re-gated —
//      the rebuild reproduces Yahoo's EV within ~4% on healthy
//      names and lands ASML at EV €510B / EV / fwd sales ~9.0×,
//      matching independent sources (stockanalysis.com: ASML EV
//      €501B, cash €12.74B, debt €1.96B, net cash €10.77B — the
//      same cash/debt lines the rebuild uses; AlphaSpread forward
//      EV/S 9.1–11.5×). If the rebuild also fails, every EV
//      multiple for the name is quarantined to n/a — never shown.
//   2. Currency: Yahoo statement figures (TTM revenue, EBITDA,
//      debt/cash, and the earnings-trend revenue estimates behind
//      the NTM anchor) are in the name's FINANCIAL currency
//      (quote.financialCurrency — EUR for ASML, TWD for TSM),
//      while market cap and EV are USD. Non-USD fundamentals are
//      converted at the Yahoo FX quote (<CCY>USD=X) before any
//      multiple is computed; with no FX rate they are quarantined
//      rather than mixed (TSM's P/S read 0.42× on mixed units).
//   3. NTM anchor plausibility: NTM consensus revenue must sit
//      within [0.5, 8.0]× reported TTM revenue. Audited legitimate
//      range: 0.93× (KO) to 6.95× (NBIS — a sourced hypergrowth
//      consensus; IREN 5.68×). Below 0.5× the anchor implies a
//      collapse no consensus supports; above 8× it outruns every
//      corroborating figure on the board.
//   4. Forward-multiple sanity: a computed EV / fwd sales outside
//      [0.25, 60] is quarantined together with its anchor (the
//      anchor is nulled too, so the live recompute cannot
//      resurrect the multiple between refreshes). Audited
//      legitimate range: 0.86× (CLS) to 33.75× (PLTR); ASML's
//      broken 561× fails on this leg alone.
// Every quarantine is logged (console + the refresh log note).
// ---------------------------------------------------------------------------
export const EV_MCAP_MIN = 0.4;
export const EV_MCAP_MAX = 4.0;
export const NTM_TTM_MIN = 0.5;
export const NTM_TTM_MAX = 8.0;
export const EV_FWD_MIN = 0.25;
export const EV_FWD_MAX = 60;

export function evPassesIntegrity(ev: number | null, mcap: number | null): boolean {
  if (ev == null || mcap == null || ev <= 0 || mcap <= 0) return false;
  const ratio = ev / mcap;
  return ratio >= EV_MCAP_MIN && ratio <= EV_MCAP_MAX;
}

export type ValuationGateFields = {
  netDebt: number | null;
  totalRevenue: number | null;
  revenueForward: number | null;
  evSales: number | null;
  evEbitda: number | null;
  evSalesForward: number | null;
  priceSales: number | null;
  priceSalesForward: number | null;
};

// Serve-time mirror of the fetch gate, run over STORED fields
// before any live recompute: a row written before the gate existed
// (ASML's stored net debt is $31.28T) must render n/a, not the
// failed multiple, until the next full refresh replaces it. The
// checks use the stored multiples' own internal coherence —
// EV/Sales ÷ P/S is EV ÷ market cap at the stored anchor — so
// they do not drift with the live price. The EV/cap serve bounds
// ([0.35, 5.0]) are slightly wider than the fetch gate's because a
// stored pair can mix two quote sources for a few names (CRWV's
// cap counts both share classes in one source, not the other);
// ASML (55×) and TSM (6.6×) fail at any sane bound, and a trailing
// EV/S above 100× (legitimate board maximum: CIFR 56×) or a P/S
// below 0.5× (the currency-mix signature; legitimate minimum:
// UNH 0.81×) is quarantined on its own.
export function quarantineStoredValuation<F extends ValuationGateFields>(f: F): F {
  const out = { ...f };
  const evCoherent =
    out.evSales == null
      ? true
      : out.priceSales == null || out.priceSales <= 0
        ? out.evSales <= 100
        : out.evSales / out.priceSales >= 0.35 && out.evSales / out.priceSales <= 5.0 && out.evSales <= 100;
  if (!evCoherent) {
    out.netDebt = null;
    out.evSales = null;
    out.evEbitda = null;
    out.evSalesForward = null;
  }
  if (out.priceSales != null && out.priceSales < 0.5) {
    // The TTM revenue denominator itself is unit-suspect (a P/S
    // under 0.5× on this board is the mixed-currency signature —
    // TSM stored 0.42× on TWD revenue against a USD cap). Null it
    // too, or the live recompute rebuilds the same bad P/S from
    // market cap ÷ revenue on every serve / poll.
    out.priceSales = null;
    out.priceSalesForward = null;
    out.totalRevenue = null;
  }
  if (out.revenueForward != null && out.totalRevenue != null && out.totalRevenue > 0) {
    const ratio = out.revenueForward / out.totalRevenue;
    if (ratio < NTM_TTM_MIN || ratio > NTM_TTM_MAX) {
      out.revenueForward = null;
      out.evSalesForward = null;
      out.priceSalesForward = null;
    }
  }
  if (out.evSalesForward != null && (out.evSalesForward < EV_FWD_MIN || out.evSalesForward > EV_FWD_MAX)) {
    out.evSalesForward = null;
    out.priceSalesForward = null;
  }
  return out;
}

// ---------------------------------------------------------------------------
// Forward sales (NTM) + own-history average EV/S — the 2026-11-13 fix.
// Ani, verbatim: "google ai says different for iren valuation as 2.4x
// forward sales while historical avg is 5.4x" — the trailing-only
// EV/S headline (IREN ~21.5× on $695M TTM revenue) made a ramping
// name look far more expensive than the forward picture. Every
// multiple on the board now carries its basis label; the headline
// is EV / fwd sales (enterprise value — the one metric that counts
// debt; P/S hides it, e.g. CRWV's ~$62B net debt), stated
// Google-AI-style against the stock's OWN historical average EV/S,
// and peer medians are computed on the identical basis as the
// headline (never mixed). Companion EV / fwd EBITDA is omitted:
// no available source carries an NTM EBITDA consensus (Yahoo's
// earningsTrend holds EPS + revenue estimates only, probed
// 2026-11-13), so it is left out rather than fabricated.
//
// NTM consensus revenue, from Yahoo's earningsTrend (the same crumb
// flow as the other multiples): the next four quarters are anchored
// on the two DIRECT quarterly consensus estimates (0q, +1q); the
// rest of the current fiscal year comes from the current-year (0y)
// consensus total minus the quarters already reported (quarterly
// income statements) and the two estimates; any quarters still
// needed from next fiscal year use the next-year (+1y) consensus
// total ÷ 4. Reliability gate: every estimate used must carry ≥2
// analysts, every remainder that actually enters the sum must be
// positive (a remainder with no quarters left is unused and does
// not veto), and the fiscal-year end must sit in the coming year.
// Anything less → null → the UI shows "n/a"; no figure is invented.
// ---------------------------------------------------------------------------
export function ntmRevenueFromTrend(trend: unknown, actuals: { endMs: number; rev: number }[], todayMs: number): number | null {
  if (!Array.isArray(trend)) return null;
  type Est = { avg: number; analysts: number; endMs: number };
  const byPeriod = new Map<string, Est>();
  for (const t of trend as Record<string, unknown>[]) {
    const period = typeof t?.period === "string" ? t.period : null;
    const endDate = typeof t?.endDate === "string" ? t.endDate : null;
    const re = t?.revenueEstimate as { avg?: { raw?: unknown }; numberOfAnalysts?: { raw?: unknown } } | undefined;
    const avg = typeof re?.avg?.raw === "number" ? re.avg.raw : null;
    const analysts = typeof re?.numberOfAnalysts?.raw === "number" ? re.numberOfAnalysts.raw : null;
    const endMs = endDate ? Date.parse(`${endDate}T00:00:00Z`) : NaN;
    if (!period || avg == null || analysts == null || !Number.isFinite(endMs)) continue;
    byPeriod.set(period, { avg, analysts, endMs });
  }
  const q0 = byPeriod.get("0q");
  const q1 = byPeriod.get("+1q");
  const y0 = byPeriod.get("0y");
  const y1 = byPeriod.get("+1y");
  if (!q0 || !q1 || !y0 || !y1) return null;
  if ([q0, q1, y0, y1].some((e) => e.avg <= 0 || e.analysts < 2)) return null;
  const DAY = 86400000;
  // The current fiscal year must end in the coming year — a stale
  // trend (year already over) is not a forward figure.
  if (y0.endMs < todayMs - 45 * DAY || y0.endMs > todayMs + 400 * DAY) return null;
  // Quarters of the current fiscal year already reported before the
  // 0q estimate's quarter: actuals inside the fiscal window, ending
  // before 0q, consecutive with no gaps.
  const elapsed = actuals
    // Strictly inside the current fiscal year: a quarter ending
    // more than ~350 days before the fiscal year-end belongs to
    // the PRIOR fiscal year (its last quarter ends on the same
    // calendar day a year earlier) and must not be counted as an
    // elapsed quarter of this one — that off-by-one-FY inclusion
    // broke the arithmetic for June/December year-ends.
    .filter((a) => a.endMs > y0.endMs - 350 * DAY && a.endMs < q0.endMs - 20 * DAY)
    .sort((a, b) => a.endMs - b.endMs);
  if (elapsed.length > 3) return null;
  for (let i = 1; i < elapsed.length; i++) {
    const gap = (elapsed[i]!.endMs - elapsed[i - 1]!.endMs) / DAY;
    if (gap < 60 || gap > 130) return null;
  }
  if (elapsed.length > 0) {
    const gap = (q0.endMs - elapsed[elapsed.length - 1]!.endMs) / DAY;
    if (gap < 60 || gap > 130) return null;
  }
  const sumActuals = elapsed.reduce((a, b) => a + b.rev, 0);
  // Revenue of the current fiscal year still to come after 0q, and
  // how many quarters that is. A remainder is only validated when
  // it is actually USED (its quarter count > 0): when the fiscal
  // year is already fully covered by reported quarters + the two
  // direct estimates, the leftover difference between the annual
  // consensus and the quarterly path never enters the NTM sum, so
  // it must not veto it (CRWV's annual consensus runs ahead of its
  // own quarterly path — the direct quarterly estimates are the
  // better-sourced figures for the quarters they cover).
  const remAfterQ0 = y0.avg - sumActuals - q0.avg;
  const nRemAfterQ0 = 4 - elapsed.length - 1;
  if (nRemAfterQ0 < 0) return null;
  if (nRemAfterQ0 > 0 && remAfterQ0 <= 0) return null;
  const fy1PerQuarter = y1.avg / 4;
  // Which fiscal year +1q belongs to is decided by the DISTANCE
  // from 0q's end to the fiscal year-end, not by +1q's stated end
  // date: Yahoo sometimes repeats 0q's end date on +1q (CRWV,
  // probed 2026-11-13: both read 2026-12-31), which would file the
  // next fiscal year's first quarter inside the current one and
  // break the arithmetic. If 0q ends within ~a quarter of the
  // year-end, +1q is next fiscal year's first quarter; if 0q
  // itself ends after the year-end, the trend is inconsistent.
  if (q0.endMs > y0.endMs + 20 * DAY) return null;
  if (y0.endMs - q0.endMs <= 45 * DAY) {
    // +1q is already the first quarter of next fiscal year.
    const nFy1 = 2 - nRemAfterQ0;
    if (nFy1 < 0) return null;
    const ntm = q0.avg + (nRemAfterQ0 > 0 ? remAfterQ0 : 0) + q1.avg + nFy1 * fy1PerQuarter;
    return ntm > 0 ? ntm : null;
  }
  {
    // +1q still inside the current fiscal year.
    const remAfterQ1 = remAfterQ0 - q1.avg;
    const nRemAfterQ1 = nRemAfterQ0 - 1;
    if (nRemAfterQ1 < 0) return null;
    if (nRemAfterQ1 > 0 && remAfterQ1 <= 0) return null;
    const nFy1 = 4 - 2 - nRemAfterQ1;
    if (nFy1 < 0) return null;
    const ntm = q0.avg + q1.avg + (nRemAfterQ1 > 0 ? remAfterQ1 : 0) + nFy1 * fy1PerQuarter;
    return ntm > 0 ? ntm : null;
  }
}

// ---------------------------------------------------------------------------
// Own-history average EV/S from SEC EDGAR filings + Yahoo monthly
// closes. For each reported quarter: trailing-twelve-month revenue
// (EDGAR company facts — the revenue tag with the most usable
// calendar-quarter frames), shares outstanding at that quarter
// (dei EntityCommonStockSharesOutstanding, falling back to the
// weighted diluted share count), total debt and cash from the
// balance-sheet facts, and the month-end close (Yahoo chart API,
// 6y monthly). EV at that quarter end = price × shares + debt
// (+ preferred / minority interest when the filings carry them)
// − cash; EV/S = EV ÷ TTM revenue. The average runs over the last
// 12 quarter ends (3 years where available; shorter filing
// histories produce a shorter span, labeled as such) and needs ≥4
// usable quarter-end points, else null → "n/a". Sources probed
// live 2026-11-13:
// EDGAR company facts return IREN quarterly revenue frames back
// years, share counts and balance-sheet debt/cash per quarter;
// Yahoo quoteSummary's own balance-sheet history is stripped to
// dates only, which is why this comes from EDGAR. Foreign private
// issuers and ETFs often have no usable US-GAAP series — they
// honestly land on null.
// Gap audit 2026-11-13 (17 non-ETF names sat at n/a): filers
// migrate between EDGAR tags over time, so revenue is the merged
// framed ∪ duration series of whichever candidate tag reaches the
// latest quarter end, cash walks a three-tag chain, balance-sheet
// items carry forward up to 200 days to the filer's last reported
// value, a one-legged debt sum yields to a reported combined
// total, and a filer with no nonzero debt reported within a year
// of the quarter end reads as debt-free (debt 0) rather than
// missing. Two late finds closed JPM (bank revenue tag
// RevenuesNetOfInterestExpense) and XOM (CIK override — see
// CIK_OVERRIDES below). Names that still land on null: only the
// 20-F annual-only foreign filers (TSM, ASML, NBIS) — EDGAR
// companyfacts carries no usable quarterly US-GAAP series for
// them, so a quarterly EV/S history cannot be built honestly.
// ---------------------------------------------------------------------------
export const SEC_UA = "Muse Dashboard research@example.com";
let secCikCache: Map<string, string> | null = null;

export async function secCikMap(): Promise<Map<string, string> | null> {
  if (secCikCache) return secCikCache;
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 20000);
    try {
      const res = await fetch("https://www.sec.gov/files/company_tickers.json", {
        headers: { "User-Agent": SEC_UA },
        signal: ctrl.signal,
      });
      if (!res.ok) return null;
      const body = (await res.json()) as Record<string, { cik_str?: number; ticker?: string }>;
      const map = new Map<string, string>();
      for (const row of Object.values(body)) {
        if (row.ticker && typeof row.cik_str === "number") map.set(row.ticker, String(row.cik_str).padStart(10, "0"));
      }
      if (map.size === 0) return null;
      secCikCache = map;
      return map;
    } finally {
      clearTimeout(timer);
    }
  } catch {
    return null;
  }
}

export type SplitEvent = { ms: number; numerator: number; denominator: number };

// Split adjustment for share counts (2026-12-29 external review):
// Yahoo chart closes are split-adjusted to today's scale, but SEC
// share counts are as-filed. Multiplying them understates market cap
// by the split factor for every quarter before the first post-split
// filing (AVGO 10:1, KLA 10:1, SNDK examples). A count stated as of
// asOfMs is brought to today's scale by every split whose ex-date is
// strictly after the basis DATE (spec 2.1, same rule as
// desk/share_basis.py): a cover count as of the ex-date itself is
// already post-split, and Yahoo timestamps the split at the open
// (14:30 UTC), so comparing raw ms against a midnight basis would
// double-count it. Basis is the as-of date for cover counts and the
// filing date for weighted counts (retroactively restated).
export function adjustSharesForSplits(shares: number, asOfMs: number, splits: SplitEvent[]): number {
  const DAY_MS = 86400000;
  const basisDay = Math.floor(asOfMs / DAY_MS);
  let factor = 1;
  for (const sp of splits) {
    if (Math.floor(sp.ms / DAY_MS) > basisDay && sp.numerator > 0 && sp.denominator > 0)
      factor *= sp.numerator / sp.denominator;
  }
  return shares * factor;
}

export async function fetchMonthlyCloses(
  ticker: string,
): Promise<{ closes: { ms: number; close: number }[]; splits: SplitEvent[] }> {
  for (const host of ["query2.finance.yahoo.com", "query1.finance.yahoo.com"]) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 15000);
      try {
        const res = await fetch(`https://${host}/v8/finance/chart/${encodeURIComponent(ticker)}?range=6y&interval=1mo&events=split`, {
          headers: { "User-Agent": YAHOO_UA },
          signal: ctrl.signal,
        });
        if (!res.ok) continue;
        const body = (await res.json()) as {
          chart?: { result?: { timestamp?: number[]; indicators?: { quote?: { close?: (number | null)[] }[] }; events?: { splits?: Record<string, { date?: number; numerator?: number; denominator?: number }> } }[] };
        };
        const r = body?.chart?.result?.[0];
        const ts = r?.timestamp ?? [];
        const closes = r?.indicators?.quote?.[0]?.close ?? [];
        const out: { ms: number; close: number }[] = [];
        for (let i = 0; i < ts.length; i++) {
          const c = closes[i];
          if (typeof ts[i] === "number" && typeof c === "number" && c > 0) out.push({ ms: ts[i]! * 1000, close: c });
        }
        const splits: SplitEvent[] = Object.values(r?.events?.splits ?? {})
          .filter((sp) => typeof sp.date === "number" && typeof sp.numerator === "number" && typeof sp.denominator === "number")
          .map((sp) => ({ ms: sp.date! * 1000, numerator: sp.numerator!, denominator: sp.denominator! }));
        if (out.length > 0) return { closes: out, splits };
      } finally {
        clearTimeout(timer);
      }
    } catch {
      /* try the mirror host, then give up */
    }
  }
  return { closes: [], splits: [] };
}

// CIK overrides where SEC's company_tickers.json maps a ticker to
// a registrant other than the operating company whose filings carry
// the history. XOM: the file maps it to CIK 2115436 (ExxonMobil
// Holdings Corp, a 2025 registrant whose companyfacts carry only
// 2025–26 data); the operating company — Exxon Mobil Corporation,
// CIK 34088, referenced by the accession numbers inside the
// holdings entity's own facts — carries the full quarterly history.
export const CIK_OVERRIDES: Record<string, string> = { XOM: "0000034088" };

export type EvHistPoint = { date: string; evSales: number; ttmRevenue: number; netDebt: number; shares: number };
export type EvHistSeries = { avg: number | null; quarters: number; points: EvHistPoint[] };

export async function fetchEvHistSeries(ticker: string): Promise<EvHistSeries | null> {
  const cikMap = await secCikMap();
  const cik = CIK_OVERRIDES[ticker] ?? cikMap?.get(ticker);
  if (!cik) return null;
  let facts: Record<string, unknown> | null = null;
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 25000);
    try {
      const res = await fetch(`https://data.sec.gov/api/xbrl/companyfacts/CIK${cik}.json`, {
        headers: { "User-Agent": SEC_UA },
        signal: ctrl.signal,
      });
      if (!res.ok) return null;
      facts = (await res.json()) as Record<string, unknown>;
    } finally {
      clearTimeout(timer);
    }
  } catch {
    return null;
  }
  const DAY = 86400000;
  type FactPt = { start?: string; end?: string; val?: number; form?: string; filed?: string; frame?: string };
  const units = (taxonomy: string, tag: string, unit: string): FactPt[] => {
    const t = (facts as { facts?: Record<string, Record<string, { units?: Record<string, FactPt[]> }>> })?.facts?.[taxonomy]?.[tag];
    return t?.units?.[unit] ?? [];
  };
  // Quarterly revenue: calendar-quarter frames are EDGAR's own
  // clean quarterly values; fall back to ~3-month duration entries
  // (latest filing wins per end date) when frames are sparse.
  const REV_TAGS = [
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "SalesRevenueGoodsNet",
    // Regulated utilities (NEE) report operating revenue under
    // their own tag once the generic ones go stale.
    "RegulatedAndUnregulatedOperatingRevenue",
    // Banks present revenue net of interest expense (JPM) — the
    // standard bank top line; non-banks never report this tag.
    "RevenuesNetOfInterestExpense",
  ];
  // Full-history extension (2026-11-13, Ani: the fair-value lines
  // "dont go back to all of irens history. they need to for all
  // stocks"). The framed/duration QUARTER series above starts late
  // for two whole classes of filer: (1) names that reported under
  // IFRS as foreign private issuers before redomiciling — IREN's
  // us-gaap quarters start Sep 2024, but its ifrs-full Revenue
  // spans (20-F / 6-K, USD) run back to FY2020 and agree with the
  // us-gaap figures to the dollar where they overlap (FY2023:
  // $75,509k in both); (2) filers whose early reporting is
  // cumulative only (half-year / nine-month / year-to-date spans),
  // where individual quarters and trailing-twelve-month totals
  // exist only as exact differences / partitions of reported
  // spans. So revenue is now built from the filer's reported
  // PERIOD SPANS (60–420 days: quarters, halves, nine-month and
  // YTD cumulatives, fiscal years) across every candidate source:
  // the winning source (latest quarter end, most quarters breaks
  // a tie — the gap-audit rule) seeds the pool, any other source
  // that AGREES with the pool on at least one identical span
  // (same start+end, value within 1% — proof it is the same top
  // line in the same currency) merges in, missing quarters are
  // derived by exact span differences iterated to a fixpoint
  // (annual − 9M = Q4, 9M − H1 = Q3, H1 − Q1 = Q2 — the old Q4
  // derivation is the special case), and a TTM total is accepted
  // from a 4-quarter sum, a reported fiscal-year span, or an
  // exact partition of the trailing year into reported spans
  // (e.g. IREN Dec 2023 = Mar-23 qtr + Jun-23 qtr + H1 FY24).
  // Nothing is interpolated: a quarter end whose TTM cannot be
  // assembled from reported spans stays missing. USD units only,
  // exactly as before — non-USD IFRS filers (TSM TWD, ASML EUR)
  // still land on null rather than a mixed-currency EV.
  const REV_SOURCES: { taxonomy: string; tag: string }[] = [
    ...REV_TAGS.map((tag) => ({ taxonomy: "us-gaap", tag })),
    { taxonomy: "ifrs-full", tag: "Revenue" },
  ];
  type RevSpan = { startMs: number; endMs: number; val: number };
  const spanKey = (s: number, e: number): string => `${s}|${e}`;
  const spansOf = (taxonomy: string, tag: string): Map<string, RevSpan> => {
    const raw = new Map<string, { val: number; filed: string; startMs: number; endMs: number }>();
    for (const p of units(taxonomy, tag, "USD")) {
      if (typeof p.val !== "number" || p.val <= 0 || !p.start || !p.end) continue;
      const startMs = Date.parse(`${p.start}T00:00:00Z`);
      const endMs = Date.parse(`${p.end}T00:00:00Z`);
      const dur = (endMs - startMs) / DAY;
      if (dur < 60 || dur > 420) continue;
      const k = spanKey(startMs, endMs);
      const prev = raw.get(k);
      if (!prev || (p.filed ?? "") >= prev.filed) raw.set(k, { val: p.val, filed: p.filed ?? "", startMs, endMs });
    }
    return new Map([...raw.values()].map((s) => [spanKey(s.startMs, s.endMs), { startMs: s.startMs, endMs: s.endMs, val: s.val }]));
  };
  // A source's direct quarters: calendar-quarter frames UNION
  // ~3-month duration entries (framed value wins a tie) — the
  // pre-extension series, unchanged.
  const quartersOf = (taxonomy: string, tag: string): Map<number, number> => {
    const byEnd = new Map<number, { rev: number; filed: string }>();
    for (const p of units(taxonomy, tag, "USD")) {
      if (typeof p.val !== "number" || p.val <= 0 || !p.end) continue;
      if (p.start) {
        const dur = (Date.parse(`${p.end}T00:00:00Z`) - Date.parse(`${p.start}T00:00:00Z`)) / DAY;
        if (dur >= 75 && dur <= 120) {
          const endMs = Date.parse(`${p.end}T00:00:00Z`);
          const prev = byEnd.get(endMs);
          if (!prev || (p.filed ?? "") >= prev.filed) byEnd.set(endMs, { rev: p.val, filed: p.filed ?? "" });
        }
      }
      if (p.frame && /^CY\d{4}Q[1-4]$/.test(p.frame)) {
        const endMs = Date.parse(`${p.end}T00:00:00Z`);
        byEnd.set(endMs, { rev: p.val!, filed: p.filed ?? "" });
      }
    }
    return new Map([...byEnd.entries()].map(([endMs, v]) => [endMs, v.rev]));
  };
  let pool: Map<string, RevSpan> | null = null;
  let directQuarters: Map<number, number> | null = null;
  {
    let bestLatest = -1;
    let bestCount = -1;
    for (const src of REV_SOURCES) {
      const q = quartersOf(src.taxonomy, src.tag);
      if (q.size === 0) continue;
      const latest = Math.max(...q.keys());
      if (latest > bestLatest || (latest === bestLatest && q.size > bestCount)) {
        bestLatest = latest;
        bestCount = q.size;
        directQuarters = q;
        pool = spansOf(src.taxonomy, src.tag);
      }
    }
    // Annual-only fallback: a filer with no reported quarters at
    // all (NBIS — 20-F annuals only) still seeds a pool from its
    // fiscal-year spans when no quarterly source exists, so its
    // year-end TTM points can form. The points gate below decides
    // how much of a series that makes (NBIS: Dec 2024 + Dec 2025,
    // the whole of its traded life since relisting).
    if (!pool) {
      let bestA: { spans: Map<string, RevSpan>; latest: number; count: number } | null = null;
      for (const src of REV_SOURCES) {
        const spans = spansOf(src.taxonomy, src.tag);
        const annuals = [...spans.values()].filter((s) => {
          const d = (s.endMs - s.startMs) / DAY;
          return d >= 330 && d <= 400;
        });
        if (annuals.length === 0) continue;
        const latest = Math.max(...annuals.map((s) => s.endMs));
        if (!bestA || latest > bestA.latest || (latest === bestA.latest && annuals.length > bestA.count))
          bestA = { spans, latest, count: annuals.length };
      }
      if (bestA) {
        pool = bestA.spans;
        directQuarters = new Map();
      }
    }
    if (pool && directQuarters) {
      for (const src of REV_SOURCES) {
        const spans = spansOf(src.taxonomy, src.tag);
        if (spans.size === 0) continue;
        let agrees = false;
        for (const [k, s] of spans) {
          const w = pool.get(k);
          if (w && Math.abs(w.val - s.val) / Math.max(w.val, s.val) <= 0.01) {
            agrees = true;
            break;
          }
        }
        if (!agrees) continue;
        for (const [k, s] of spans) if (!pool.has(k)) pool.set(k, s);
        for (const [endMs, rev] of quartersOf(src.taxonomy, src.tag)) if (!directQuarters.has(endMs)) directQuarters.set(endMs, rev);
      }
    }
  }
  if (!pool || !directQuarters) return null;
  // Direct quarters that exist only as frames join the pool as
  // spans (start chained from the previous quarter end) so the
  // difference / partition machinery can use them.
  {
    const ends = [...directQuarters.keys()].sort((a, b) => a - b);
    for (let i = 0; i < ends.length; i++) {
      const endMs = ends[i]!;
      const hasSpan = [...pool.values()].some((s) => s.endMs === endMs && (s.endMs - s.startMs) / DAY >= 75 && (s.endMs - s.startMs) / DAY <= 120);
      if (hasSpan) continue;
      const startMs = (i > 0 ? ends[i - 1]! + DAY : endMs - 91 * DAY);
      pool.set(spanKey(startMs, endMs), { startMs, endMs, val: directQuarters.get(endMs)! });
    }
  }
  // Derived quarters by exact span differences, to a fixpoint:
  // (a,c) − (a,b) is the quarter (b+1d, c); (a,c) − (b,c) is the
  // quarter (a, b−1d). Only quarter-length differences qualify.
  for (let pass = 0; pass < 4; pass++) {
    const spans = [...pool.values()];
    let added = false;
    for (const a of spans) {
      for (const b of spans) {
        if (a === b) continue;
        if (a.startMs === b.startMs && b.endMs < a.endMs) {
          const startMs = b.endMs + DAY;
          const dur = Math.round((a.endMs - b.endMs) / DAY);
          if (dur >= 75 && dur <= 121 && a.val - b.val > 0 && !pool.has(spanKey(startMs, a.endMs))) {
            pool.set(spanKey(startMs, a.endMs), { startMs, endMs: a.endMs, val: a.val - b.val });
            added = true;
          }
        }
        if (a.endMs === b.endMs && b.startMs > a.startMs) {
          const endMs = b.startMs - DAY;
          const dur = Math.round((b.startMs - a.startMs) / DAY);
          if (dur >= 75 && dur <= 121 && a.val - b.val > 0 && !pool.has(spanKey(a.startMs, endMs))) {
            pool.set(spanKey(a.startMs, endMs), { startMs: a.startMs, endMs, val: a.val - b.val });
            added = true;
          }
        }
      }
    }
    if (!added) break;
  }
  // The quarter series: every quarter-length pool span by end,
  // with the direct (framed / reported) value winning its end.
  const quarterMap = new Map<number, number>();
  for (const s of pool.values()) {
    const dur = (s.endMs - s.startMs) / DAY;
    if (dur >= 75 && dur <= 121 && !quarterMap.has(s.endMs)) quarterMap.set(s.endMs, s.val);
  }
  for (const [endMs, rev] of directQuarters) quarterMap.set(endMs, rev);
  const quarters: { endMs: number; rev: number }[] = [...quarterMap.entries()]
    .map(([endMs, rev]) => ({ endMs, rev }))
    .sort((a, b) => a.endMs - b.endMs);
  // Candidate EV/S point ends: every quarter end, plus every
  // fiscal-year span end (a year-end TTM is the annual itself,
  // even when an individual quarter of that year was never
  // reported separately — IREN's Jun 2022 point).
  const candidateEnds = new Set<number>(quarters.map((q) => q.endMs));
  for (const s of pool.values()) {
    const dur = (s.endMs - s.startMs) / DAY;
    if (dur >= 330 && dur <= 400) candidateEnds.add(s.endMs);
  }
  if (candidateEnds.size < 2) return null;
  // Trailing-twelve-month revenue at a quarter end, three honest
  // routes in order: a reported fiscal-year span ending there
  // (the audited TTM by definition); the 4-quarter sum (the
  // pre-extension rule, gaps checked); an exact partition of the
  // trailing year into reported spans, walked backwards from the
  // end (annual → halves → quarters, largest first), total
  // length 330–400 days.
  const spansByEnd = new Map<number, RevSpan[]>();
  for (const s of pool.values()) {
    const list = spansByEnd.get(s.endMs) ?? [];
    list.push(s);
    spansByEnd.set(s.endMs, list);
  }
  const coverBack = (curEnd: number, accDays: number, accVal: number, depth: number, memo: Set<string>): number | null => {
    if (accDays >= 330 && accDays <= 400) return accVal;
    if (accDays > 400 || depth > 5) return null;
    const memoKey = `${curEnd}|${accDays}`;
    if (memo.has(memoKey)) return null;
    memo.add(memoKey);
    const cands = (spansByEnd.get(curEnd) ?? [])
      .filter((s) => {
        const dur = Math.round((s.endMs - s.startMs) / DAY) + 1;
        return dur >= 60 && accDays + dur <= 400;
      })
      .sort((x, y) => y.endMs - y.startMs - (x.endMs - x.startMs));
    for (const s of cands) {
      const dur = Math.round((s.endMs - s.startMs) / DAY) + 1;
      const r = coverBack(s.startMs - DAY, accDays + dur, accVal + s.val, depth + 1, memo);
      if (r != null) return r;
    }
    return null;
  };
  const ttmAt = (endMs: number): number | null => {
    // A reported fiscal-year span ending here IS the trailing
    // twelve months by definition — the audited total wins over
    // any sum of quarterly vintages (IREN's FY23 quarters, drawn
    // from three different filing vintages, sum 1.7% off its
    // audited annual).
    for (const s of spansByEnd.get(endMs) ?? []) {
      const dur = (s.endMs - s.startMs) / DAY;
      if (dur >= 330 && dur <= 400) return s.val;
    }
    const idx = quarters.findIndex((q) => q.endMs === endMs);
    if (idx >= 3) {
      let ok = true;
      let ttm = 0;
      for (let j = idx - 3; j <= idx; j++) {
        ttm += quarters[j]!.rev;
        if (j > idx - 3) {
          const gap = (quarters[j]!.endMs - quarters[j - 1]!.endMs) / DAY;
          if (gap < 60 || gap > 130) ok = false;
        }
      }
      if (ok && ttm > 0) return ttm;
    }
    return coverBack(endMs, 0, 0, 0, new Set<string>());
  };
  // Shares outstanding per quarter (instant values, reported ~a
  // month after quarter end), with the weighted diluted count for
  // the same calendar quarter as fallback.
  const sharePts = units("dei", "EntityCommonStockSharesOutstanding", "shares")
    .filter((p) => typeof p.val === "number" && p.val > 0 && p.end)
    .map((p) => ({ endMs: Date.parse(`${p.end}T00:00:00Z`), val: p.val! }));
  // Framed weighted counts keep their FILED date: a weighted count
  // restated as a comparative in a post-split filing is already on
  // the post-split scale (ASC 260 retroactive adjustment — AVGO's
  // CY2024Q2 frame reads 4.66B, filed 2025-09-10, for a quarter
  // that ended before the 10:1 split), so the split adjustment in
  // sharesAt must key off when the count was stated, not the
  // period it describes. Latest filing wins per frame.
  const dilutedByFrame = new Map<string, { val: number; filed: string; ifrs: boolean }>();
  const setFramed = (frame: string, val: number, filed: string, ifrs: boolean) => {
    const prev = dilutedByFrame.get(frame);
    // us-gaap wins over IFRS; within one taxonomy the latest filing
    // (the split-restated comparative) wins.
    if (prev && ((ifrs && !prev.ifrs) || (ifrs === prev.ifrs && filed < prev.filed))) return;
    dilutedByFrame.set(frame, { val, filed, ifrs });
  };
  for (const p of units("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding", "shares")) {
    if (p.frame && /^CY\d{4}Q[1-4]$/.test(p.frame) && typeof p.val === "number" && p.val > 0)
      setFramed(p.frame, p.val, p.filed ?? "", false);
  }
  // IFRS weighted-share frames (full-history extension): filers
  // that reported under IFRS before redomiciling carry their
  // quarterly weighted counts only there (IREN's CY2021Q4–
  // CY2024Q1 frames). Same frame key, same fallback role.
  for (const tag of ["WeightedAverageShares", "AdjustedWeightedAverageShares"]) {
    for (const p of units("ifrs-full", tag, "shares")) {
      if (p.frame && /^CY\d{4}Q[1-4]$/.test(p.frame) && typeof p.val === "number" && p.val > 0)
        setFramed(p.frame, p.val, p.filed ?? "", true);
      // (ifrs=true: never overrides a us-gaap frame — see setFramed)
    }
  }
  // Duration-based weighted shares (full-history extension): a
  // weighted count whose reported period ENDS at the quarter end
  // (quarter span preferred over the fiscal-year span — IREN has
  // no dei counts before Oct 2025 and no Q2 frames, but its FY22 /
  // FY25 weighted diluted counts end exactly on those year ends).
  const weightedByEnd = new Map<number, { val: number; dur: number; filed: string }>();
  {
    const addWeighted = (taxonomy: string, tag: string) => {
      for (const p of units(taxonomy, tag, "shares")) {
        if (typeof p.val !== "number" || p.val <= 0 || !p.start || !p.end) continue;
        const dur = (Date.parse(`${p.end}T00:00:00Z`) - Date.parse(`${p.start}T00:00:00Z`)) / DAY;
        if (dur < 75 || dur > 400) continue;
        const endMs = Date.parse(`${p.end}T00:00:00Z`);
        const prev = weightedByEnd.get(endMs);
        if (!prev || dur < prev.dur || (dur === prev.dur && (p.filed ?? "") >= prev.filed)) weightedByEnd.set(endMs, { val: p.val, dur, filed: p.filed ?? "" });
      }
    };
    addWeighted("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding");
    addWeighted("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic");
    addWeighted("ifrs-full", "WeightedAverageShares");
    addWeighted("ifrs-full", "AdjustedWeightedAverageShares");
  }
  const frameOf = (endMs: number): string => {
    const d = new Date(endMs);
    return `CY${d.getUTCFullYear()}Q${Math.floor(d.getUTCMonth() / 3) + 1}`;
  };
  // Returns the count plus the date it was stated as of, so the
  // caller can split-adjust it to the price series' scale.
  const sharesAt = (endMs: number): { val: number; asOfMs: number } | null => {
    let best: { dist: number; val: number; endMs: number } | null = null;
    for (const p of sharePts) {
      if (p.endMs < endMs - 15 * DAY || p.endMs > endMs + 75 * DAY) continue;
      const dist = Math.abs(p.endMs - (endMs + 30 * DAY));
      if (!best || dist < best.dist) best = { dist, val: p.val, endMs: p.endMs };
    }
    if (best) return { val: best.val, asOfMs: best.endMs };
    // Weighted fallbacks: as-of is the FILED date (see dilutedByFrame
    // above) — a post-split comparative is already split-adjusted,
    // and adjusting it again would inflate market cap by the split
    // factor. A count filed before the split still adjusts.
    const framed = dilutedByFrame.get(frameOf(endMs));
    if (framed != null)
      return { val: framed.val, asOfMs: framed.filed ? Date.parse(`${framed.filed}T00:00:00Z`) : endMs };
    for (const [e, w] of weightedByEnd) {
      if (Math.abs(e - endMs) <= 3 * DAY)
        return { val: w.val, asOfMs: w.filed ? Date.parse(`${w.filed}T00:00:00Z`) : e };
    }
    return null;
  };
  // Balance-sheet instants (debt / cash / preferred / minority) —
  // reported AS OF the quarter end itself, so the match window hugs
  // the quarter end. Zero is a real value (a debt-free filer reports
  // 0); a tag that never appears leaves its series empty.
  const instantSeries = (tag: string, taxonomy = "us-gaap"): { endMs: number; val: number }[] => {
    const byEnd = new Map<number, { val: number; filed: string }>();
    for (const p of units(taxonomy, tag, "USD")) {
      if (typeof p.val !== "number" || p.val < 0 || !p.end) continue;
      const endMs = Date.parse(`${p.end}T00:00:00Z`);
      const prev = byEnd.get(endMs);
      if (!prev || (p.filed ?? "") >= prev.filed) byEnd.set(endMs, { val: p.val, filed: p.filed ?? "" });
    }
    return [...byEnd.entries()].map(([endMs, v]) => ({ endMs, val: v.val }));
  };
  // Two balance-sheet lookups, kept strictly separate: a value
  // REPORTED at the quarter end always beats a carried one, across
  // every tag — a stale carried total must never shadow an exact
  // current figure from another tag (IREN's annual LongTermDebt,
  // carried, vs its convertible notes reported that very quarter).
  const atWindow = (series: { endMs: number; val: number }[], endMs: number): number | null => {
    let best: { dist: number; val: number } | null = null;
    for (const p of series) {
      if (p.endMs < endMs - 50 * DAY || p.endMs > endMs + 15 * DAY) continue;
      const dist = Math.abs(p.endMs - endMs);
      if (!best || dist < best.dist) best = { dist, val: p.val };
    }
    return best?.val ?? null;
  };
  // Carry-forward: a balance-sheet item persists until the filer
  // reports it again, so when nothing was reported in the window
  // (a filer skipped the tag for a quarter or two — WULF's 2025
  // debt ends, CDNS's new notes), the filer's LAST reported value
  // within the prior 200 days is the honest read. Never carried
  // from the future, never across more than ~2 quarters.
  const atCarried = (series: { endMs: number; val: number }[], endMs: number): number | null => {
    let carried: { endMs: number; val: number } | null = null;
    for (const p of series) {
      if (p.endMs > endMs + 15 * DAY || p.endMs < endMs - 200 * DAY) continue;
      if (!carried || p.endMs > carried.endMs) carried = p;
    }
    return carried?.val ?? null;
  };
  const atQuarterEnd = (series: { endMs: number; val: number }[], endMs: number): number | null =>
    atWindow(series, endMs) ?? atCarried(series, endMs);
  const firstAt = (
    list: { endMs: number; val: number }[][],
    endMs: number,
    fn: (s: { endMs: number; val: number }[], e: number) => number | null,
  ): number | null => {
    for (const s of list) {
      const v = fn(s, endMs);
      if (v != null) return v;
    }
    return null;
  };
  const debtCurrentS = instantSeries("DebtCurrent");
  const debtNoncurrentS = instantSeries("LongTermDebtNoncurrent");
  const debtLtdCurrentS = instantSeries("LongTermDebtCurrent");
  // Total-debt candidates in priority order — exactly ONE source is
  // used per quarter end, never a sum across tags (the annual
  // LongTermDebt figure already includes what the converts tag
  // carries quarterly for names like IREN, whose debt is mostly
  // convertible notes reported quarterly under their own tag and
  // only annually under LongTermDebt*). The combined-amount tag
  // leads: GE reports its whole debt stack under it quarterly while
  // its noncurrent component tag is absent.
  const debtTotalSeries = [
    instantSeries("DebtLongtermAndShorttermCombinedAmount"),
    instantSeries("LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"),
    instantSeries("LongTermDebt"),
    instantSeries("ConvertibleNotesPayable"),
    // IREN's converts sit under the long-term tag in its annual
    // filings (a reported 0 at Jun 2024 — before the Dec 2024
    // issuance — is what lets its Jun 2024 point resolve).
    instantSeries("ConvertibleLongTermNotesPayable"),
    instantSeries("LongTermNotesPayable"),
    instantSeries("NotesPayable"),
    instantSeries("LongtermBorrowings"),
    // IFRS total borrowings (full-history extension): the only
    // debt line IREN reported in its 20-F / 6-K years.
    instantSeries("Borrowings", "ifrs-full"),
  ];
  const allDebtSeries = [debtCurrentS, debtNoncurrentS, debtLtdCurrentS, ...debtTotalSeries];
  // Cash tag chain — filers migrate here too (gap audit 2026-11-13):
  // SLB moved to plain "Cash" in 2016; PG and GE moved to the
  // combined cash + restricted-cash line (the ASU 2016-18 ending
  // cash total) around 2018–2020, which is exactly where their
  // carrying-value series stop. First tag with a value at the
  // quarter end wins.
  const cashSeries = [
    instantSeries("CashAndCashEquivalentsAtCarryingValue"),
    instantSeries("Cash"),
    instantSeries("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"),
    // IFRS cash (full-history extension): reported at every
    // quarter end of IREN's 20-F / 6-K years, where the us-gaap
    // carrying-value series has not started yet.
    instantSeries("CashAndCashEquivalents", "ifrs-full"),
  ];
  const prefS = instantSeries("PreferredStockValue");
  const minorityS = instantSeries("MinorityInterest");
  const netDebtAt = (endMs: number): number | null => {
    // Debt selection, in strict order (reported-at-the-quarter
    // values before carried ones, complete figures before partial):
    // 1. both component legs reported in the window — their sum;
    // 2. a total reported in the window (a one-legged sum
    //    understates the stack — GE: current leg only, noncurrent
    //    tag absent, combined total present);
    // 3. a one-legged window sum, upgraded to a CARRIED total when
    //    one exists (MU reports only its current portion quarterly;
    //    its total is annual — the carried total is far truer than
    //    the current portion alone);
    // 4. carried components, then a carried total (WULF's skipped
    //    2025 debt quarters, CDNS's sparse new notes).
    // DebtCurrent and LongTermDebtCurrent are the same current leg
    // under two names — one or the other, never both.
    const dcW = atWindow(debtCurrentS, endMs) ?? atWindow(debtLtdCurrentS, endMs);
    const dncW = atWindow(debtNoncurrentS, endMs);
    const compW = dcW != null || dncW != null ? (dcW ?? 0) + (dncW ?? 0) : null;
    const windowTotal = firstAt(debtTotalSeries, endMs, atWindow);
    const carriedTotal = firstAt(debtTotalSeries, endMs, atCarried);
    let debt: number | null;
    if (compW != null && dcW != null && dncW != null) debt = compW;
    else if (windowTotal != null) debt = windowTotal;
    else if (compW != null) debt = carriedTotal ?? compW;
    else {
      const dcC = atCarried(debtCurrentS, endMs) ?? atCarried(debtLtdCurrentS, endMs);
      const dncC = atCarried(debtNoncurrentS, endMs);
      const compC = dcC != null || dncC != null ? (dcC ?? 0) + (dncC ?? 0) : null;
      debt = compC ?? carriedTotal;
    }
    // Cash: the whole tag chain on reported values first, then the
    // whole chain carried — a carried value from an earlier tag
    // never shadows a reported value from a later one.
    const cash = firstAt(cashSeries, endMs, atWindow) ?? firstAt(cashSeries, endMs, atCarried);
    if (debt == null && cash != null) {
      // Debt-free read: no debt figure at this quarter end AND no
      // nonzero debt reported within a year either way — the filer
      // genuinely carries no debt (ANET, CRDO, ARM and PLTR in their
      // debt-free years). A levered filer reports debt at least
      // annually, so the ±370-day scan keeps this from ever zeroing
      // a name that actually owes.
      let anyDebtNear = false;
      for (const s of allDebtSeries) {
        for (const p of s) {
          if (p.val > 0 && Math.abs(p.endMs - endMs) <= 370 * DAY) {
            anyDebtNear = true;
            break;
          }
        }
        if (anyDebtNear) break;
      }
      if (!anyDebtNear) debt = 0;
    }
    if (debt == null || cash == null) return null;
    return debt + (atQuarterEnd(prefS, endMs) ?? 0) + (atQuarterEnd(minorityS, endMs) ?? 0) - cash;
  };
  const { closes: monthly, splits } = await fetchMonthlyCloses(ticker);
  if (monthly.length === 0) return null;
  const priceAt = (endMs: number): number | null => {
    const d = new Date(endMs);
    const monthStart = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1);
    let fallback: number | null = null;
    for (const b of monthly) {
      if (b.ms === monthStart) return b.close;
      if (b.ms <= endMs + 40 * DAY) fallback = b.close;
    }
    return fallback;
  };
  // Quarter-end trailing EV/S points: TTM revenue at that
  // quarter end (see ttmAt — four-quarter sum, reported fiscal
  // year, or an exact span partition), and the quarter's EV needs
  // shares, price and net debt all present. Each point
  // keeps its fundamentals (TTM revenue / net debt / shares) so
  // the fair-value chart can invert the EV identity at that
  // quarter: fair price = (anchor multiple × TTM revenue −
  // net debt) ÷ shares.
  const points: EvHistPoint[] = [];
  for (const endMs of [...candidateEnds].sort((a, b) => a - b)) {
    const ttm = ttmAt(endMs);
    if (ttm == null || ttm <= 0) continue;
    const shareCount = sharesAt(endMs);
    const price = priceAt(endMs);
    const netDebt = netDebtAt(endMs);
    if (shareCount == null || price == null || netDebt == null) continue;
    // Bring the as-filed count to the split-adjusted price scale.
    const shares = adjustSharesForSplits(shareCount.val, shareCount.asOfMs, splits);
    const ev = price * shares + netDebt;
    if (!(ev > 0)) continue;
    const evs = ev / ttm;
    if (Number.isFinite(evs) && evs > 0)
      points.push({
        date: new Date(endMs).toISOString().slice(0, 10),
        evSales: Math.round(evs * 100) / 100,
        ttmRevenue: Math.round(ttm),
        netDebt: Math.round(netDebt),
        shares: Math.round(shares),
      });
  }
  // The SERIES (chart points) needs only ≥2 points — an annual-
  // only filer's two year-end steps still span its traded history
  // (NBIS). The own-history AVERAGE keeps its ≥4-point gate: with
  // fewer points the average is null (n/a), never a two-point mean
  // dressed up as a history average.
  if (points.length < 2) return null;
  const last = points.slice(-12);
  const avg = last.length >= 4 ? Math.round((last.reduce((a, b) => a + b.evSales, 0) / last.length) * 100) / 100 : null;
  return { avg, quarters: avg != null ? last.length : 0, points };
}

// Names whose EDGAR series was attempted by the detail-view lazy
// backfill and honestly does not exist (ETFs, 20-F filers) — the
// backfill does not re-fetch them on every open in this worker.
export const lazyHistMissed = new Set<string>();
// Names whose stored series the detail view already tried to
// EXTEND once in this worker (full-history reconstruction — a
// series stored before it can start years after the name's price
// history). One attempt per name per worker session; the stored
// series is replaced only when the refetch reaches earlier or
// resolves more points.
export const lazyHistExtendTried = new Set<string>();

export async function fetchYahooValuations(tickers: string[], quarantines?: string[]): Promise<Map<string, ValuationData>> {
  const out = new Map<string, ValuationData>();
  const auth = await getYahooAuth();
  if (!auth) return out;
  const crumbQ = `crumb=${encodeURIComponent(auth.crumb)}`;
  const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
  const raw = (o: unknown): number | null =>
    o != null && typeof o === "object" && "raw" in o ? num((o as { raw?: unknown }).raw) : null;
  const pos = (v: number | null): number | null => (v != null && v > 0 ? v : null);
  const r2 = (v: number | null): number | null => (v == null ? null : Math.round(v * 100) / 100);

  // Batch quotes (25 symbols per call): trailing / forward P/E, TTM
  // EPS (the PEG gate), market cap (the P/S numerator), the quote's
  // own price (the live-recompute anchor), shares outstanding and
  // the FINANCIAL currency the name's statements are reported in
  // (the gate's currency leg — see the gate note above).
  const quotes = new Map<
    string,
    {
      peTrailing: number | null;
      peForward: number | null;
      epsTtm: number | null;
      marketCap: number | null;
      basePrice: number | null;
      shares: number | null;
      finCurrency: string | null;
    }
  >();
  for (let i = 0; i < tickers.length; i += 25) {
    const chunk = tickers.slice(i, i + 25);
    const body = (await yahooApi(`/v7/finance/quote?symbols=${chunk.map(encodeURIComponent).join(",")}&${crumbQ}`, auth)) as {
      quoteResponse?: { result?: Record<string, unknown>[] };
    } | null;
    for (const q of body?.quoteResponse?.result ?? []) {
      const sym = typeof q.symbol === "string" ? q.symbol : null;
      if (!sym) continue;
      quotes.set(sym, {
        peTrailing: pos(num(q.trailingPE)),
        peForward: pos(num(q.forwardPE)),
        epsTtm: num(q.epsTrailingTwelveMonths),
        marketCap: pos(num(q.marketCap)),
        basePrice: pos(num(q.regularMarketPrice)),
        shares: pos(num(q.sharesOutstanding)),
        finCurrency: typeof q.financialCurrency === "string" ? q.financialCurrency : null,
      });
    }
  }
  // FX rates for the non-USD financial currencies present (EUR for
  // ASML, TWD for TSM in this universe): one batch quote for
  // <CCY>USD=X per distinct currency, with the inverse quote as
  // fallback. A currency with no rate stays absent from the map and
  // fetchOne quarantines that name's currency-dependent figures.
  const fxRates = new Map<string, number>([["USD", 1]]);
  const fxNeeded = [...new Set([...quotes.values()].map((q) => q.finCurrency).filter((c): c is string => c != null && c !== "USD"))];
  if (fxNeeded.length > 0) {
    const fxBody = (await yahooApi(
      `/v7/finance/quote?symbols=${fxNeeded.map((c) => encodeURIComponent(`${c}USD=X`)).join(",")}&${crumbQ}`,
      auth,
    )) as { quoteResponse?: { result?: Record<string, unknown>[] } } | null;
    for (const q of fxBody?.quoteResponse?.result ?? []) {
      const sym = typeof q.symbol === "string" ? q.symbol : "";
      const rate = pos(num(q.regularMarketPrice));
      if (sym.endsWith("USD=X") && rate != null) fxRates.set(sym.slice(0, 3), rate);
    }
    for (const c of fxNeeded) {
      if (fxRates.has(c)) continue;
      const inv = (await yahooApi(`/v7/finance/quote?symbols=${encodeURIComponent(`USD${c}=X`)}&${crumbQ}`, auth)) as {
        quoteResponse?: { result?: Record<string, unknown>[] };
      } | null;
      const p = pos(num(inv?.quoteResponse?.result?.[0]?.regularMarketPrice));
      if (p != null) fxRates.set(c, 1 / p);
    }
  }
  // Per-ticker quoteSummary: EV multiples, PEG, margins, growth,
  // revenue (the P/S denominator).
  const fetchOne = async (ticker: string): Promise<void> => {
    const q = quotes.get(ticker);
    const body = (await yahooApi(
      `/v10/finance/quoteSummary/${encodeURIComponent(ticker)}?modules=defaultKeyStatistics,financialData,earningsTrend,incomeStatementHistoryQuarterly&${crumbQ}`,
      auth,
    )) as {
      quoteSummary?: {
        result?: {
          defaultKeyStatistics?: Record<string, unknown>;
          financialData?: Record<string, unknown>;
          earningsTrend?: { trend?: unknown };
          incomeStatementHistoryQuarterly?: { incomeStatementHistory?: { endDate?: { fmt?: string }; totalRevenue?: { raw?: unknown } }[] };
        }[];
      };
    } | null;
    const r = body?.quoteSummary?.result?.[0];
    // Own-history average EV/S (SEC EDGAR + monthly closes) — an
    // independent source, attempted even when Yahoo missed, so a
    // Yahoo outage doesn't blank the history read. The full
    // point-in-time series rides along for the fair-value chart.
    const hist = await fetchEvHistSeries(ticker).catch(() => null);
    if (!q && !r && !hist) return; // all sources missed — caller keeps stored values
    const ks = r?.defaultKeyStatistics ?? {};
    const fd = r?.financialData ?? {};
    const pegRaw = pos(raw(ks.pegRatio));
    const pm = raw(ks.profitMargins);
    const rg = raw(fd.revenueGrowth);
    const peForward = q?.peForward ?? pos(raw(ks.forwardPE));
    const evEbitdaRaw = pos(raw(ks.enterpriseToEbitda));
    const basePrice = q?.basePrice ?? pos(raw(fd.currentPrice));
    // Total shares implied by market cap ÷ price FIRST: Yahoo's
    // sharesOutstanding is single-class for dual-class names
    // (GOOGL 5.888B class A vs ~12.3B total, META, CRWV), and the
    // live recompute (shares × live price + net debt) halved
    // GOOGL's EV/fwd sales to 2.49× vs the true ~5.4× on
    // 2026-12-14 — parity caught it. Market cap counts all classes.
    const shares =
      q?.marketCap != null && basePrice != null
        ? q.marketCap / basePrice
        : q?.shares ?? pos(raw(ks.sharesOutstanding));
    const mcapAnchor = q?.marketCap ?? (basePrice != null && shares != null ? basePrice * shares : null);
    // --- Validation gate (see the gate note above): convert to
    // USD first, validate every input second, compute multiples
    // last. Statement figures are in the name's financial
    // currency; market cap / EV are USD. toUsd nulls a figure when
    // its currency has no FX rate — quarantined, never mixed.
    const finCurrency = q?.finCurrency ?? "USD";
    const fx = finCurrency === "USD" ? 1 : (fxRates.get(finCurrency) ?? null);
    const toUsd = (v: number | null): number | null => (v == null ? null : fx == null ? null : v * fx);
    const quarantine = (reason: string): void => {
      const msg = `${ticker}: ${reason}`;
      if (quarantines && !quarantines.includes(msg)) quarantines.push(msg);
      console.warn(`[valuation-gate] quarantined ${msg}`);
    };
    if (finCurrency !== "USD" && fx == null) quarantine(`no FX rate for ${finCurrency} — currency-dependent fundamentals withheld`);
    const totalRevenue = toUsd(pos(raw(fd.totalRevenue)));
    // EV selection: Yahoo's enterpriseValue is used only when it
    // passes the integrity gate against market cap. A failing EV
    // is rebuilt from the balance-sheet lines (total debt − total
    // cash, FX-converted) and re-gated; when neither passes, every
    // EV multiple is quarantined (null) while the P/S family —
    // which needs only market cap and revenue — still publishes.
    // Fundamentals for the live recompute: net debt is EV − market
    // cap; TTM EBITDA is implied by EV ÷ EV/EBITDA, falling back
    // to the statements' own EBITDA; forward EPS is implied by
    // anchor ÷ forward P/E.
    const yahooEv = pos(raw(ks.enterpriseValue));
    const totalDebtUsd = toUsd(pos(raw(fd.totalDebt)));
    const totalCashRaw = raw(fd.totalCash);
    const totalCashUsd = toUsd(totalCashRaw != null && totalCashRaw >= 0 ? totalCashRaw : null);
    let enterpriseValue: number | null = null;
    let evRebuilt = false;
    if (evPassesIntegrity(yahooEv, mcapAnchor)) {
      enterpriseValue = yahooEv;
    } else if (mcapAnchor != null && totalDebtUsd != null && totalCashUsd != null) {
      const rebuilt = mcapAnchor + totalDebtUsd - totalCashUsd;
      if (evPassesIntegrity(rebuilt, mcapAnchor)) {
        enterpriseValue = rebuilt;
        evRebuilt = true;
      }
    }
    if (enterpriseValue == null && (yahooEv != null || totalDebtUsd != null || totalCashUsd != null))
      quarantine("enterprise value failed integrity vs market cap and could not be rebuilt from debt/cash — EV multiples withheld");
    const netDebt = enterpriseValue != null && mcapAnchor != null ? enterpriseValue - mcapAnchor : null;
    const ebitda = enterpriseValue != null && evEbitdaRaw != null && !evRebuilt ? enterpriseValue / evEbitdaRaw : toUsd(pos(raw(fd.ebitda)));
    const evSales =
      enterpriseValue == null
        ? null
        : evRebuilt
          ? r2(totalRevenue != null ? enterpriseValue / totalRevenue : null)
          : r2(pos(raw(ks.enterpriseToRevenue)));
    const evEbitda =
      enterpriseValue == null
        ? null
        : evRebuilt
          ? r2(ebitda != null && ebitda > 0 ? enterpriseValue / ebitda : null)
          : r2(evEbitdaRaw);
    // NTM consensus revenue (see ntmRevenueFromTrend): reported
    // quarters from the quarterly income statements + the earnings
    // trend's quarterly / fiscal-year revenue estimates — all in
    // the financial currency, converted here, then gated against
    // the name's reported TTM revenue.
    const qActuals = (r?.incomeStatementHistoryQuarterly?.incomeStatementHistory ?? [])
      .map((s) => {
        const endMs = s.endDate?.fmt ? Date.parse(`${s.endDate.fmt}T00:00:00Z`) : NaN;
        const rev = typeof s.totalRevenue?.raw === "number" ? s.totalRevenue.raw : null;
        return Number.isFinite(endMs) && rev != null && rev > 0 ? { endMs, rev } : null;
      })
      .filter((a): a is { endMs: number; rev: number } => a != null);
    let revenueForward = toUsd(ntmRevenueFromTrend(r?.earningsTrend?.trend, qActuals, Date.now()));
    if (revenueForward != null && totalRevenue != null) {
      const ratio = revenueForward / totalRevenue;
      if (ratio < NTM_TTM_MIN || ratio > NTM_TTM_MAX) {
        quarantine(
          `NTM consensus revenue is ${ratio.toFixed(2)}× TTM revenue — outside [${NTM_TTM_MIN}, ${NTM_TTM_MAX}] — forward multiples withheld`,
        );
        revenueForward = null;
      }
    }
    let evSalesForward = r2(enterpriseValue != null && revenueForward != null ? enterpriseValue / revenueForward : null);
    let priceSalesForward = r2(mcapAnchor != null && revenueForward != null ? mcapAnchor / revenueForward : null);
    if (evSalesForward != null && (evSalesForward < EV_FWD_MIN || evSalesForward > EV_FWD_MAX)) {
      quarantine(`EV / fwd sales ${evSalesForward}× outside [${EV_FWD_MIN}, ${EV_FWD_MAX}] — forward multiples withheld`);
      evSalesForward = null;
      priceSalesForward = null;
      revenueForward = null;
    }
    out.set(ticker, {
      peTrailing: r2(q?.peTrailing ?? null),
      peForward: r2(peForward),
      peg: r2(pegRaw != null && q?.epsTtm != null && q.epsTtm > 0 ? pegRaw : null),
      priceSales: r2(q?.marketCap != null && totalRevenue != null ? q.marketCap / totalRevenue : null),
      evSales,
      evEbitda,
      priceBook: r2(pos(raw(ks.priceToBook))),
      profitMargin: pm != null ? Math.round(pm * 1000) / 10 : null,
      revenueGrowth: rg != null ? Math.round(rg * 1000) / 10 : null,
      valuationBasePrice: basePrice,
      sharesOutstanding: shares,
      netDebt,
      totalRevenue,
      ebitda,
      epsTtm: q?.epsTtm ?? null,
      epsForward: basePrice != null && peForward != null && peForward > 0 ? basePrice / peForward : null,
      // Forward sales: NTM consensus revenue from the earnings
      // trend + reported quarters (null when no reliable consensus
      // closes the arithmetic or the validation gate quarantines
      // it — never invented), EV / fwd sales at the anchor (the
      // gated enterprise value over the NTM revenue; the live
      // recompute rebuilds it as live cap + stored net debt), the
      // minor P/S (fwd) figure, and the EDGAR own-history EV/S
      // average.
      evSalesForward,
      priceSalesForward,
      revenueForward,
      evHistAvg: hist?.avg ?? null,
      evHistQuarters: hist?.quarters ?? null,
      evHistSeries: hist?.points ?? [],
    });
  };
  for (let i = 0; i < tickers.length; i += 8) {
    await Promise.all(tickers.slice(i, i + 8).map(fetchOne));
  }
  return out;
}

// ---------------------------------------------------------------------------
// Live valuations (Ani's follow-up, 2026-11-13: "do these valuations
// also get updated in realtime"). The stored multiples are fetched
// at the 8am/8pm full refresh, but every price-driven multiple is a
// function of price over a fundamental that only changes at filings
// — so between refreshes the multiples are recomputed from the LIVE
// price and the stored fundamentals:
//   market cap (live) = shares × live price
//   EV (live)         = market cap (live) + net debt
//   P/E               = live price ÷ TTM EPS        (EPS > 0 only)
//   forward P/E       = live price ÷ forward EPS
//   P/S               = market cap (live) ÷ TTM revenue
//   EV/Sales          = EV (live) ÷ TTM revenue
//   EV/EBITDA         = EV (live) ÷ TTM EBITDA
//   PEG               = stored PEG × live ÷ anchor (scales with P/E)
// Where a fundamental is missing (older rows, partial Yahoo reads)
// the multiple falls back to proportional scaling off the anchor
// price — exact for the P/E family, a close approximation for the
// EV family (it ignores the fixed net-debt offset) until the next
// full refresh stores the real fundamentals. A row with NO anchor
// is returned unchanged: its multiples stay at the last refresh's
// values rather than being scaled off an unknown base. Profit
// margin and revenue growth are not price-driven and never move.
// The sector medians / gaps / verdicts need no separate handling:
// buildPeerGroups runs over these live-adjusted snapshots, so the
// whole peer table moves together on the same basis.
// ---------------------------------------------------------------------------
export function r2v(v: number | null): number | null {
  return v == null || !Number.isFinite(v) || v <= 0 ? null : Math.round(v * 100) / 100;
}

// One market-cap basis (2026-12-29, Ani: "we cant get that data?").
// IREN's share count jumped on real issuance, and the two providers
// disagreed: the primary quote's cap implied a stale ~412.9M shares
// ($5.83B at $14.12) while the Yahoo valuation fetch carried the
// validated 424.36M count ($5.99B) — the count every multiple on
// the board already uses. The data existed; the stored cap simply
// sat on the other provider's basis, and the anchor-price early
// returns below never reconciled it. Whenever a share count is on
// file, the cap IS shares × price; the provider cap is only the
// fallback for a name with no count.
export function reconciledMarketCap(
  sharesOutstanding: number | null,
  price: number | null,
  fallback: number | null,
): number | null {
  if (sharesOutstanding != null && sharesOutstanding > 0 && price != null && price > 0)
    return Math.round(sharesOutstanding * price);
  return fallback;
}

export function applyLiveValuation(rawSnap: Snapshot): Snapshot {
  // Validation gate, serve-time mirror: quarantined stored fields
  // (a pre-gate row like ASML's $31.28T net debt) are nulled BEFORE
  // any recompute, so neither the early returns nor the live
  // scaling below can resurrect a failed multiple.
  const gated = quarantineStoredValuation(rawSnap);
  // 52-week range guard (2026-11-14, serve-time mirror of the
  // fetch-time repair in refreshDashboard): a stored range the
  // price sits more than 5% outside of is not the listed
  // instrument's USD range (CLS stored a $276.06 low under a
  // $240.34 price; TSM's stored range was TWD) — quarantine it to
  // n/a so an impossible range never renders, until the next full
  // refresh repairs it from the USD source. A price a few percent
  // beyond the range is ordinary stale-range lag and renders.
  const snap =
    gated.price != null &&
    ((gated.week52Low != null && gated.price < gated.week52Low * 0.95) ||
      (gated.week52High != null && gated.price > gated.week52High * 1.05))
      ? { ...gated, week52High: null, week52Low: null }
      : gated;
  const live = snap.price;
  const base = snap.valuationBasePrice;
  if (live == null || live <= 0) return snap;
  // No anchor: multiples stay at the last refresh's values, but the
  // cap still reconciles to the stored share count (see
  // reconciledMarketCap) — a provider cap on a stale count never
  // renders beside multiples computed on the current one.
  if (base == null || base <= 0)
    return { ...snap, marketCap: reconciledMarketCap(snap.sharesOutstanding, live, snap.marketCap) };
  if (Math.abs(live - base) / base < 0.0005) {
    // Price has not moved off the anchor — multiples already live.
    // The cap still reconciles: at the anchor the stored provider
    // cap can sit on a stale share count (IREN Dec 29: $5.83B
    // stored vs 424.36M × $14.12 = $5.99B).
    return {
      ...snap,
      marketCap: reconciledMarketCap(snap.sharesOutstanding, live, snap.marketCap),
      valuationLiveAt: snap.valuationLiveAt ?? snap.asOf,
    };
  }
  const ratio = live / base;
  const mcapLive = reconciledMarketCap(
    snap.sharesOutstanding,
    live,
    snap.marketCap != null ? snap.marketCap * ratio : null,
  );
  const evLive = mcapLive != null && snap.netDebt != null ? mcapLive + snap.netDebt : null;
  return {
    ...snap,
    marketCap: mcapLive != null ? Math.round(mcapLive) : snap.marketCap,
    peTrailing: snap.epsTtm != null && snap.epsTtm > 0 ? r2v(live / snap.epsTtm) : r2v(snap.peTrailing != null ? snap.peTrailing * ratio : null),
    peForward: snap.epsForward != null && snap.epsForward > 0 ? r2v(live / snap.epsForward) : r2v(snap.peForward != null ? snap.peForward * ratio : null),
    peg: r2v(snap.peg != null ? snap.peg * ratio : null),
    priceSales:
      mcapLive != null && snap.totalRevenue != null && snap.totalRevenue > 0
        ? r2v(mcapLive / snap.totalRevenue)
        : r2v(snap.priceSales != null ? snap.priceSales * ratio : null),
    // Forward multiples ride the live price over the stored NTM
    // consensus revenue (the consensus itself moves only at the
    // full refresh, like every other fundamental): EV / fwd sales
    // from the live EV (live cap + stored net debt), P/S (fwd) from
    // the live cap alone.
    evSalesForward:
      evLive != null && snap.revenueForward != null && snap.revenueForward > 0
        ? r2v(evLive / snap.revenueForward)
        : r2v(snap.evSalesForward != null ? snap.evSalesForward * ratio : null),
    priceSalesForward:
      mcapLive != null && snap.revenueForward != null && snap.revenueForward > 0
        ? r2v(mcapLive / snap.revenueForward)
        : r2v(snap.priceSalesForward != null ? snap.priceSalesForward * ratio : null),
    evSales:
      evLive != null && snap.totalRevenue != null && snap.totalRevenue > 0
        ? r2v(evLive / snap.totalRevenue)
        : r2v(snap.evSales != null ? snap.evSales * ratio : null),
    evEbitda:
      evLive != null && snap.ebitda != null && snap.ebitda > 0
        ? r2v(evLive / snap.ebitda)
        : r2v(snap.evEbitda != null ? snap.evEbitda * ratio : null),
    priceBook: r2v(snap.priceBook != null ? snap.priceBook * ratio : null),
    valuationLiveAt: snap.asOf,
  };
}

// The same recompute for refreshPrices' raw stored payload (plain
// JSON, not a parsed snapshot): given the payload BEFORE the price
// overwrite and the fresh quote, returns the valuation fields to
// merge in. A payload with no anchor gets one established at its
// pre-poll price — its stored multiples were fetched against
// (approximately) that price, so future polls scale from a known
// base; the next full refresh replaces the anchor with the exact
// fetch price and real fundamentals.
export function liveValuationPatch(payload: Record<string, unknown>, newPrice: number, liveAtIso: string): Record<string, unknown> {
  const numF = (k: string): number | null => (typeof payload[k] === "number" && Number.isFinite(payload[k] as number) ? (payload[k] as number) : null);
  let base = numF("valuationBasePrice");
  const patch: Record<string, unknown> = { valuationLiveAt: liveAtIso };
  // The cap reconciles to the stored share count on EVERY poll,
  // including the early returns: a provider cap struck on a stale
  // count (IREN Dec 29 issuance) must not persist beside multiples
  // computed on the validated count.
  const cap = reconciledMarketCap(numF("sharesOutstanding"), newPrice, null);
  if (cap != null) patch.marketCap = cap;
  if (base == null || base <= 0) {
    const oldPrice = numF("price");
    if (oldPrice != null && oldPrice > 0) patch.valuationBasePrice = oldPrice;
    return patch; // multiples stay at base this poll; they scale from the next one
  }
  if (newPrice <= 0 || Math.abs(newPrice - base) / base < 0.0005) return patch;
  // Validation gate, serve-time mirror (see quarantineStoredValuation):
  // the poll recomputes from the QUARANTINED stored fields, so a
  // pre-gate row's failed multiples are written back as null on the
  // first moving poll instead of being scaled forward forever.
  const clean = quarantineStoredValuation({
    netDebt: numF("netDebt"),
    totalRevenue: numF("totalRevenue"),
    revenueForward: numF("revenueForward"),
    evSales: numF("evSales"),
    evEbitda: numF("evEbitda"),
    evSalesForward: numF("evSalesForward"),
    priceSales: numF("priceSales"),
    priceSalesForward: numF("priceSalesForward"),
  });
  const ratio = newPrice / base;
  const mcapLive = reconciledMarketCap(
    numF("sharesOutstanding"),
    newPrice,
    numF("marketCap") != null ? numF("marketCap")! * ratio : null,
  );
  const netDebt = clean.netDebt;
  const evLive = mcapLive != null && netDebt != null ? mcapLive + netDebt : null;
  const totalRevenue = clean.totalRevenue;
  const ebitda = numF("ebitda");
  const epsTtm = numF("epsTtm");
  const epsForward = numF("epsForward");
  if (mcapLive != null) patch.marketCap = Math.round(mcapLive);
  patch.peTrailing = epsTtm != null && epsTtm > 0 ? r2v(newPrice / epsTtm) : r2v(numF("peTrailing") != null ? numF("peTrailing")! * ratio : null);
  patch.peForward = epsForward != null && epsForward > 0 ? r2v(newPrice / epsForward) : r2v(numF("peForward") != null ? numF("peForward")! * ratio : null);
  patch.peg = r2v(numF("peg") != null ? numF("peg")! * ratio : null);
  patch.priceSales =
    mcapLive != null && totalRevenue != null && totalRevenue > 0 ? r2v(mcapLive / totalRevenue) : r2v(clean.priceSales != null ? clean.priceSales * ratio : null);
  const revenueForward = clean.revenueForward;
  patch.evSalesForward =
    evLive != null && revenueForward != null && revenueForward > 0 ? r2v(evLive / revenueForward) : r2v(clean.evSalesForward != null ? clean.evSalesForward * ratio : null);
  patch.priceSalesForward =
    mcapLive != null && revenueForward != null && revenueForward > 0 ? r2v(mcapLive / revenueForward) : r2v(clean.priceSalesForward != null ? clean.priceSalesForward * ratio : null);
  patch.evSales = evLive != null && totalRevenue != null && totalRevenue > 0 ? r2v(evLive / totalRevenue) : r2v(clean.evSales != null ? clean.evSales * ratio : null);
  patch.evEbitda = evLive != null && ebitda != null && ebitda > 0 ? r2v(evLive / ebitda) : r2v(clean.evEbitda != null ? clean.evEbitda * ratio : null);
  patch.priceBook = r2v(numF("priceBook") != null ? numF("priceBook")! * ratio : null);
  return patch;
}
