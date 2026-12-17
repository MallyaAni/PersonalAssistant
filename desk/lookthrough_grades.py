#!/usr/bin/env python3
"""Look-through grading for DRAM and SMH (Ani, 2026-12-17).

A fund has no earnings of its own, so the four analysts had nothing
to read and both funds graded C with conviction 0.0 — a no-opinion
that the risk-transfer rule misread as weakness. Ani approved
grading these two funds by what they hold instead. QQQ/SCHD/XLE are
unchanged (still C, no-opinion); scope is DRAM + SMH only.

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
  invented: no multiple, no rank.
- Every other slice (CXMT, Kioxia, TXN, cash, ...) is ungraded and
  counts as neutral at its full fund weight. The graded coverage %
  is stated in the reasons, so the drag from the ungraded slice is
  visible, never hidden by renormalising.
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
import math

# Issuer holdings, verified 2026-12-17.
# DRAM: Roundhill issuer daily holdings file as of 2026-12-17
# (company exposure = stock + total-return swaps; T-bill collateral
# excluded to avoid double-counting the swaps). SK hynix combines
# the local listing (21.66%) and SKHY ADS (0.89%).
# SMH: VanEck published holdings as of 2026-12-16 (% of net assets).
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
}

# Foreign holdings not on the board: stances from dated earnings
# evidence only. Value/rotation neutral, conviction contribution 0.
FOREIGN_STANCES = {
    "SAMSUNG": {
        "stances": {"fund": 1, "value": 0, "rot": 0, "sent": 1},
        "evidence": ("Q3 2026 (Oct 29): record revenue and operating "
                     "profit, memory record, 2027 HBM sold out"),
    },
    "SKHYNIX": {
        "stances": {"fund": 1, "value": 0, "rot": 0, "sent": 1},
        "evidence": ("Q3 2026 (Oct 28): record revenue, 80% operating "
                     "margin, demand above supply guided for years"),
    },
}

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


def lookthrough(ticker, board):
    """board: {ticker: daily_grade entry}. Returns dict with grade,
    conviction, stances (-1/0/+1), coverage, holdings table, reasons."""
    fund = FUNDS[ticker]
    total_w = sum(w for _, _, w in fund["holdings"])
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
    coverage = graded_w  # % of fund weight with a grade/stance
    ungraded = total_w - graded_w

    top = ", ".join(
        f"{t['label']} {t['weight']:.0f}%"
        + (f" ({t['grade']})" if t["grade"] not in
           ("not graded", "graded on earnings") else "")
        for t in table[:4])
    as_of = fund["as_of"]
    reasons = {
        "fund": (f"Graded by what it holds ({fund['source']}, "
                 f"{as_of}): {top}. {coverage:.0f}% of the fund is "
                 f"graded; the other {ungraded:.0f}% counts as "
                 f"neutral, not assumed good or bad."),
        "value": ("No single valuation multiple for a fund — the "
                  "value read is the weighted value stance of its "
                  "graded holdings."),
        "rot": ("Rotation read comes from its graded holdings, "
                "weighted by fund weight."),
        "sent": ("Earnings read is the weighted earnings stance of "
                 "its graded holdings"
                 + ("; Samsung and SK hynix count positive on "
                    "record Q3 2026 results (Oct 28-29)."
                    if ticker == "DRAM" else
                    "; SK hynix counts positive on record Q3 2026 "
                    "results (Oct 28).")),
    }
    return {
        "ticker": ticker, "grade": grade,
        "conviction": round(conviction, 3),
        "stances": stances, "weighted_stances":
            {k: round(v, 3) for k, v in wstance.items()},
        "votes": round(votes, 3), "coverage_pct": round(coverage, 1),
        "ungraded_pct": round(ungraded, 1),
        "holdings": table, "reasons": reasons,
        "as_of": as_of, "source": fund["source"],
    }


def apply_lookthrough(daily_grades):
    """Override DRAM in place; append SMH if absent. Returns
    {ticker: lookthrough result}. Prior grade = same look-through
    letter (method change, not a market move — see
    rule_change_crossings registry), so the transition action reads
    Hold (held) / Wait (not held) instead of a false Buy/Sell."""
    board = {e["ticker"]: e for e in daily_grades}
    results = {}
    for ticker in FUNDS:
        r = lookthrough(ticker, board)
        results[ticker] = r
        entry = board.get(ticker)
        if entry is None:
            entry = {"ticker": ticker}
            daily_grades.append(entry)
            board[ticker] = entry
        entry.update({
            "grade": r["grade"], "conviction": r["conviction"],
            "prior_grade": r["grade"],
            "action": "Hold" if ticker == "DRAM" else "Wait",
            "stances": r["stances"], "veto_cap": None,
            "reasons": r["reasons"],
            "lookthrough": {
                "as_of": r["as_of"], "source": r["source"],
                "coverage_pct": r["coverage_pct"],
                "ungraded_pct": r["ungraded_pct"],
                "holdings": r["holdings"],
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
