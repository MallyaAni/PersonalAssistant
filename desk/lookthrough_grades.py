#!/usr/bin/env python3
"""Look-through grading for fund holdings (Ani, 2026-12-17).

A fund has no earnings of its own, so the four analysts had nothing
to read and DRAM/SMH graded C with conviction 0.0 — a no-opinion
that the risk-transfer rule misread as weakness. Ani approved
grading DRAM and SMH by what they hold, then asked to add quality
long-term ETFs the same way: VOO, SCHG, QUAL, MOAT, DGRO and AVUV.
QQQ/SCHD/XLE are unchanged (still C, no-opinion).

Method (same rules as every other name, applied to the holdings):
- Holdings and weights are the issuer's published file, dated below.
  Refresh the weights here when the issuer file moves materially;
  the as-of date is shown in the plain-language reasons.
- A holding already on the board contributes its live analyst
  stances and conviction, weighted by its fund weight.
- Samsung / SK hynix are not on the board. Their fundamental and
  sentiment stances are +1 on dated earnings evidence (record
  quarters, raised outlooks — cited in FOREIGN_STANCES); value and
  rotation stay neutral and their conviction contribution is 0,
  because no board-consistent rank exists for them. Nothing is
  invented: no multiple, no rank. These hand-entered stances carry
  an as-of date and an expiry (the next quarterly print supersedes
  the evidence): past expiry the stance is flagged stale in the
  output and reasons, never silently trusted. Flagging only — the
  grade math and thresholds do not change when a stance goes stale;
  refreshing or retiring it is a human decision.
- Every other slice (CXMT, Kioxia, TXN, cash, ...) is ungraded and
  counts as neutral at its full fund weight. The graded coverage %
  is stated in the reasons, so the drag from the ungraded slice is
  visible, never hidden by renormalising. Broad funds list their
  largest holdings (plus other board holdings where the dated list
  gives them); everything not listed is grouped as one neutral
  remainder at full weight, and the reason says coverage is the
  counted graded weight from the listed holdings. Low coverage is
  labelled as a weak read; zero counted coverage is a no-opinion,
  not a judgment that the fund is weak.
- The letter comes from the same vote rule as the board
  (completed_grades.grade_stances_gen thresholds, C5-V3 weights:
  fundamental 1, sentiment 1, value 3, rotation 0.5, normalised by
  analyst_weights; soft veto). Weighted stances are fractional;
  the emitted -1/0/+1 stances are their sign past a 0.5 majority of
  fund weight, so a stance only reads bullish/bearish when most of
  the fund actually is.
- Conviction is the fund-weighted sum of board convictions
  (ungraded/foreign slices contribute 0) — conservative by
  construction, and labelled as such in the reasons.
"""
import datetime
import math

# Issuer holdings, verified 2026-12-17.
# DRAM: Roundhill issuer daily holdings file as of 2026-12-17
# (company exposure = stock + total-return swaps; T-bill collateral
# excluded to avoid double-counting the swaps). SK hynix combines
# the local listing (21.66%) and SKHY ADS (0.89%).
# SMH: VanEck published holdings as of 2026-12-16 (% of net assets).
# VOO: Vanguard holdings as of 2026-11-30 (largest 25 plus other
# board holdings from the same list; Alphabet Class C counts under
# the board GOOGL grade, same issuer).
# SCHG: Schwab Asset Management all-holdings list read 2026-12-17
# (largest holdings plus other board holdings; Class C as GOOGL).
# QUAL / DGRO: iShares holdings lists as of 2026-12-15 via
# StockAnalysis (largest 25; QUAL Class C as GOOGL).
# MOAT: VanEck published holdings as of 2026-12-16, all 54 holdings.
# AVUV: Avantis holdings list as of 2026-12-14 via StockAnalysis
# (largest 25). Unlisted remainder in broad funds is one neutral
# slice at full weight; coverage is counted graded weight only.
FUNDS = {
    "DRAM": {
        "name": "Roundhill Memory ETF",
        "as_of": "2026-12-17",
        "source": "Roundhill daily holdings file",
        "holdings": [
            # (label, board ticker or foreign key or None, weight %)
            ("Micron", "MU", 29.84),
            ("Samsung Electronics", "SAMSUNG", 24.17),
            ("SK hynix", "SKHYNIX", 22.55),
            ("CXMT", None, 5.56),
            ("Seagate", "STX", 4.41),
            ("Western Digital", "WDC", 4.18),
            ("Sandisk", "SNDK", 3.01),
            ("Kioxia", None, 2.28),
            ("Nanya Technology", None, 2.06),
            ("Winbond", None, 0.94),
            ("GigaDevice", None, 0.88),
            ("cash", None, 0.06),
        ],
    },
    "SMH": {
        "name": "VanEck Semiconductor ETF",
        "as_of": "2026-12-16",
        "source": "VanEck published holdings",
        "holdings": [
            ("Nvidia", "NVDA", 14.71),
            ("TSMC", "TSM", 9.51),
            ("Broadcom", "AVGO", 7.52),
            ("Texas Instruments", None, 6.27),
            ("AMD", "AMD", 5.82),
            ("Micron", "MU", 5.21),
            ("Analog Devices", None, 4.88),
            ("KLA", "KLAC", 4.62),
            ("ASML", "ASML", 4.62),
            ("Qualcomm", None, 4.48),
            ("SK hynix", "SKHYNIX", 4.31),
            ("Applied Materials", "AMAT", 3.90),
            ("Marvell", None, 3.79),
            ("Lam Research", "LRCX", 3.51),
            ("Intel", None, 3.03),
            ("Synopsys", "SNPS", 2.60),
            ("Cadence", "CDNS", 2.51),
            ("Monolithic Power", None, 1.72),
            ("NXP", None, 1.52),
            ("STMicroelectronics", None, 1.05),
            ("Teradyne", None, 1.05),
            ("Arm", "ARM", 0.94),
            ("Astera Labs", None, 0.92),
            ("Microchip", None, 0.84),
            ("onsemi", None, 0.56),
            ("cash", None, 0.10),
        ],
    },
    "VOO": {
        "name": "Vanguard S&P 500 ETF",
        "as_of": "2026-11-30",
        "source": "Vanguard holdings list",
        "listed_scope": "largest 25 holdings plus other board holdings",
        "holdings": [
            ("Apple", "AAPL", 8.15), ("Nvidia", "NVDA", 5.83),
            ("Microsoft", "MSFT", 5.71), ("Amazon", "AMZN", 4.01),
            ("Alphabet Class A", "GOOGL", 2.74),
            ("Broadcom", "AVGO", 2.43), ("Meta Platforms", "META", 2.20),
            ("Alphabet Class C", "GOOGL", 2.19), ("Tesla", None, 1.84),
            ("Eli Lilly", "LLY", 1.76), ("Berkshire Hathaway", None, 1.69),
            ("JPMorgan Chase", "JPM", 1.35), ("Micron", "MU", 1.23),
            ("Visa", None, 1.13), ("AMD", "AMD", 1.10),
            ("Exxon Mobil", "XOM", 1.05), ("Johnson & Johnson", "JNJ", 1.03),
            ("Walmart", "WMT", 0.91), ("Mastercard", None, 0.85),
            ("AbbVie", None, 0.81), ("Costco", "COST", 0.76),
            ("Chevron", "CVX", 0.66), ("Procter & Gamble", "PG", 0.63),
            ("Cisco", None, 0.61), ("Palantir", "PLTR", 0.61),
            ("Coca-Cola", "KO", 0.59), ("Home Depot", "HD", 0.56),
            ("GE Aerospace", "GE", 0.54), ("UnitedHealth", "UNH", 0.50),
            ("Applied Materials", "AMAT", 0.42), ("Caterpillar", "CAT", 0.42),
            ("Netflix", "NFLX", 0.40), ("Lam Research", "LRCX", 0.39),
            ("Linde", "LIN", 0.39), ("Oracle", "ORCL", 0.34),
            ("Arista Networks", "ANET", 0.30), ("KLA", "KLAC", 0.30),
            ("NextEra Energy", "NEE", 0.28), ("ConocoPhillips", "COP", 0.26),
            ("Eaton", "ETN", 0.20), ("Seagate", "STX", 0.20),
            ("Western Digital", "WDC", 0.18), ("Sandisk", "SNDK", 0.17),
            ("Cadence", "CDNS", 0.13), ("EOG Resources", "EOG", 0.13),
            ("Synopsys", "SNPS", 0.13), ("SLB", "SLB", 0.12),
            ("Coherent", "COHR", 0.07),
        ],
    },
    "SCHG": {
        "name": "Schwab U.S. Large-Cap Growth ETF",
        "as_of": "2026-12-17",
        "source": "Schwab Asset Management all-holdings list",
        "listed_scope": "largest holdings plus other board holdings",
        "holdings": [
            ("Apple", "AAPL", 12.47), ("Microsoft", "MSFT", 8.20),
            ("Nvidia", "NVDA", 7.81), ("Amazon", "AMZN", 6.43),
            ("Broadcom", "AVGO", 4.90), ("Meta Platforms", "META", 4.53),
            ("Alphabet Class A", "GOOGL", 4.08),
            ("Alphabet Class C", "GOOGL", 3.26), ("Eli Lilly", "LLY", 3.23),
            ("Tesla", None, 3.11), ("Micron", "MU", 2.75),
            ("AMD", "AMD", 2.25), ("Visa", None, 2.17),
            ("Mastercard", None, 1.58), ("Costco", "COST", 1.36),
            ("Palantir", "PLTR", 1.28), ("Palo Alto Networks", None, 1.13),
            ("GE Aerospace", "GE", 1.01), ("UnitedHealth", "UNH", 0.92),
            ("Thermo Fisher", None, 0.78), ("Caterpillar", "CAT", 0.76),
            ("Applied Materials", "AMAT", 0.73), ("CrowdStrike", None, 0.73),
            ("Linde", "LIN", 0.68), ("Walt Disney", None, 0.66),
            ("Arista Networks", "ANET", 0.65), ("GE Vernova", None, 0.62),
            ("KLA", "KLAC", 0.56), ("Seagate", "STX", 0.39),
            ("Western Digital", "WDC", 0.38), ("Eaton", "ETN", 0.37),
            ("Sandisk", "SNDK", 0.33), ("Synopsys", "SNPS", 0.26),
            ("Cadence", "CDNS", 0.26), ("Coherent", "COHR", 0.15),
        ],
    },
    "QUAL": {
        "name": "iShares MSCI USA Quality Factor ETF",
        "as_of": "2026-12-15",
        "source": "iShares holdings list via StockAnalysis",
        "listed_scope": "largest 25 holdings",
        "holdings": [
            ("Apple", "AAPL", 6.65), ("Microsoft", "MSFT", 5.94),
            ("Nvidia", "NVDA", 5.65), ("Meta Platforms", "META", 4.37),
            ("Eli Lilly", "LLY", 4.36), ("TJX", None, 3.85),
            ("Visa", None, 3.53), ("Johnson & Johnson", "JNJ", 2.48),
            ("Mastercard", None, 2.48), ("Palantir", "PLTR", 2.44),
            ("Alphabet Class A", "GOOGL", 2.12),
            ("Berkshire Hathaway", None, 2.07), ("Lam Research", "LRCX", 1.95),
            ("KLA", "KLAC", 1.73), ("Alphabet Class C", "GOOGL", 1.68),
            ("Applied Materials", "AMAT", 1.67), ("Exxon Mobil", "XOM", 1.57),
            ("Costco", "COST", 1.44), ("ADP", None, 1.44),
            ("Caterpillar", "CAT", 1.42), ("Ross Stores", None, 1.39),
            ("Gilead", None, 1.37), ("Arista Networks", "ANET", 1.37),
            ("Walmart", "WMT", 1.30), ("Procter & Gamble", "PG", 1.19),
        ],
    },
    "MOAT": {
        "name": "VanEck Morningstar Wide Moat ETF",
        "as_of": "2026-12-16",
        "source": "VanEck published holdings",
        "holdings": [
            ("Tyler Technologies", None, 3.03), ("Broadridge", None, 2.97),
            ("Danaher", None, 2.96), ("Clorox", None, 2.90),
            ("GE HealthCare", None, 2.89), ("Meta Platforms", "META", 2.82),
            ("Estee Lauder", None, 2.81), ("Zimmer Biomet", None, 2.81),
            ("Tractor Supply", None, 2.66), ("Brown-Forman", None, 2.59),
            ("Constellation Brands", None, 2.57), ("Mondelez", None, 2.54),
            ("Copart", None, 2.54), ("Huntington Ingalls", None, 2.53),
            ("Zoetis", None, 2.47), ("Otis", None, 2.43),
            ("Broadcom", "AVGO", 2.40), ("Hershey", None, 2.39),
            ("McCormick", None, 2.35), ("Microsoft", "MSFT", 2.33),
            ("Charles Schwab", None, 2.28), ("Nike", None, 2.07),
            ("Veeva", None, 1.92), ("LPL Financial", None, 1.85),
            ("Airbnb", None, 1.64), ("Motorola Solutions", None, 1.61),
            ("Fair Isaac", None, 1.57), ("Walt Disney", None, 1.54),
            ("Synopsys", "SNPS", 1.48), ("Chipotle", None, 1.46),
            ("Monolithic Power", None, 1.46), ("NXP", None, 1.43),
            ("Lockheed Martin", None, 1.42), ("Jack Henry", None, 1.42),
            ("Entegris", None, 1.41), ("Nvidia", "NVDA", 1.40),
            ("Domino's Pizza", None, 1.39), ("TransDigm", None, 1.37),
            ("Texas Instruments", None, 1.36), ("Lowe's", None, 1.36),
            ("Masco", None, 1.35), ("Rollins", None, 1.30),
            ("Autodesk", None, 1.28), ("AutoZone", None, 1.27),
            ("Amazon", "AMZN", 1.25), ("Guidewire", None, 1.24),
            ("Amphenol", None, 1.24), ("Northrop Grumman", None, 1.21),
            ("PepsiCo", None, 1.17), ("Bristol-Myers Squibb", None, 1.16),
            ("MercadoLibre", None, 1.06), ("Alphabet", "GOOGL", 1.01),
            ("Applied Materials", "AMAT", 0.86), ("cash", None, 0.08),
            ("other/cash", None, 0.09),
        ],
    },
    "DGRO": {
        "name": "iShares Core Dividend Growth ETF",
        "as_of": "2026-12-15",
        "source": "iShares holdings list via StockAnalysis",
        "listed_scope": "largest 25 holdings",
        "holdings": [
            ("AbbVie", None, 3.11), ("Apple", "AAPL", 3.10),
            ("Exxon Mobil", "XOM", 2.79), ("Johnson & Johnson", "JNJ", 2.79),
            ("Procter & Gamble", "PG", 2.76), ("Broadcom", "AVGO", 2.76),
            ("Microsoft", "MSFT", 2.64), ("JPMorgan Chase", "JPM", 2.45),
            ("Home Depot", "HD", 2.22), ("Philip Morris", None, 2.10),
            ("Coca-Cola", "KO", 2.04), ("PepsiCo", None, 1.87),
            ("Merck", None, 1.76), ("IBM", None, 1.67),
            ("Cisco", None, 1.67), ("UnitedHealth", "UNH", 1.64),
            ("Eli Lilly", "LLY", 1.50), ("McDonald's", None, 1.35),
            ("Amgen", None, 1.34), ("Bank of America", None, 1.19),
            ("Visa", None, 1.18), ("NextEra Energy", "NEE", 1.14),
            ("Wells Fargo", None, 1.14), ("Walmart", "WMT", 1.13),
            ("Accenture", None, 1.13),
        ],
    },
    "AVUV": {
        "name": "Avantis U.S. Small Cap Value ETF",
        "as_of": "2026-12-14",
        "source": "Avantis holdings list via StockAnalysis",
        "listed_scope": "largest 25 holdings",
        "holdings": [
            ("GATX", None, 1.12), ("Matson", None, 1.01),
            ("Lyft", None, 0.94), ("Abercrombie & Fitch", None, 0.91),
            ("Tutor Perini", None, 0.84), ("Rush Enterprises", None, 0.78),
            ("United Natural Foods", None, 0.73), ("Ingredion", None, 0.72),
            ("Crocs", None, 0.71), ("SkyWest", None, 0.69),
            ("Cabot", None, 0.68), ("Macy's", None, 0.65),
            ("Lear", None, 0.64), ("Selective Insurance", None, 0.63),
            ("Signet Jewelers", None, 0.63), ("PVH", None, 0.62),
            ("Trex", None, 0.62), ("Eagle Materials", None, 0.61),
            ("SM Energy", None, 0.61), ("International Seaways", None, 0.61),
            ("PriceSmart", None, 0.59), ("CNX Resources", None, 0.58),
            ("Telephone and Data Systems", None, 0.58),
            ("Essent", None, 0.58), ("DXC Technology", None, 0.55),
        ],
    },
}


# Foreign holdings not on the board: stances from dated earnings
# evidence only. Value/rotation neutral, conviction contribution 0.
# Hand-entered, so each stance carries as_of (the earnings date the
# evidence is from) and expires (review-by: the next quarterly
# prints, due late Jan 2027, supersede Q3 evidence). Past expiry
# the stance is flagged stale in the output — see
# foreign_stance_status — instead of being silently trusted.
FOREIGN_STANCES = {
    "SAMSUNG": {
        "stances": {"fund": 1, "value": 0, "rot": 0, "sent": 1},
        "as_of": "2026-10-29",
        "expires": "2027-01-31",
        "evidence": ("Q3 2026 (Oct 29): record revenue and operating "
                     "profit, memory record, 2027 HBM sold out"),
    },
    "SKHYNIX": {
        "stances": {"fund": 1, "value": 0, "rot": 0, "sent": 1},
        "as_of": "2026-10-28",
        "expires": "2027-01-31",
        "evidence": ("Q3 2026 (Oct 28): record revenue, 80% operating "
                     "margin, demand above supply guided for years"),
    },
}


def foreign_stance_status(key, today=None):
    """Staleness of one hand-entered foreign stance. `today` is a
    datetime.date (default: today); injectable for tests. A stance
    is stale once today is past its expiry date."""
    spec = FOREIGN_STANCES[key]
    if today is None:
        today = datetime.date.today()
    as_of = datetime.date.fromisoformat(spec["as_of"])
    expires = datetime.date.fromisoformat(spec["expires"])
    return {"key": key, "as_of": spec["as_of"],
            "expires": spec["expires"],
            "age_days": (today - as_of).days,
            "stale": today > expires}

# C5-V3 analyst weights, normalised exactly as
# completed_grades.analyst_weights does (equal-weight sum 4.5 over
# fundamental/technical/sentiment/value/rotation, technical 0).
_RAW_W = {"fund": 1.0, "sent": 1.0, "value": 3.0, "rot": 0.5}
_SCALE = 4.5 / 5.5
WEIGHTS = {k: v * _SCALE for k, v in _RAW_W.items()}


def _letter(votes, sent_bullish, n_bearish):
    """completed_grades.grade_stances_gen thresholds + soft veto."""
    grade = "C"
    if votes >= 0.5:
        grade = "B"
    if votes >= 2 or (sent_bullish and votes >= 1):
        grade = "A"
    if sent_bullish and votes >= 2:
        grade = "A+"
    order = {"C": 0, "B": 1, "A": 2, "A+": 3}
    if n_bearish == 1 and order[grade] > order["A"]:
        grade = "A"
    if n_bearish >= 2 and order[grade] > order["B"]:
        grade = "B"
    return grade


def lookthrough(ticker, board, today=None):
    """board: {ticker: daily_grade entry}. Returns dict with grade,
    conviction, stances (-1/0/+1), coverage, holdings table, reasons,
    and the staleness status of any hand-entered foreign stances the
    grade relies on (foreign_stances / stale_foreign_stances /
    staleness_warning). `today` (datetime.date) is injectable for
    tests; staleness flags only, it never changes the grade math."""
    fund = FUNDS[ticker]
    listed_w = sum(w for _, _, w in fund["holdings"])
    total_w = max(100.0, listed_w)
    wstance = {"fund": 0.0, "value": 0.0, "rot": 0.0, "sent": 0.0}
    conviction = 0.0
    graded_w = 0.0
    table = []
    for label, key, w in fund["holdings"]:
        frac = w / 100.0
        if key in board:
            e = board[key]
            st, conv, g = e["stances"], float(e["conviction"]), e["grade"]
            graded_w += w
        elif key in FOREIGN_STANCES:
            st = FOREIGN_STANCES[key]["stances"]
            conv, g = 0.0, "graded on earnings"
            graded_w += w
        else:
            st, conv, g = None, 0.0, "not graded"
        if st is not None:
            for k in wstance:
                wstance[k] += frac * st[k]
        conviction += frac * conv
        table.append({"label": label, "key": key, "weight": w,
                      "grade": g, "conviction": conv})
    votes = sum(WEIGHTS[k] * wstance[k] for k in WEIGHTS)
    # Emitted stance: bullish/bearish only when a majority of fund
    # weight is. The vote itself uses the fractional stances.
    stances = {k: (1 if v >= 0.5 else -1 if v <= -0.5 else 0)
               for k, v in wstance.items()}
    n_bearish = sum(1 for k in ("fund", "sent", "value")
                    if stances[k] == -1)
    grade = _letter(votes, wstance["sent"] >= 0.5, n_bearish)
    coverage = graded_w  # counted % of fund weight with a grade/stance
    ungraded = total_w - graded_w
    remainder = total_w - listed_w
    if remainder > 0.5:
        table.append({"label": "all other holdings", "key": None,
                      "weight": round(remainder, 2),
                      "grade": "not graded", "conviction": 0.0})

    top = ", ".join(
        f"{t['label']} {t['weight']:.0f}%"
        + (f" ({t['grade']})" if t["grade"] not in
           ("not graded", "graded on earnings") else "")
        for t in table[:4])
    as_of = fund["as_of"]
    scope = fund.get("listed_scope")
    if scope:
        fund_reason = (
            f"Graded by what it holds ({fund['source']}, {as_of}; "
            f"{scope}): {top}. {coverage:.0f}% of the fund is counted "
            f"as graded from the listed holdings; the other "
            f"{ungraded:.0f}% counts as neutral at full weight, "
            f"including smaller holdings not listed separately, not "
            f"assumed good or bad and not renormalised.")
    else:
        fund_reason = (
            f"Graded by what it holds ({fund['source']}, {as_of}): "
            f"{top}. {coverage:.0f}% of the fund is graded; the other "
            f"{ungraded:.0f}% counts as neutral, not assumed good or bad.")
    if coverage <= 0:
        fund_reason += (" None of the listed largest holdings is graded, "
                        "so this C is a no-opinion, not a judgment that "
                        "the fund is weak.")
    elif coverage < 20:
        fund_reason += (" Coverage is low, so this grade is only a weak "
                        "read on the fund, not a full judgment.")
    # Hand-entered foreign stances this fund relies on, with their
    # expiry status. Stale ones are named in a warning carried in
    # the result and appended to the reasons — flagged, not trusted
    # silently, and not dropped from the math either (that would be
    # a grade-rule change; refreshing the stance is a human call).
    foreign_status = []
    seen_foreign = set()
    for label, key, _w in fund["holdings"]:
        if key in FOREIGN_STANCES and key not in seen_foreign:
            seen_foreign.add(key)
            foreign_status.append(
                {"label": label, **foreign_stance_status(key, today)})
    stale_foreign = [s for s in foreign_status if s["stale"]]
    staleness_warning = None
    if stale_foreign:
        named = "; ".join(
            f"{s['label']} positive stance is stale (earnings "
            f"evidence as of {s['as_of']}, expired {s['expires']})"
            for s in stale_foreign)
        staleness_warning = (
            f"Warning: {named}. The grade still uses it until the "
            f"stance is refreshed — do not read it as current "
            f"evidence.")
    foreign_keys = {key for _, key, _ in fund["holdings"]}
    if {"SAMSUNG", "SKHYNIX"} <= foreign_keys:
        sent_extra = ("; Samsung and SK hynix count positive on "
                      "record Q3 2026 results (Oct 28-29).")
    elif "SKHYNIX" in foreign_keys:
        sent_extra = ("; SK hynix counts positive on record Q3 2026 "
                      "results (Oct 28).")
    else:
        sent_extra = "."
    if coverage <= 0:
        reasons = {
            "fund": fund_reason,
            "value": ("No single valuation multiple for a fund, and none "
                      "of its listed largest holdings is graded, so there "
                      "is no value read."),
            "rot": ("No graded holdings in the listed largest holdings, "
                    "so there is no rotation read."),
            "sent": ("No graded holdings in the listed largest holdings, "
                     "so there is no earnings read."),
        }
    else:
        reasons = {
            "fund": fund_reason,
            "value": ("No single valuation multiple for a fund — the "
                      "value read is the weighted value stance of its "
                      "graded holdings."),
            "rot": ("Rotation read comes from its graded holdings, "
                    "weighted by fund weight."),
            "sent": ("Earnings read is the weighted earnings stance of "
                     "its graded holdings" + sent_extra),
        }
    if staleness_warning:
        reasons["fund"] += " " + staleness_warning
        reasons["sent"] += " " + staleness_warning
    return {
        "ticker": ticker, "grade": grade,
        "conviction": round(conviction, 3),
        "stances": stances, "weighted_stances":
            {k: round(v, 3) for k, v in wstance.items()},
        "votes": round(votes, 3), "coverage_pct": round(coverage, 1),
        "ungraded_pct": round(ungraded, 1),
        "holdings": table, "reasons": reasons,
        "as_of": as_of, "source": fund["source"],
        "foreign_stances": foreign_status,
        "stale_foreign_stances": [s["key"] for s in stale_foreign],
        "staleness_warning": staleness_warning,
    }


def transition_action(prior_grade, grade):
    """The same grade-to-action rule as every other daily row
    (completed_grades._transition_action, mirrored in
    extra_name_grades): into A/A+ = Buy, staying A/A+ = Hold,
    leaving A/A+ = Sell, below A both sessions = Wait. An unknown
    prior is not permission: Wait, never a hard-coded Hold."""
    if prior_grade not in ("A+", "A", "B", "C"):
        return "Wait"
    prev_a = prior_grade in ("A", "A+")
    now_a = grade in ("A", "A+")
    if now_a and not prev_a:
        return "Buy"
    if now_a and prev_a:
        return "Hold"
    if prev_a and not now_a:
        return "Sell"
    return "Wait"


def prior_lookthrough_grades(prev_doc):
    """{ticker: grade} of the prior session's LOOK-THROUGH letters
    from a previous grades doc (its daily_grades rows carrying a
    lookthrough block). The live caller (build_grades_snapshot.py,
    outside this repo) must pass this as prior_grades so a
    downgrade displays and actions as one; rows without a
    lookthrough block are a different method's letter and are
    never borrowed."""
    out = {}
    for e in (prev_doc or {}).get("daily_grades", []):
        if e.get("lookthrough") and e.get("grade") in ("A+", "A", "B", "C"):
            out[e["ticker"]] = e["grade"]
    return out


def apply_lookthrough(daily_grades, prior_grades=None, today=None):
    """Override DRAM in place; append other funds if absent. Returns
    {ticker: lookthrough result}.

    prior_grades: {ticker: grade} of the prior session's
    LOOK-THROUGH grades — the caller must pass the previous
    session's letters (prior_lookthrough_grades(prev_doc)). When
    supplied, prior_grade shows that real prior letter, so a
    downgrade (A+ -> C) displays as one, and the action follows
    the same transition rule as other rows (A+ -> C = Sell, never
    a hard-coded Hold). When not supplied, prior_grade is None —
    unknown, never the current letter copied over (that hid every
    downgrade), never the panel prior already on the entry (a
    different method's letter — DRAM's panel grade is the
    no-opinion C look-through replaced) — and the action is Wait."""
    board = {e["ticker"]: e for e in daily_grades}
    results = {}
    for ticker in FUNDS:
        r = lookthrough(ticker, board, today=today)
        results[ticker] = r
        entry = board.get(ticker)
        if entry is None:
            entry = {"ticker": ticker}
            daily_grades.append(entry)
            board[ticker] = entry
        prior = (prior_grades or {}).get(ticker)
        if prior not in ("A+", "A", "B", "C"):
            prior = None
        entry.update({
            "grade": r["grade"], "conviction": r["conviction"],
            "prior_grade": prior,
            # No factor-level why is computed for look-through rows;
            # the prior/current letters themselves carry the move.
            "grade_change_why": None,
            "action": transition_action(prior, r["grade"]),
            "stances": r["stances"], "veto_cap": None,
            "reasons": r["reasons"],
            "lookthrough": {
                "as_of": r["as_of"], "source": r["source"],
                "coverage_pct": r["coverage_pct"],
                "ungraded_pct": r["ungraded_pct"],
                "listed_scope": FUNDS[ticker].get("listed_scope"),
                "holdings": r["holdings"],
                "foreign_stances": r["foreign_stances"],
                "stale_foreign_stances": r["stale_foreign_stances"],
                "staleness_warning": r["staleness_warning"],
            },
        })
    return results


if __name__ == "__main__":
    import json, os
    base = os.path.dirname(os.path.abspath(__file__))
    g = json.load(open(os.path.join(
        base, "h3-paper-trading", "grades.json")))
    board = {e["ticker"]: e for e in g["daily_grades"]}
    for t in FUNDS:
        r = lookthrough(t, board)
        print(t, r["grade"], r["conviction"], r["stances"],
              "votes", r["votes"], "coverage", r["coverage_pct"])
        for h in r["holdings"]:
            print("  ", h["label"], h["weight"], h["grade"])
