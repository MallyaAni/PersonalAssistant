#!/usr/bin/env python3
"""Test #125 — sentiment weight sweep + broader sentiment inputs.
Registration: ../test-125-registration.md (committed before results).
Live machinery verbatim via completed_grades.py; live grades untouched.
"""
import json, os, sys
import numpy as np
import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, FILES)
sys.path.insert(0, FILES + "/h3-paper-trading")
import h3_paper_update as h
import completed_grades as cg

ORD = cg.ORD
spy = h.load_history("SPY")
upto = spy.index.max()
cal, ctrl_grades, _conv, _uix = h.build_panels(upto)
panels = h.LAST_ANALYST_PANELS
universe = h.UNIVERSE
records, coverage = cg.load_tone_records(universe)
res = cg.completed_from_panels(cal, universe, panels, records,
                               ctrl_grades=ctrl_grades)
assert res["ctrl_match"], "CTRL reproduction FAILED - stop"
assert res["stance_check"], "stance check FAILED - stop"
print(f"control reproduced: ctrl_match={res['ctrl_match']} "
      f"stance_check={res['stance_check']} cal {cal[0].date()}..{cal[-1].date()} "
      f"T={len(cal)} N={len(universe)}")

T, N = len(cal), len(universe)
# price panels
adj = np.full((T, N), np.nan); vol = np.full((T, N), np.nan)
for j, t in enumerate(universe):
    df = h.load_history(t).reindex(cal)
    adj[:, j] = (df["Adj Close"] if "Adj Close" in df else df["Close"]).values
    vol[:, j] = df["Volume"].values
spy_adj = spy.reindex(cal)["Adj Close"].values.astype(float)
logret = np.full_like(adj, np.nan)
logret[1:] = np.log(adj[1:] / adj[:-1])
fwd20 = np.full_like(adj, np.nan)
fwd20[:-20] = adj[20:] / adj[:-20] - 1.0

anchor = int(np.searchsorted(cal.values, np.datetime64("2022-10-03")))
resets = [i for i in range(anchor, T - 20) if (i - anchor) % 20 == 0]
print(f"resets n={len(resets)} {cal[resets[0]].date()}..{cal[resets[-1]].date()}")
spy60 = np.full(T, np.nan)
spy60[60:] = spy_adj[60:] / spy_adj[:-60] - 1
half = len(resets) // 2

def evaluate(grades, cost=0.00075):
    """Reset portfolio (EW A/A+, 7.5bp/side turnover) + pooled stats."""
    periods, bench, prev_w = [], [], np.zeros(N)
    aplus, aa, bc, counts = [], [], [], {g: 0 for g in range(4)}
    for i in resets:
        g, f = grades[i], fwd20[i]
        ok = np.isfinite(f)
        med = np.nanmedian(f[ok])
        for gv in range(4):
            counts[gv] += int((g == gv).sum())
        sel = ok & (g >= ORD["A"])
        w = np.where(sel, 1.0 / max(sel.sum(), 1), 0.0)
        turn = np.abs(w - prev_w).sum()
        periods.append(float(np.nansum(w * np.where(ok, f, 0))
                             - cost * turn))
        prev_w = w
        bench.append(float(np.nanmean(f[ok])))
        aplus += list(f[ok & (g == ORD["A+"])] - med)
        aa += list(f[ok & (g >= ORD["A"])] - med)
        bc += list(f[ok & (g < ORD["A"])] - med)
    p, b = np.array(periods), np.array(bench)
    eq = np.cumprod(1 + p)
    dd = float((eq / np.maximum.accumulate(eq) - 1).min())
    def stats(x):
        x = np.array(x)
        return dict(n=int(len(x)), mean=float(x.mean()) if len(x) else None,
                    median=float(np.median(x)) if len(x) else None,
                    hit=float((x > 0).mean()) if len(x) else None)
    up = np.array([spy60[i] > 0 for i in resets])
    return dict(
        port_total=float(eq[-1] - 1), bench_total=float(np.prod(1 + b) - 1),
        maxdd=dd, period_mean=float(p.mean()), period_std=float(p.std()),
        period_hit=float((p > b).mean()), n_periods=len(p),
        half1_mean=float(p[:half].mean()), half2_mean=float(p[half:].mean()),
        up_mean=float(p[up].mean()) if up.any() else None,
        down_mean=float(p[~up].mean()) if (~up).any() else None,
        n_up=int(up.sum()), n_down=int((~up).sum()),
        aplus_excess=stats(aplus), aa_excess=stats(aa),
        spread_aa_bc=(float(np.mean(aa) - np.mean(bc)) if aa and bc else None),
        grade_counts={cg.letter(k): v for k, v in counts.items()})

# ---- variant construction (live C5-V3 shape) ----
fp = panels
f_cv = h.conviction_from_ranks(h.percentile_rank(fp["fund_score"]))
t_cv = h.conviction_from_ranks(h.percentile_rank(fp["tech_score"]))
v_cv = h.conviction_from_ranks(h.percentile_rank(fp["value_score"]))
r_cv = h.conviction_from_ranks(h.percentile_rank(fp["rot_score"]))
st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
       "value": fp["value_stance"], "rotation": fp["rot_stance"],
       "sentiment": res["s_st"]}
cv5 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
       "rotation": r_cv, "sentiment": res["s_cv"]}

def variant(sent_w=1.0, sent_st=None, sent_cv=None):
    st, cv = dict(st5), dict(cv5)
    if sent_st is not None:
        st["sentiment"], cv["sentiment"] = sent_st, sent_cv
    st["technical"] = np.zeros_like(st5["technical"])
    cv["technical"] = np.zeros_like(cv5["technical"])
    w = dict(cg.V3_W); w["technical"] = 0.0; w["sentiment"] = sent_w
    g, _v, _c, _w = cg.grade_stances_gen(
        st, cv, w, veto=True,
        veto_names=("fundamental", "sentiment", "value"),
        veto_mode="soft")
    return g

control_g = res["C5-V3"][0]
assert np.array_equal(variant(1.0), control_g), "variant(1) != live control"
print("variant(1.0) == live C5-V3 exactly")

out = {"window": [str(cal[resets[0]].date()), str(cal[resets[-1]].date())],
       "n_resets": len(resets), "universe_n": N,
       "tone_coverage_names": int(sum(1 for v in coverage.values() if v)),
       "variants": {}}
out["variants"]["control_w1"] = evaluate(control_g)
for wgt in (1.5, 2.0, 3.0):
    out["variants"][f"sent_w{wgt}"] = evaluate(variant(wgt))

def bars(v, c):
    return {
        "b1_return_dd": v["port_total"] > c["port_total"]
                        and v["maxdd"] >= c["maxdd"] - 0.02,
        "b2_aa_excess": v["aa_excess"]["mean"] > c["aa_excess"]["mean"],
        "b3_halves": (v["half1_mean"] > c["half1_mean"]
                      or v["half2_mean"] > c["half2_mean"])
                     and v["half1_mean"] >= c["half1_mean"] - 0.003
                     and v["half2_mean"] >= c["half2_mean"] - 0.003,
        "b4_aplus_count": 0.5 * c["grade_counts"]["A+"]
                          <= v["grade_counts"]["A+"]
                          <= 2 * c["grade_counts"]["A+"],
    }
c = out["variants"]["control_w1"]
for k, v in out["variants"].items():
    if k != "control_w1":
        v["bars"] = bars(v, c)
        v["pass"] = all(v["bars"].values())

# ---- Part 2 standalone candidates ----
def trailing_sum(x, n):
    out_ = np.full_like(x, np.nan)
    cs = np.vstack([np.zeros((1, x.shape[1])),
                    np.nancumsum(np.where(np.isfinite(x), x, 0), axis=0)])
    cnt = np.vstack([np.zeros((1, x.shape[1])),
                     np.cumsum(np.isfinite(x), axis=0)])
    s = cs[n:] - cs[:-n]; k = cnt[n:] - cnt[:-n]
    out_[n - 1:] = np.where(k == n, s, np.nan)
    return out_

ret5 = trailing_sum(logret, 5)
peer_flow = ret5 - np.nanmedian(ret5, axis=1, keepdims=True)
dollar = vol * adj
def tmean(x, n):
    s = trailing_sum(np.where(np.isfinite(x), x, np.nan), n)
    return s / n
with np.errstate(all="ignore"):
    vol_surge = np.log(tmean(dollar, 5) / tmean(dollar, 60))

reaction = np.full((T, N), np.nan)
cal_pos = {d: i for i, d in enumerate(cal)}
for j, t in enumerate(universe):
    for r in records[t]:
        i = cal_pos.get(pd.Timestamp(r.reaction_date))
        if i is None or i == 0:
            continue
        val = adj[i, j] / adj[i - 1, j] - 1
        reaction[i:min(i + 20, T), j] = val

si = pd.read_csv(f"{FILES}/group7_short_interest.csv",
                 parse_dates=["publication_date"])
short_score = np.full((T, N), np.nan)
for j, t in enumerate(universe):
    sub = si[si.ticker == t].sort_values("publication_date")
    if sub.empty:
        continue
    idx = np.searchsorted(sub["publication_date"].values,
                          cal.values, side="right") - 1
    ok = idx >= 0
    short_score[ok, j] = -sub["days_to_cover"].values[idx[ok]]

cands = {"peer_flow5": peer_flow, "vol_surge": vol_surge,
         "earnings_reaction": reaction, "short_interest": short_score}

def spearman(x, y):
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 10:
        return None, int(ok.sum())
    rx = pd.Series(x[ok]).rank().values
    ry = pd.Series(y[ok]).rank().values
    return float(np.corrcoef(rx, ry)[0, 1]), int(ok.sum())

out["standalone"] = {}
for name, score in cands.items():
    spreads, ics = [], []
    for i in resets:
        s, f = score[i], fwd20[i]
        ok = np.isfinite(s) & np.isfinite(f)
        if ok.sum() < 20:
            spreads.append(np.nan); ics.append(np.nan); continue
        q = np.nanpercentile(s[ok], [20, 80])
        top = ok & (s >= q[1]); bot = ok & (s <= q[0])
        spreads.append(float(f[top].mean() - f[bot].mean()))
        ic, _ = spearman(s, f)
        ics.append(ic if ic is not None else np.nan)
    sp, ic = np.array(spreads), np.array(ics)
    def m(x):
        return float(np.nanmean(x)) if np.isfinite(x).any() else None
    gate = (m(sp[:half]) or -1) > 0 and (m(sp[half:]) or -1) > 0 \
        and (m(ic[:half]) or -1) > 0 and (m(ic[half:]) or -1) > 0
    out["standalone"][name] = dict(
        coverage_resets=int(np.isfinite(sp).sum()),
        spread_mean=m(sp), spread_h1=m(sp[:half]), spread_h2=m(sp[half:]),
        ic_mean=m(ic), ic_h1=m(ic[:half]), ic_h2=m(ic[half:]),
        gate_pass=bool(gate))
    print(name, out["standalone"][name])

# Part 2b: gated candidates blended into sentiment, weight 1
for name, score in cands.items():
    if not out["standalone"][name]["gate_pass"]:
        continue
    blended = h.rank_blend(res["sent_score"], score)
    s_st, s_cv = h.opinion(blended)
    v = evaluate(variant(1.0, s_st, s_cv))
    v["bars"] = bars(v, c); v["pass"] = all(v["bars"].values())
    out["variants"][f"blend_{name}"] = v

out["cost_sensitivity"] = {
    f"cost_{bp}bp": {"control": evaluate(control_g, bp/10000)["port_total"],
                      "blend_vol_surge": evaluate(
                          variant(1.0, *h.opinion(h.rank_blend(
                              res["sent_score"], vol_surge))),
                          bp/10000)["port_total"]}
    for bp in (0, 7.5, 15)}
with open(os.path.join(os.path.dirname(__file__), "summary.json"), "w") as fh:
    json.dump(out, fh, indent=1)
for k, v in out["variants"].items():
    print(f"{k}: port {v['port_total']:+.1%} bench {v['bench_total']:+.1%} "
          f"maxDD {v['maxdd']:.1%} period {v['period_mean']:+.2%} "
          f"A+ n={v['aplus_excess']['n']} exc {v['aplus_excess']['mean']:+.2%} "
          f"hit {v['aplus_excess']['hit']:.0%} AA exc "
          f"{v['aa_excess']['mean']:+.2%} spread {v['spread_aa_bc']:+.2%} "
          f"counts {v['grade_counts']} pass={v.get('pass')}")
