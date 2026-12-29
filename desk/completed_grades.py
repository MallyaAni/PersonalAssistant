#!/usr/bin/env python3
"""
Completed-grades computation — test #47 (adopted 2026-11-10).

The completed grading system of tests #41/#46, factored out of
deepseek-reader-swap-2026-11-10.py so the live snapshot builder
(h3-paper-trading/build_grades_snapshot.py), the chart actions/markers
builder (build_completed_actions.py) and the C5-V3 forward paper track
(c5v3-paper-trading/) all compute grades through ONE code path — the #46
machinery reused, not re-derived:

  - Analyst score panels (fundamental / technical / value / rotation) come
    from h3_paper_update.build_panels (LAST_ANALYST_PANELS). Per-analyst
    convictions are recomputed with the harness's own
    conviction_from_ranks(percentile_rank(score)) — exactly the inputs of
    the harness's opinion() — and the recomputed stances are checked
    against the stored stances (persist(stances_from_ranks(ranks))).
  - The sentiment analyst: EDGAR release tone scored by DeepSeek
    (tone_layer_deepseek/), aligned point-in-time by the vendored repo
    backend.market.language.tone_features, blended by the vendored
    backend.market.baselines.rank_blend over (tone_guidance, tone_demand,
    tone_guidance_change, tone_pricing) where has_tone — repo
    desk/sentiment.py verbatim, as in #41/#46. tone_expiry HARD is NOT
    applied (as in #41/#46 — a recorded deviation carried into live use).
  - Grading: grade_stances_gen copied verbatim from #46 (repo
    desk/grading.py grade_stances generalised over the analyst subset);
    analyst_weights verbatim from the repo grading code.
  - Variants: CTRL (no sentiment, H2 weights, HARD veto f/t/v — must
    reproduce build_panels' own grades exactly; callers hard-stop
    otherwise), C5-EQ (5 analysts, equal weights, SOFT veto f/t/s/v),
    C5-V3 (PRIMARY for the live snapshot since the 2026-11-10 basis fix:
    value-analyst weight 3 — the repo's installed ANALYST_WEIGHTS and
    test #46's best variant, +306.0% gate PASS — SOFT veto f/t/s/v),
    REC (record configuration: no value analyst, no veto).
    SOFT veto (adopted 2026-12-09 by Ani's direction, tests #92/#93):
    ONE bearish analyst among the veto set caps the grade at A, TWO OR
    MORE cap it at B. The hard veto (any one bearish caps at B) applied
    to all variants before 2026-12-09; CTRL keeps it so the control
    check still reproduces build_panels.
    TECHNICAL ANALYST REMOVED from C5-V3 (adopted 2026-12-10 by Ani's
    direction, test #101 overruling its own do-not-adopt verdict: the
    live system must be accurate): stance neutralised, conviction
    zeroed, weight 0.0, leaves the veto set; soft veto over
    (fundamental, sentiment, value). Every other weight/threshold is
    identical (value 3, rotation 0.5). The both_bullish A-path closes
    as a consequence — it was a technical-analyst contribution. C5-EQ
    keeps all five analysts (diagnostic variant, not the live grade);
    CTRL is untouched so the control check still reproduces
    build_panels. The portfolio-selection layer of #101 (top-10 by
    conviction, Builders excluded) is NOT adopted — it stays on the
    forward paper track only.
"""
import datetime
import json
import os
import sys

import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FILES + "/repo_port")
sys.path.insert(0, FILES + "/h3-paper-trading")

from backend.market import language  # noqa: E402  (vendored repo modules)
from backend.market import baselines as market_baselines  # noqa: E402
from backend.market.panel import Panel as PanelShim  # noqa: E402
import h3_paper_update as h  # noqa: E402

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")
TONE_DIR = f"{FILES}/tone_layer_deepseek"
HISTORY_PATH = f"{FILES}/grades_completed_history_deepseek.json"
MODEL_TAG = "deepseek-v4.1-flash-1017 (DeepSeek via vLLM, DGX Spark)"


def letter(g):
    return GRADES[3 - int(g)]


# ---------------- tone layer ------------------------------------------------

def load_tone_records(universe, tone_dir=TONE_DIR):
    """Load the DeepSeek-scored tone layer exactly as #46's loader did.
    Returns (records_by_ticker, coverage). Missing per-ticker files are
    legitimately empty (QQQ/SCHD/XLE have no CIK)."""
    records_by_ticker = {}
    coverage = {}
    for t in universe:
        recs = []
        try:
            doc = json.load(open(f"{tone_dir}/{t}.json"))
            raw = doc["records"]
        except FileNotFoundError:
            raw = []
        for r in raw:
            recs.append(language.ToneRecord(
                accession=r["accession"],
                reaction_date=datetime.date.fromisoformat(r["reaction_date"]),
                guidance=float(r["guidance"]), demand=float(r["demand"]),
                pricing=float(r["pricing"]), capex=float(r["capex"]),
                supply_constrained=float(r["supply_constrained"]),
                summary=r.get("summary", ""), model=MODEL_TAG,
                prompt_version="release_tone/3",
                truncated=bool(r.get("truncated", False)),
                quarter_end=(datetime.date.fromisoformat(r["quarter_end"])
                             if r.get("quarter_end") else None),
                revenue_usd_m=r.get("revenue_usd_m"),
                eps_usd=r.get("eps_usd"),
                net_income_usd_m=r.get("net_income_usd_m"),
                gross_margin_pct=r.get("gross_margin_pct")))
        records_by_ticker[t] = tuple(sorted(recs, key=lambda r: r.reaction_date))
        coverage[t] = len(recs)
    return records_by_ticker, coverage


def sentiment_panels(cal, universe, records_by_ticker):
    """Repo desk/sentiment.py verbatim (as in #41/#46): tone_features ->
    rank_blend over the four scored legs -> harness opinion().
    Returns (SENT_SCORE, S_ST, S_CV)."""
    panel = PanelShim(dates=np.asarray(cal.values), tickers=list(universe))
    tone = language.tone_features(panel, records_by_ticker)  # (T, N, 11)
    fn = language.FEATURE_NAMES
    has_tone = tone[:, :, fn.index("has_tone")] > 0
    scored = ("tone_guidance", "tone_demand", "tone_guidance_change",
              "tone_pricing")
    legs = [np.where(has_tone, tone[:, :, fn.index(n)].astype(float), np.nan)
            for n in scored]
    sent_score = market_baselines.rank_blend(*legs)
    s_st, s_cv = h.opinion(sent_score)
    return sent_score, s_st, s_cv


# ---------------- grading (verbatim from #46 / repo grading.py) -----------

def analyst_weights(weights, names):
    equal = {n: 0.5 if n == "rotation" else 1.0 for n in names}
    if not weights:
        return equal
    raw = {n: float(weights.get(n, equal[n])) for n in names}
    scale = sum(equal.values()) / max(sum(raw.values()), 1e-12)
    return {n: w * scale for n, w in raw.items()}


def grade_stances_gen(stances, convs, weights, veto, veto_names,
                      veto_mode="hard"):
    """Repo grade_stances, generalised over the analyst subset (verbatim
    from test #46's script), plus the veto mode adopted 2026-12-09 by
    Ani's direction (tests #92/#93): "hard" (default, the original —
    any single bearish analyst among veto_names caps the grade at B)
    or "soft" (ONE bearish analyst caps the grade at A; TWO OR MORE
    cap it at B). CTRL always runs hard so it still reproduces
    build_panels' own grades exactly."""
    w = analyst_weights(weights, tuple(stances))
    shape = next(iter(stances.values())).shape
    votes = np.zeros(shape)
    for name, st in stances.items():
        votes = votes + w[name] * st
    grades = np.zeros(shape, dtype=int)
    s = stances.get("sentiment")
    release_bullish = (s == 1) if s is not None else np.zeros(shape, dtype=bool)
    both_bullish = (stances["fundamental"] == 1) & (stances["technical"] == 1)
    grades[votes >= 0.5] = ORD["B"]
    a_grade = (votes >= 2) | (release_bullish & (votes >= 1)) | \
        (both_bullish & (votes >= 1.5))
    grades[a_grade] = ORD["A"]
    grades[release_bullish & (votes >= 2)] = ORD["A+"]
    summed = np.zeros(shape)
    for name, cv in convs.items():
        summed = summed + w.get(name, 1.0) * np.nan_to_num(cv)
    if veto:
        n_bearish = np.zeros(shape, dtype=int)
        for name in veto_names:
            n_bearish = n_bearish + (stances[name] == -1)
        if veto_mode == "soft":
            grades[(n_bearish == 1) & (grades > ORD["A"])] = ORD["A"]
            grades[(n_bearish >= 2) & (grades > ORD["B"])] = ORD["B"]
        else:
            vetoed = n_bearish >= 1
            grades[vetoed & (grades > ORD["B"])] = ORD["B"]
    return grades, votes, summed, w


H2_W = {"fundamental": 1.0, "technical": 1.0, "value": 1.0, "rotation": 0.5}
V3_W = {"fundamental": 1.0, "technical": 1.0, "sentiment": 1.0,
        "value": 3.0, "rotation": 0.5}
VETO5 = ("fundamental", "technical", "sentiment", "value")


def completed_from_panels(cal, universe, analyst_panels, records_by_ticker,
                          ctrl_grades=None):
    """Compute all grade variants from build_panels' analyst panels plus
    the tone layer. `analyst_panels` is h.LAST_ANALYST_PANELS. If
    `ctrl_grades` (build_panels' own no-sentiment grades) is given, the
    CTRL reproduction check is reported in the result."""
    fp = analyst_panels
    f_cv = h.conviction_from_ranks(h.percentile_rank(fp["fund_score"]))
    t_cv = h.conviction_from_ranks(h.percentile_rank(fp["tech_score"]))
    v_cv = h.conviction_from_ranks(h.percentile_rank(fp["value_score"]))
    r_cv = h.conviction_from_ranks(h.percentile_rank(fp["rot_score"]))
    stance_check = all(
        np.array_equal(
            h.persist(h.stances_from_ranks(h.percentile_rank(fp[k + "_score"]))),
            fp[k + "_stance"])
        for k in ("fund", "tech", "value", "rot"))
    sent_score, s_st, s_cv = sentiment_panels(cal, universe, records_by_ticker)

    st4 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"]}
    cv4 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
           "rotation": r_cv}
    st5 = dict(st4, sentiment=s_st)
    cv5 = dict(cv4, sentiment=s_cv)
    st_rec = {"fundamental": fp["fund_stance"],
              "technical": fp["tech_stance"], "sentiment": s_st,
              "rotation": fp["rot_stance"]}
    cv_rec = {"fundamental": f_cv, "technical": t_cv, "sentiment": s_cv,
              "rotation": r_cv}

    g_ctrl, v_ctrl, c_ctrl, _ = grade_stances_gen(
        st4, cv4, H2_W, veto=True,
        veto_names=("fundamental", "technical", "value"))
    g_eq, v_eq, c_eq, w_eq = grade_stances_gen(
        st5, cv5, None, veto=True, veto_names=VETO5, veto_mode="soft")
    # C5-V3 (PRIMARY, live): technical analyst REMOVED (adopted
    # 2026-12-10 by Ani's direction, test #101) — stance neutralised,
    # conviction zeroed, weight 0.0, leaves the veto set; soft veto
    # over (fundamental, sentiment, value). Same construction as
    # test #100/#101's candidate_grades; every other weight/threshold
    # identical to the pre-adoption C5-V3 (value 3, rotation 0.5).
    # The both_bullish A-path inside grade_stances_gen closes
    # automatically (neutralised technical is never +1).
    st_v3 = dict(st5)
    cv_v3 = dict(cv5)
    st_v3["technical"] = np.zeros_like(st5["technical"])
    cv_v3["technical"] = np.zeros_like(cv5["technical"])
    w_v3_in = dict(V3_W)
    w_v3_in["technical"] = 0.0
    g_v3, v_v3, c_v3, w_v3 = grade_stances_gen(
        st_v3, cv_v3, w_v3_in, veto=True,
        veto_names=("fundamental", "sentiment", "value"),
        veto_mode="soft")
    g_rec, v_rec, c_rec, w_rec = grade_stances_gen(
        st_rec, cv_rec, None, veto=False, veto_names=())
    # No-value-data cap (Buddy decision, Ani delegated, Dec 29,
    # 2026): a name whose value analyst is no-data (e.g. TSM ADR)
    # cannot grade A/A+ — cap at B in the live variants. CTRL is
    # the reproduction control and REC has no value analyst; both
    # unchanged. Frozen history is never rewritten; cap applies
    # from this build forward.
    _vnd = fp.get("value_no_data") or {}
    for _t, _reason in _vnd.items():
        if _reason and _t in universe:
            _j = list(universe).index(_t)
            for _g in (g_eq, g_v3):
                _g[_g[:, _j] > ORD["B"], _j] = ORD["B"]

    out = {
        "CTRL": (g_ctrl, c_ctrl, v_ctrl), "C5-EQ": (g_eq, c_eq, v_eq),
        "C5-V3": (g_v3, c_v3, v_v3), "REC": (g_rec, c_rec, v_rec),
        "weights": {"C5-EQ": w_eq, "C5-V3": w_v3, "REC": w_rec},
        "sent_score": sent_score, "s_st": s_st, "s_cv": s_cv,
        "stance_check": bool(stance_check),
        "ctrl_match": None,
    }
    if ctrl_grades is not None:
        out["ctrl_match"] = bool(np.array_equal(g_ctrl, ctrl_grades))
    return out


# ---------------- completed-history extension -------------------------------

def _transition_action(prev_a, now_a):
    if now_a and not prev_a:
        return "Buy"
    if now_a and prev_a:
        return "Hold"
    if (not now_a) and prev_a:
        return "Sell"
    return "Wait"


def extend_completed_history(cal, universe, result, history_path=HISTORY_PATH,
                               appended_by="build_grades_snapshot.py pickup"):
    """Append any reset on the 2022-10-03 anchor grid that is present in
    `cal` but not yet in grades_completed_history_deepseek.json. Old resets
    are NEVER rewritten (they were computed on the grading-test panels in
    #41/#46); only new resets — computed from the live panels — are added.
    Returns the list of appended reset dates (possibly empty)."""
    doc = json.load(open(history_path))
    resets = list(doc["resets"])
    have = set(resets)
    last_existing = resets[-1] if resets else "0000-00-00"
    n_resets = len(resets)
    # Option B (Ani Dec 9, 2026): a new name (e.g. AMZN/NFLX, joined
    # Dec 4, 2026) has no reset history and must NOT be backfilled —
    # but it must be able to accumulate history from the next reset.
    # Initialize any missing ticker with None placeholders for the
    # resets so far (grades/conviction) and an empty actions list, so
    # the per-reset appends below align with every other name and no
    # KeyError ever fires. A name enters the daily actions once it
    # has recorded grades at two consecutive resets (one full reset
    # cycle); the None placeholders are never presented as grades.
    initialized = []
    for variant in ("C5-EQ", "C5-V3", "REC"):
        for t in universe:
            if t not in doc["grades"][variant]:
                doc["grades"][variant][t] = [None] * n_resets
                if t not in initialized:
                    initialized.append(t)
    for key in ("conviction_C5-EQ", "conviction_C5-V3"):
        if key in doc:
            for t in universe:
                if t not in doc[key]:
                    doc[key][t] = [None] * n_resets
    for variant in ("C5-EQ", "C5-V3"):
        for t in universe:
            doc["actions_" + variant].setdefault(t, [])
    trading_cal = h.trading_calendar()
    anchor_idx = {str(d.date()): h.anchor_session_index(trading_cal, d)
                  for d in trading_cal}
    appended = []
    for i, d in enumerate(cal):
        ds = str(d.date())
        ai = anchor_idx.get(ds)
        # Only genuine grid resets AFTER the history's last reset may be
        # appended. (anchor_session_index is also a multiple of 20 for
        # some pre-anchor dates in 2022 — the strictly-after guard is
        # what keeps those out; ai > 0 states the same rule the snapshot
        # itself uses for its last-reset computation.)
        if (ai is None or ai <= 0 or ai % h.RESET_EVERY != 0
                or ds in have or ds <= last_existing):
            continue
        for variant in ("C5-EQ", "C5-V3", "REC"):
            g = result[variant][0]
            for j, t in enumerate(universe):
                doc["grades"][variant][t].append(letter(g[i, j]))
        c_eq = result["C5-EQ"][1]
        prev = {t: (doc["actions_C5-EQ"][t][-1]["grade"]
                    if doc["actions_C5-EQ"][t] else "C") for t in universe}
        for j, t in enumerate(universe):
            doc["conviction_C5-EQ"][t].append(float(c_eq[i, j]))
            g_letter = letter(result["C5-EQ"][0][i, j])
            doc["actions_C5-EQ"][t].append({
                "reset_date": ds, "grade": g_letter,
                "action": _transition_action(
                    prev[t] in ("A", "A+"), g_letter in ("A", "A+"))})
        # C5-V3 conviction/actions (the live snapshot's basis since the
        # 2026-11-10 basis fix) are maintained alongside, when present.
        if "conviction_C5-V3" in doc and "actions_C5-V3" in doc:
            c_v3 = result["C5-V3"][1]
            prev_v3 = {t: (doc["actions_C5-V3"][t][-1]["grade"]
                           if doc["actions_C5-V3"][t] else "C")
                       for t in universe}
            for j, t in enumerate(universe):
                doc["conviction_C5-V3"][t].append(float(c_v3[i, j]))
                g_v3 = letter(result["C5-V3"][0][i, j])
                doc["actions_C5-V3"][t].append({
                    "reset_date": ds, "grade": g_v3,
                    "action": _transition_action(
                        prev_v3[t] in ("A", "A+"), g_v3 in ("A", "A+"))})
        resets.append(ds)
        have.add(ds)
        appended.append(ds)
    if appended or initialized:
        if appended:
            doc["resets"] = resets
            doc.setdefault("extensions", []).append({
                "resets": appended, "by": appended_by,
                "at": datetime.datetime.now(
                    datetime.timezone(datetime.timedelta(hours=-5))
                ).isoformat(timespec="seconds"),
                "note": "New resets computed from the live panels "
                        "(h3_paper_update.build_panels + DeepSeek tone "
                        "layer); pre-existing resets unchanged "
                        "(grading-test panels, tests #41/#46)."})
        if initialized:
            doc.setdefault("extensions", []).append({
                "resets": [],
                "by": appended_by,
                "at": datetime.datetime.now(
                    datetime.timezone(datetime.timedelta(hours=-5))
                ).isoformat(timespec="seconds"),
                "note": "Option B (Ani Dec 9, 2026): new names "
                        f"{sorted(initialized)} initialized with None "
                        "placeholders for prior resets (no backfill); "
                        "they accumulate history from the next reset "
                        "and enter the daily actions after one full "
                        "reset cycle."})
        tmp = history_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(doc, f, indent=1)
        os.replace(tmp, history_path)
    return appended
