#!/usr/bin/env python3
"""Plain-language WHY for a grade change (Ani approved 2026-12-22).

Explanation/display only: this module never computes or changes a
grade. It compares the prior completed grade run's stored factor
stances/scores against the current run's and names what actually
changed, in plain language with no scores shown:

    "value turned negative"
    "value turned negative; earnings read moved to neutral"

If prior factor data was not stored, it says so rather than
guessing from today's reasons. If no factor stance flipped but the
overall score crossed the grade line, it says exactly that.

Factor keys are the daily_grades stance keys (fund/value/rot/sent,
each -1/0/+1). Ordering is by materiality in the live grade: the
value read carries the most weight, then fundamentals and the
earnings read, then price strength vs peers.
"""

FACTOR_LABELS = {
    "fund": "fundamentals",
    "value": "value",
    "rot": "price strength vs peers",
    "sent": "earnings read",
}
# Relative weight of each factor in the live grade (value 3,
# fundamentals 1, earnings read 1, price strength 0.5). Used only to
# order the explanation, never to recompute a grade.
FACTOR_WEIGHTS = {"fund": 1.0, "value": 3.0, "rot": 0.5, "sent": 1.0}
FACTOR_ORDER = ("value", "fund", "sent", "rot")

WHY_UNAVAILABLE = "why unavailable — prior factor data wasn't stored"


def _stance_word(value):
    return {-1: "negative", 0: "neutral", 1: "positive"}.get(value)


def _valid_stances(stances):
    if not isinstance(stances, dict):
        return None
    out = {}
    for key in FACTOR_LABELS:
        v = stances.get(key)
        if v not in (-1, 0, 1):
            return None
        out[key] = int(v)
    return out


def grade_change_why(prior, current):
    """Why text for prior -> current, or None when the grade did not
    change. `prior`/`current` are dicts with grade, stances, and
    optionally conviction and veto_cap. A missing/incomplete prior
    returns WHY_UNAVAILABLE instead of an invented reason."""
    if not isinstance(current, dict) or not current.get("grade"):
        return None
    if not isinstance(prior, dict) or not prior.get("grade"):
        return WHY_UNAVAILABLE
    if prior["grade"] == current["grade"]:
        return None
    prior_stances = _valid_stances(prior.get("stances"))
    current_stances = _valid_stances(current.get("stances"))
    if prior_stances is None or current_stances is None:
        return WHY_UNAVAILABLE

    changed = []
    for key in FACTOR_ORDER:
        before, after = prior_stances[key], current_stances[key]
        if before == after:
            continue
        label = FACTOR_LABELS[key]
        if after == 0:
            phrase = f"{label} moved to neutral"
        else:
            phrase = f"{label} turned {_stance_word(after)}"
        materiality = FACTOR_WEIGHTS[key] * abs(after - before)
        changed.append((materiality, phrase))
    changed.sort(key=lambda item: -item[0])
    parts = [phrase for _, phrase in changed]

    # A newly binding cap is part of the why when it is not already
    # explained by a factor turning negative.
    prior_cap, current_cap = prior.get("veto_cap"), current.get("veto_cap")
    if current_cap and current_cap != prior_cap and not any(
        "turned negative" in p for p in parts
    ):
        parts.append("a negative read capped the grade")

    if parts:
        return "; ".join(parts)

    # No factor flipped. The grade can still cross its line when the
    # overall score moves (e.g. weighted look-through reads); say
    # that plainly, without showing the score.
    prior_conv, current_conv = prior.get("conviction"), current.get("conviction")
    if isinstance(prior_conv, (int, float)) and isinstance(
        current_conv, (int, float)
    ) and prior_conv != current_conv:
        return "no single factor flipped — the overall score crossed the grade line"
    return "no single factor flipped"
