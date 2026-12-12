#!/usr/bin/env python3
"""
Test #92 — technical-analyst veto: does it earn its keep?
Pre-registration: files/test-92-technical-veto-registration.md
RESEARCH ONLY. Writes nothing live: no grades.json, no zones file, no cron,
no dashboard file. Outputs: test-92-technical-veto-events.csv,
test-92-technical-veto-results.json (results .md is written from it by hand
after the run, against the frozen bars).

Procedure (frozen):
  1. Rebuild the production daily grade panel (build_panels + completed_
     from_panels, frozen local caches only — no fetch_new_bars, no
     refresh_edgar, no network).
  2. Gates: stance_check + ctrl_match; arm-A grades vs grade_actions_daily
     .json on the archived span; SNDK Dec 8 sanity check.
  3. Three arms via grade_stances_gen (identical weights/thresholds, veto
     only differs); arm C = custom soft veto in this script.
  4. Events, forward returns, destination-conditional rotation simulation.
"""
import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FILES + "/h3-paper-trading")
sys.path.insert(0, FILES + "/repo_port")

import build_zones_trendlines as bz  # noqa: E402
import completed_grades as cg  # noqa: E402
import h3_paper_update as h  # noqa: E402

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")
COST = 0.00075  # 7.5 bps/side, house standard
ARCHIVE = f"{FILES}/h3-paper-trading/grade_actions_daily.json"
VIX_PATH = f"{FILES}/challenger-paper-trading/data/vix.csv"
EARN_PATH = f"{FILES}/data/earnings_dates.json"
HORIZONS = (5, 10, 20)
ZONE_BUILD_CAP = 2000
LEVERAGED_BLOCKLIST = {"IRE", "TQQQ", "SQQQ", "SOXL", "SOXS", "UPRO", "SPXU"}


def letter(g):
    return GRADES[3 - int(g)]


def soft_veto_grades(stances, convs, weights):
    """No-veto grades, then: exactly one bearish veto analyst caps at A;
    two or more bearish veto analysts cap at B. (Frozen arm-C definition.)"""
    g, v, c, w = cg.grade_stances_gen(stances, convs, weights,
                                      veto=False, veto_names=())
    g = g.copy()
    veto_names = ("fundamental", "technical", "sentiment", "value")
    n_bear = np.zeros(g.shape, dtype=int)
    for name in veto_names:
        n_bear = n_bear + (stances[name] == -1).astype(int)
    g[(n_bear == 1) & (g > ORD["A"])] = ORD["A"]
    g[(n_bear >= 2) & (g > ORD["B"])] = ORD["B"]
    return g, v, c, w


def load_price_series(ticker):
    """Frozen local caches only (shared + forward). Returns df indexed by
    date with Open/High/Low/Close/Adj Close/Volume."""
    frames = []
    for p in (f"{FILES}/data/prices/{ticker}.csv",
              f"{FILES}/h3-paper-trading/data/prices_fwd/{ticker}.csv"):
        if os.path.exists(p):
            frames.append(pd.read_csv(p, index_col=0, parse_dates=True))
    if not frames:
        return None
    df = pd.concat(frames)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def main():
    # Panel on the FROZEN 54-name universe (see registration amendment):
    # cross-sectional percentile ranks depend on universe composition, and
    # the live UNIVERSE grew to 56 on Dec 4 (AMZN/NFLX). A 56-name panel
    # mismatches the archived daily file on 1,737/56,538 cells; the 54-name
    # panel matches it exactly (verified 2026-12-09, before any results).
    arch54 = json.load(open(ARCHIVE))["universe"]
    h.UNIVERSE = list(arch54)
    # ---- 1. panel build (frozen inputs only) ------------------------------
    cal0 = h.trading_calendar()
    latest = cal0.max()
    print(f"panel upto: {latest.date()}", flush=True)
    cal2, grades_ns, _conv_ns, uix = h.build_panels(latest)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    gates = {"stance_check": bool(comp["stance_check"]),
             "ctrl_match": bool(comp["ctrl_match"] is True)}
    print("control gates:", gates, flush=True)
    if not gates["stance_check"] or not gates["ctrl_match"]:
        print("CONTROL GATE FAILED — writing nothing")
        return 1

    fp = h.LAST_ANALYST_PANELS
    f_cv = h.conviction_from_ranks(h.percentile_rank(fp["fund_score"]))
    t_cv = h.conviction_from_ranks(h.percentile_rank(fp["tech_score"]))
    v_cv = h.conviction_from_ranks(h.percentile_rank(fp["value_score"]))
    r_cv = h.conviction_from_ranks(h.percentile_rank(fp["rot_score"]))
    st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"],
           "sentiment": comp["s_st"]}
    cv5 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
           "rotation": r_cv, "sentiment": comp["s_cv"]}

    g_a, _v, c_a, _w = cg.grade_stances_gen(st5, cv5, cg.V3_W,
                                            veto=True, veto_names=cg.VETO5)
    g_b, _v, c_b, _w = cg.grade_stances_gen(st5, cv5, cg.V3_W,
                                            veto=False, veto_names=())
    g_c, _v, c_c, _w = soft_veto_grades(st5, cv5, cg.V3_W)
    # internal consistency: arm A must equal the production C5-V3 grades
    g_prod, c_prod, _v_prod = comp["C5-V3"]
    assert np.array_equal(g_a, g_prod), "arm A != production C5-V3 grades"
    assert np.allclose(c_a, c_prod, equal_nan=True), "arm A conviction mismatch"
    print("arm A == production C5-V3: OK", flush=True)

    dates = [d.date() for d in cal2]
    date_idx = {d: i for i, d in enumerate(dates)}
    universe56 = list(h.UNIVERSE)

    # ---- 2. fidelity gate vs archived daily actions -----------------------
    arch = json.load(open(ARCHIVE))
    uni54 = arch["universe"]
    arch_actions = arch["actions"]
    arch_sessions = [date.fromisoformat(s) for s in arch["sessions"]]
    mism = []
    cells = 0
    for t in uni54:
        j = uix[t]
        rows = {date.fromisoformat(r["date"]): r for r in arch_actions[t]}
        for d in arch_sessions:
            if d not in date_idx:
                continue
            cells += 1
            mine = letter(g_a[date_idx[d], j])
            if mine != rows[d]["grade"]:
                mism.append({"ticker": t, "date": str(d),
                             "mine": mine, "archived": rows[d]["grade"]})
    print(f"fidelity: {cells - len(mism)}/{cells} cells match "
          f"({len(mism)} mismatches)", flush=True)
    if mism:
        print("mismatches (first 20):", json.dumps(mism[:20], indent=1))
        if len(mism) >= 0.001 * cells:
            print("FIDELITY GATE FAILED (>=0.1% mismatches) — stopping")
            return 1
        print("mismatches < 0.1% — manual attribution required before "
              "proceeding; stopping here for review")
        json.dump(mism, open(f"{FILES}/test-92-fidelity-mismatches.json", "w"),
                  indent=1)
        return 1

    # ---- 3. SNDK sanity check ----------------------------------------------
    j_sndk = uix["SNDK"]
    i_dec8 = date_idx[date(2026, 12, 8)]
    i_dec4 = date_idx[date(2026, 12, 4)]  # prior trading session (Dec 5-6 weekend)
    snd = {"dec4_armA": letter(g_a[i_dec4, j_sndk]),
           "dec8_armA": letter(g_a[i_dec8, j_sndk]),
           "dec8_armB": letter(g_b[i_dec8, j_sndk]),
           "dec8_conviction": float(c_a[i_dec8, j_sndk]),
           "dec4_tech": int(st5["technical"][i_dec4, j_sndk]),
           "dec8_tech": int(st5["technical"][i_dec8, j_sndk]),
           "dec8_fund": int(st5["fundamental"][i_dec8, j_sndk]),
           "dec8_value": int(st5["value"][i_dec8, j_sndk])}
    print("SNDK sanity:", json.dumps(snd), flush=True)
    if not (snd["dec8_armA"] == "B" and snd["dec8_armB"] in ("A", "A+")
            and snd["dec4_tech"] == 0 and snd["dec8_tech"] == -1):
        print("SNDK SANITY CHECK FAILED — stopping")
        return 1

    # ---- 4. price / VIX / earnings inputs ----------------------------------
    adj = {}
    opens = {}
    closes = {}
    for t in uni54 + ["QQQ", "SPY"]:
        df = load_price_series(t)
        adj[t] = df["Adj Close"].reindex(cal2)
        opens[t] = df["Open"].reindex(cal2)
        closes[t] = df["Close"].reindex(cal2)
    vix = pd.read_csv(VIX_PATH, index_col=0, parse_dates=True)["VIX_close"]
    vix = vix.reindex(cal2)
    earn = json.load(open(EARN_PATH))

    # precompute per-name series helpers (log returns, EMA21, ATR14, SMA200)
    logret = {}
    ema21 = {}
    for t in uni54 + ["QQQ"]:
        a = adj[t]
        logret[t] = np.log(a / a.shift(1))
        ema21[t] = closes[t].ewm(span=21, adjust=False).mean()
    # ATR14 via the production function on truncated bars (frozen definition)
    # computed lazily per (name, date) only where needed (destination legs
    # and extension filter); cached here.
    atr_cache = {}

    def atr14_at(ticker, i):
        key = (ticker, i)
        if key not in atr_cache:
            df = load_price_series(ticker)
            sub = df[df.index <= cal2[i]]
            bars = [{"date": d.date().isoformat(), "open": r.Open,
                     "high": r.High, "low": r.Low, "close": r.Close,
                     "volume": r.Volume} for d, r in sub.iterrows()]
            atr_cache[key] = bz.atr14(bars)
        return atr_cache[key]

    qqq_sma200 = closes["QQQ"].rolling(200).mean()

    def fwd_ret(ticker, i, h):
        """Close-to-close forward return over h sessions, or NaN."""
        j = i + h
        if j >= len(cal2):
            return float("nan")
        a0 = adj[ticker].iloc[i]
        a1 = adj[ticker].iloc[j]
        if pd.isna(a0) or pd.isna(a1) or a0 <= 0:
            return float("nan")
        return float(a1 / a0 - 1.0)

    # ---- 5. events ----------------------------------------------------------
    veto_names = ("fundamental", "technical", "sentiment", "value")
    events = []
    for j, t in enumerate(uni54):
        jj = uix[t]
        for i in range(1, len(cal2)):
            if g_a[i - 1, jj] < ORD["A"] or g_a[i, jj] != ORD["B"]:
                continue
            if g_b[i, jj] < ORD["A"]:
                continue
            bear = [n for n in veto_names if st5[n][i, jj] == -1]
            if len(bear) != 1:
                continue
            events.append({
                "ticker": t, "date": str(dates[i]), "i": i,
                "armA_prev": letter(g_a[i - 1, jj]),
                "armA": "B", "armB": letter(g_b[i, jj]),
                "armC": letter(g_c[i, jj]),
                "conviction": float(c_a[i, jj]),
                "conviction_no_veto": float(c_b[i, jj]),
                "lone_bearish": bear[0],
                "bearish_set": ",".join(bear),
            })
    print(f"lone-veto downgrade events: {len(events)}", flush=True)
    prim = [e for e in events if e["lone_bearish"] == "technical"]
    print(f"primary cohort (lone technical): {len(prim)}", flush=True)

    # forward returns on events
    for e in events:
        for hz in HORIZONS:
            e[f"fwd{hz}"] = fwd_ret(e["ticker"], e["i"], hz)

    # live A/A+ pool on the same event dates (comparison group)
    pool_rows = []
    event_dates = sorted(set(e["i"] for e in prim))
    for i in event_dates:
        for j, t in enumerate(uni54):
            jj = uix[t]
            if g_a[i, jj] >= ORD["A"]:
                pool_rows.append({"i": i, "ticker": t,
                                  **{f"fwd{hz}": fwd_ret(t, i, hz)
                                     for hz in HORIZONS}})
    # arm-B A/A+ pool reference
    pool_b_rows = []
    for i in event_dates:
        for j, t in enumerate(uni54):
            jj = uix[t]
            if g_b[i, jj] >= ORD["A"]:
                pool_b_rows.append({"i": i, "ticker": t,
                                    **{f"fwd{hz}": fwd_ret(t, i, hz)
                                       for hz in HORIZONS}})

    # ---- 6. destination-conditional evaluation ------------------------------
    earn_dates = {}
    for t in uni54:
        ent = earn.get(t, {})
        if ent.get("error") or not ent.get("dates"):
            earn_dates[t] = None
        else:
            earn_dates[t] = sorted(date.fromisoformat(d)
                                   for d in ent["dates"])

    def sessions_between(i, d):
        """QQQ-calendar sessions strictly after cal2[i] up to and including
        d; None if d is not a session date after i (d in the past)."""
        if d <= dates[i]:
            return None
        k = 0
        for m in range(i + 1, len(cal2)):
            if dates[m] <= d:
                k += 1
            else:
                break
        return k

    def rs20(ticker, i):
        a = adj[ticker]
        q = adj["QQQ"]
        if i < 20:
            return float("nan")
        r0, r1 = a.iloc[i - 20], a.iloc[i]
        q0, q1 = q.iloc[i - 20], q.iloc[i]
        if pd.isna(r0) or pd.isna(r1) or pd.isna(q0) or pd.isna(q1):
            return float("nan")
        return float(r1 / r0 - 1.0) - float(q1 / q0 - 1.0)

    def corr60(src, dst, i):
        if i < 60:
            return float("nan")
        x = logret[src].iloc[i - 59:i + 1]
        y = logret[dst].iloc[i - 59:i + 1]
        if x.isna().any() or y.isna().any():
            return float("nan")
        return float(x.corr(y))

    zone_builds = [0]

    def zone_build(ticker, i):
        zone_builds[0] += 1
        if zone_builds[0] > ZONE_BUILD_CAP:
            raise RuntimeError("zone build cap exceeded")
        df = load_price_series(ticker)
        sub = df[df.index <= cal2[i]]
        bars = [{"date": d.date().isoformat(), "open": r.Open,
                 "high": r.High, "low": r.Low, "close": r.Close,
                 "volume": r.Volume} for d, r in sub.iterrows()]
        a = bz.atr14(bars)
        return bz.build_zones(bars, bars[-1]["close"], bars, a), a

    def evaluate_destination(src, i):
        """Returns (best_destination, n_eligible, brake_on, brake_reason).
        Full live-spec eligibility; zones built only for survivors of the
        cheap filters."""
        # brake
        q = closes["QQQ"].iloc[i]
        sma = qqq_sma200.iloc[i]
        vx = vix.iloc[i]
        brake = False
        reason = ""
        if pd.isna(sma) or pd.isna(vx):
            brake, reason = True, "brake input missing (fail closed)"
        elif q < sma:
            brake, reason = True, "QQQ below 200-day SMA"
        elif vx >= 30.0:
            brake, reason = True, "VIX >= 30"
        if brake:
            return None, 0, True, reason
        # RS ranking over the universe
        rs = {}
        for t in uni54:
            v = rs20(t, i)
            if not math.isnan(v):
                rs[t] = v
        n_rs = len(rs)
        if n_rs == 0:
            return None, 0, False, "no RS computable"
        cutoff = math.ceil(0.10 * n_rs)
        ranked = sorted(rs.items(), key=lambda kv: -kv[1])
        top_decile = {t for t, _ in ranked[:cutoff]}
        cands = []
        for t in uni54:
            if t == src or t in LEVERAGED_BLOCKLIST:
                continue
            jj = uix[t]
            if g_a[i, jj] < ORD["A"]:
                continue
            if t not in top_decile:
                continue
            # earnings within 5 trading days after i -> ineligible
            ed = earn_dates.get(t)
            if ed is None:
                continue
            blocked = False
            for d in ed:
                k = sessions_between(i, d)
                if k is not None and k <= 5:
                    blocked = True
                    break
            if blocked:
                continue
            # extension: close <= EMA21 + 1.0 * ATR14
            a14 = atr14_at(t, i)
            if a14 is None or math.isnan(a14):
                continue
            if closes[t].iloc[i] > ema21[t].iloc[i] + 1.0 * a14:
                continue
            cands.append(t)
        # zone legs for survivors only
        scored = []
        for t in cands:
            z, a14 = zone_build(t, i)
            close = closes[t].iloc[i]
            inside = z["inside"]
            support = z["support"]
            if not inside and not support:
                continue  # broken: below every support zone
            if inside:
                op_lo = min(x["lo"] for x in inside)
            else:
                op_lo = support[0]["lo"]
            if close - op_lo < 0.5 * a14:
                continue  # sitting on the edge of its own break
            res = z["resistance"]
            if res:
                room_atr = (res[0]["lo"] - close) / a14
                if room_atr < 1.5:
                    continue
            else:
                room_atr = float("inf")
            scored.append((t, rs[t], room_atr))
        if not scored:
            return None, 0, False, "no name passed zone legs"
        scored.sort(key=lambda s: (-s[1], -s[2] if s[2] != float("inf") else 0))
        # correlation walk
        for t, r, room in scored:
            c = corr60(src, t, i)
            if math.isnan(c):
                continue
            if c < 0.80:
                return t, len(scored), False, ""
        return None, len(scored), False, "all candidates failed correlation"

    # evaluate destinations for primary-cohort events only (registered)
    for e in prim:
        i = e["i"]
        try:
            dest, n_elig, brake, reason = evaluate_destination(e["ticker"], i)
        except RuntimeError as ex:
            print(f"destination evaluation stopped: {ex}")
            e["bucket"] = "INCOMPLETE"
            e["destination"] = ""
            e["brake"] = ""
            continue
        e["destination"] = dest or ""
        e["n_eligible_zone"] = n_elig
        e["brake"] = reason if brake else ""
        e["bucket"] = "ii" if (brake or not dest) else "i"
        # rotation simulation (bucket i only): next-open fills
        if e["bucket"] == "i":
            for hz in HORIZONS:
                j = i + hz
                if i + 1 >= len(cal2) or j >= len(cal2):
                    e[f"rot{hz}"] = float("nan")
                    e[f"hold{hz}"] = float("nan")
                    continue
                o_src = opens[e["ticker"]].iloc[i + 1]
                o_dst = opens[dest].iloc[i + 1]
                c_src = closes[e["ticker"]].iloc[j]
                c_dst = closes[dest].iloc[j]
                if any(pd.isna(x) or x <= 0
                       for x in (o_src, o_dst, c_src, c_dst)):
                    e[f"rot{hz}"] = float("nan")
                    e[f"hold{hz}"] = float("nan")
                    continue
                e[f"rot{hz}"] = float(c_dst / o_dst - 1.0) - 2 * COST
                e[f"hold{hz}"] = float(c_src / o_src - 1.0)
        else:
            for hz in HORIZONS:
                e[f"rot{hz}"] = float("nan")
                e[f"hold{hz}"] = float("nan")
    print(f"zone builds used: {zone_builds[0]}", flush=True)

    # ---- 7. entry-rule simulation per arm -----------------------------------
    entry = {}
    for arm, g in (("A", g_a), ("B", g_b), ("C", g_c)):
        rows = []
        for j, t in enumerate(uni54):
            jj = uix[t]
            for i in range(len(cal2)):
                if g[i, jj] >= ORD["A"]:
                    rows.append({"i": i, "ticker": t,
                                 **{f"fwd{hz}": fwd_ret(t, i, hz)
                                    for hz in HORIZONS}})
        entry[arm] = rows

    # ---- 8. outputs ----------------------------------------------------------
    ev_df = pd.DataFrame(events)
    ev_df.to_csv(f"{FILES}/test-92-technical-veto-events.csv", index=False)
    out = {
        "panel_latest": str(latest.date()),
        "sessions": len(cal2),
        "universe54": uni54,
        "gates": gates,
        "fidelity_mismatches": len(mism),
        "fidelity_cells": cells,
        "sndk_sanity": snd,
        "n_events_lone_veto": len(events),
        "n_events_primary": len(prim),
        "events": events,
        "pool_live": pool_rows,
        "pool_armB": pool_b_rows,
        "entry": entry,
        "zone_builds": zone_builds[0],
    }
    json.dump(out, open(f"{FILES}/test-92-technical-veto-results.json", "w"),
              indent=1, default=str)
    print("wrote events csv + results json", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
