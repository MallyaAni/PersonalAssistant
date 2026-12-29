#!/usr/bin/env python3
"""Split-adjusted point-in-time share counts for market cap (spec 2.1).

The bug this repairs: Yahoo closes are split-adjusted to the scale of
the response that served them, but SEC share counts are as filed.
Multiplying an as-filed count by a split-adjusted close understates
market cap by the split factor for every filing before the split
(SanDisk: 142.3M shares filed 2026-10-30 x $86.52 post-8:1-split
close = $12.3B, against a real ~$98.6B).

Rules (Claude spec 2.1, 2026-12-29):

- Share selection is a cascade per filing date, chained across eras:
  dei cover-page count, then balance-sheet CommonStockSharesOutstanding,
  then weighted-average basic. Within one filing and concept the
  LATEST period wins (weighted: latest end, then shortest duration) --
  never the maximum value. The old ``pts.sort()`` on (filed, val)
  tuples picked the largest count in a filing, which is usually the
  older comparative period (SNDK 146M at 2026-07-03 over 144M at
  2026-10-02; NVDA 24.477B over 24.304B; NFLX 4.222B over 4.106B).
  The cascade also fixes names whose balance-sheet tag stopped years
  ago (WMT CommonStockSharesOutstanding ends 2012, EOG 2013) while
  the dei cover count is current every quarter.
- Basis date: the filing date, except cover-page counts, whose basis
  is their as-of (end) date. A count is brought to the close series'
  scale by multiplying every split with ex-date AFTER its basis date.
  Counts in a filing are stated on the share scale current at filing
  (comparative periods and weighted averages are retroactively
  restated for splits), so a post-split filing needs no factor and a
  pre-split filing needs the full factor; both land on the same
  adjusted count and neither double-counts. A cover count as of the
  ex-date itself is already post-split (ex-date is not after basis),
  so it is not multiplied either.
- Splits come from the SAME Yahoo chart response as the closes used
  for cap (``events=split``), never a hand-typed table. The closes
  and splits are cached together: adjusted shares are on the cached
  response's scale and the cached closes are on that same scale, so
  their product is the true cap at each session even if the cache is
  a few days old. (The spliced price cache the technical analyst
  reads does NOT have this property across a split -- its pre-split
  segment keeps the old scale -- which is why cap gets its own
  closes here.)
- Stop rule: any remaining step >= 1.8x (or <= 1/1.8x) between
  consecutive filings after split adjustment means the series cannot
  be trusted as one basis. The name's value stance is "no data";
  the step is never guess-repaired. Steps whose later filing predates
  the panel window do not contaminate the panel and are ignored.

Yahoo also records some spin-off distributions as split events with
non-integer ratios (e.g. WDC 1.323 in Feb 2025). Multiplying shares
by those factors is still correct for cap: the close was divided by
the same factor, so the product recovers the pre-distribution cap.
The adjusted count is then a cap-scale count, not a literal share
count, for points before such an event.
"""
import datetime
import json
import os
import urllib.request
from dataclasses import dataclass, field

STEP_THRESHOLD = 1.8

# (taxonomy, concept, kind) in cascade priority order.
SHARE_CASCADE = (
    ("dei", "EntityCommonStockSharesOutstanding", "cover"),
    ("us-gaap", "CommonStockSharesOutstanding", "instant"),
    ("ifrs-full", "CommonStockSharesOutstanding", "instant"),
    ("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic", "weighted"),
    ("ifrs-full", "WeightedAverageShares", "weighted"),
)

YAHOO_HOSTS = ("query2.finance.yahoo.com", "query1.finance.yahoo.com")
# Daily closes+splits from 2000: covers every split that can fall
# after a share-count basis still carried into the panel.
YAHOO_PERIOD1 = 946684800  # 2000-01-01 UTC
CACHE_CLOSE_FROM = datetime.date(2020, 1, 1)


@dataclass(frozen=True)
class SplitEvent:
    ex_date: datetime.date
    numerator: float
    denominator: float

    @property
    def ratio(self):
        return self.numerator / self.denominator


@dataclass(frozen=True)
class SharePoint:
    filed: datetime.date
    end: datetime.date
    start: datetime.date  # None for instant/cover counts
    val: float
    kind: str  # "cover" | "instant" | "weighted"
    concept: str
    basis: datetime.date
    factor: float
    adjusted: float


@dataclass
class ShareSeries:
    points: list = field(default_factory=list)  # [SharePoint], by filed
    steps: list = field(default_factory=list)  # [(prev, point, ratio)]
    no_data_reason: str = None


def adjust_shares(val, basis, splits):
    """Bring an as-filed count to the close series' scale: multiply by
    every split whose ex-date is strictly after the basis date."""
    factor = 1.0
    for sp in splits:
        if sp.ex_date > basis:
            factor *= sp.ratio
    return val * factor, factor


def select_share_points(facts, periodic_forms):
    """One raw point per filing date: highest-priority cascade concept
    present in that filing, latest period within it.

    Returns [(filed, end, start, val, kind, concept)] sorted by filed.
    """
    by_filed = {}
    for rank, (tax, concept, kind) in enumerate(SHARE_CASCADE):
        node = facts.get(tax, {}).get(concept, {})
        for unit, entries in node.get("units", {}).items():
            if unit != "shares":
                continue
            for e in entries:
                if e.get("form") not in periodic_forms:
                    continue
                try:
                    filed = datetime.date.fromisoformat(e["filed"])
                    end = datetime.date.fromisoformat(e["end"])
                    val = float(e["val"])
                    start = (datetime.date.fromisoformat(e["start"])
                             if e.get("start") else None)
                except Exception:
                    continue
                if val <= 0:
                    continue
                if kind == "weighted" and start is None:
                    continue
                duration = (end - start).days if start else 0
                # Lower is better: cascade rank, latest end, then for
                # weighted counts the shortest duration at that end
                # (quarter, not year-to-date), then largest value as
                # a same-period tiebreak only.
                key = (rank, -end.toordinal(),
                       duration if kind == "weighted" else 0, -val)
                if filed not in by_filed or key < by_filed[filed][0]:
                    by_filed[filed] = (key, (filed, end, start, val,
                                             kind, concept))
    return [by_filed[d][1] for d in sorted(by_filed)]


def point_in_time_shares(facts, splits, periodic_forms, window_start=None):
    """Adjusted share series + stop-rule verdict.

    ``window_start`` (a date) scopes the step check to steps whose
    later filing falls in the window; the carried-in point before the
    window still anchors the first in-window step.
    """
    series = ShareSeries()
    for filed, end, start, val, kind, concept in select_share_points(
            facts, periodic_forms):
        basis = end if kind == "cover" else filed
        adjusted, factor = adjust_shares(val, basis, splits)
        series.points.append(SharePoint(
            filed=filed, end=end, start=start, val=val, kind=kind,
            concept=concept, basis=basis, factor=factor,
            adjusted=adjusted))
    for prev, point in zip(series.points, series.points[1:]):
        if window_start is not None and point.filed < window_start:
            continue
        ratio = point.adjusted / prev.adjusted
        if ratio >= STEP_THRESHOLD or ratio <= 1.0 / STEP_THRESHOLD:
            series.steps.append((prev, point, ratio))
    if series.steps:
        prev, point, ratio = series.steps[0]
        series.no_data_reason = (
            f"share-count step {ratio:.2f}x between filings "
            f"{prev.filed.isoformat()} ({prev.adjusted:,.0f} adjusted) "
            f"and {point.filed.isoformat()} ({point.adjusted:,.0f} "
            f"adjusted) after split adjustment; value stance is "
            f"no data, never guess-repaired")
    return series


# ---------------- Yahoo closes+splits (one response) ----------------

@dataclass
class CapPrices:
    closes: dict = field(default_factory=dict)  # date -> close
    splits: list = field(default_factory=list)  # [SplitEvent]
    fetched_at: str = None
    stale: bool = False

    @property
    def last_close_date(self):
        return max(self.closes) if self.closes else None


def parse_yahoo_chart(body):
    """(closes, splits) from one chart response. Dates are exchange-
    local (meta gmtoffset), so a split timestamped 09:30 ET on its
    ex-date lands on that date, not the UTC date."""
    result = body["chart"]["result"][0]
    offset = datetime.timezone(
        datetime.timedelta(seconds=result.get("meta", {}).get(
            "gmtoffset", -18000)))
    timestamps = result.get("timestamp", []) or []
    quote = (result.get("indicators", {}).get("quote", [{}])[0]
             .get("close", []) or [])
    closes = {}
    for ts, close in zip(timestamps, quote):
        if close is None or close <= 0:
            continue
        day = datetime.datetime.fromtimestamp(ts, offset).date()
        closes[day] = float(close)
    splits = []
    for sp in (result.get("events", {}).get("splits", {}) or {}).values():
        try:
            ex_date = datetime.datetime.fromtimestamp(
                sp["date"], offset).date()
            numerator = float(sp["numerator"])
            denominator = float(sp["denominator"])
        except Exception:
            continue
        if numerator > 0 and denominator > 0:
            splits.append(SplitEvent(ex_date, numerator, denominator))
    splits.sort(key=lambda s: s.ex_date)
    return closes, splits


def fetch_yahoo_closes_splits(ticker, period2=None):
    """Daily closes + split events for ``ticker`` in ONE response."""
    if period2 is None:
        period2 = int(datetime.datetime.now(
            datetime.timezone.utc).timestamp()) + 86400
    last_error = None
    for host in YAHOO_HOSTS:
        url = (f"https://{host}/v8/finance/chart/{ticker}"
               f"?period1={YAHOO_PERIOD1}&period2={period2}"
               f"&interval=1d&events=split")
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.load(resp)
            closes, splits = parse_yahoo_chart(body)
            if closes:
                return CapPrices(
                    closes=closes, splits=splits,
                    fetched_at=datetime.datetime.now(
                        datetime.timezone.utc).isoformat())
            last_error = ValueError(f"{ticker}: empty chart response")
        except Exception as e:  # try the mirror host, then give up
            last_error = e
    raise RuntimeError(f"{ticker}: Yahoo chart fetch failed: {last_error}")


def _cache_path(cache_dir, ticker):
    return os.path.join(cache_dir, f"{ticker}.json")


def _read_cache(cache_dir, ticker):
    try:
        with open(_cache_path(cache_dir, ticker)) as f:
            doc = json.load(f)
        closes = {datetime.date.fromisoformat(d): float(c)
                  for d, c in doc["closes"].items()}
        splits = [SplitEvent(datetime.date.fromisoformat(s["ex_date"]),
                             float(s["numerator"]),
                             float(s["denominator"]))
                  for s in doc["splits"]]
        if not closes:
            return None
        return CapPrices(closes=closes, splits=splits,
                         fetched_at=doc.get("fetched_at"))
    except Exception:
        return None


def _write_cache(cache_dir, ticker, cap_prices):
    os.makedirs(cache_dir, exist_ok=True)
    doc = {
        "ticker": ticker,
        "fetched_at": cap_prices.fetched_at,
        "source": "Yahoo chart period1=2000 interval=1d events=split; "
                  "closes and splits from the same response",
        "splits": [{"ex_date": s.ex_date.isoformat(),
                    "numerator": s.numerator,
                    "denominator": s.denominator}
                   for s in cap_prices.splits],
        "closes": {d.isoformat(): c for d, c in
                   sorted(cap_prices.closes.items())
                   if d >= CACHE_CLOSE_FROM},
    }
    path = _cache_path(cache_dir, ticker)
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f)
    os.replace(tmp, path)


def load_or_fetch_cap_prices(ticker, cache_dir, upto=None,
                             fetcher=fetch_yahoo_closes_splits):
    """Cached closes+splits, refetched when the cache does not reach
    ``upto``. On fetch failure a stale cache is used as-is (its closes
    and splits still share one scale, so caps stay correct through
    its last close); with no cache the failure propagates and the
    caller marks the name no-data rather than using raw counts."""
    cached = _read_cache(cache_dir, ticker)
    if cached is not None and (upto is None
                               or cached.last_close_date >= upto):
        return cached
    try:
        fresh = fetcher(ticker)
    except Exception:
        if cached is not None:
            cached.stale = True
            return cached
        raise
    _write_cache(cache_dir, ticker, fresh)
    # Serve the trimmed-to-cache view so in-memory and on-disk agree.
    fresh.closes = {d: c for d, c in fresh.closes.items()
                    if d >= CACHE_CLOSE_FROM}
    return fresh
