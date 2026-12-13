#!/usr/bin/env python3
"""Test #110: EMA-extension timing. Registration: ../test-110-registration.md
59 #107 episodes, daily OHLC Yahoo, EMA9/21 + ATR14 PIT.
Timing arms convert 50% sleeve (weekly 14d/-10%, long 365d/-20%),
modeled mid, selector.simulate mechanics, 252-session horizon."""
import datetime, json, pathlib, sys, urllib.request
import numpy as np

BASE = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(BASE / "delta-analyst"))
import selector as S
CACHE = pathlib.Path("/tmp/dra-ohlc-cache"); CACHE.mkdir(exist_ok=True)


def fetch_ohlc(sym):
    f = CACHE / f"{sym}.json"
    if f.exists():
        return json.loads(f.read_text())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?range=10y&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    res = d["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    out = []
    for t, o, h, l, c in zip(res["timestamp"], q["open"], q["high"],
                             q["low"], q["close"]):
        if None in (o, h, l, c):
            continue
        out.append([datetime.datetime.utcfromtimestamp(t).date().isoformat(),
                    o, h, l, c])
    f.write_text(json.dumps(out))
    return out


def ema(x, n):
    k = 2 / (n + 1); out = np.empty(len(x)); out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = x[i] * k + out[i - 1] * (1 - k)
    return out


def atr14(h, l, c):
    tr = np.maximum(h[1:] - l[1:],
                    np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    out = np.full(len(c), np.nan)
    a = tr[:14].mean(); out[14] = a
    for i in range(15, len(c)):
        a = (a * 13 + tr[i - 1]) / 14; out[i] = a
    return out


def wealth_arm(closes_fwd, conv_offset, expiry, strike, sigma, floor):
    """Wealth per 100 at t0 over 252 sessions; hold shares until
    conv_offset, then convert 50% sleeve via selector.simulate
    (path renormalized to 100 at conversion)."""
    norm = np.array(closes_fwd) / closes_fwd[0] * 100.0
    if conv_offset >= len(norm):
        return norm
    sub = norm[conv_offset:] / norm[conv_offset] * 100.0
    price = np.empty((1, S.STEPS + 1))
    price[0, :len(sub)] = sub; price[0, len(sub):] = sub[-1]
    iv = S.iv_path(price, sigma, 1.15)
    fl = floor / norm[conv_offset] * 100.0
    res = S.simulate(price, iv, strike, expiry, 0.50, trigger_floor=fl)
    w_sub = res["wealth"][0] / 100.0
    w = np.empty(253)
    w[:conv_offset] = norm[:conv_offset]
    seg = w_sub[:253 - conv_offset] * norm[conv_offset] / 100.0
    w[conv_offset:conv_offset + len(seg)] = seg
    if conv_offset + len(seg) < 253:
        w[conv_offset + len(seg):] = seg[-1]
    return w


def ret_dd(w):
    return float(w[252] / 100 - 1), float(S.maxdd(w[None, :])[0])


def boot_ci(d, seed=110):
    rng = np.random.default_rng(seed); d = np.asarray(d, float)
    b = [rng.choice(d, len(d), replace=True).mean() for _ in range(4000)]
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]


ARMS = ["T0", "MAXEXT5", "EXTTHR", "CONFIRM", "DELAY5"]
STRUCTS = {"weekly": (14, -0.10), "long": (365, -0.20)}


def main():
    events = json.loads((BASE / "test-107/results_raw.json").read_text())["events"]
    rows = []
    for e in events:
        ohlc = fetch_ohlc(e["sym"])
        dates = [r[0] for r in ohlc]
        if e["date"] not in dates:
            print(e["sym"], e["date"], "date not in series"); continue
        i = dates.index(e["date"])
        c = np.array([r[4] for r in ohlc]); h = np.array([r[2] for r in ohlc])
        l = np.array([r[3] for r in ohlc])
        if i < 60 or len(c) - i < 200:
            print(e["sym"], e["date"], "insufficient history/forward"); continue
        e9, e21, at = ema(c, 9), ema(c, 21), atr14(h, l, c)
        ext9 = c / e9 - 1; ext21 = c / e21 - 1
        ext9_atr = (c - e9) / at
        fwd = c[i:i + 253]
        if len(fwd) < 253:
            fwd = np.concatenate([fwd, np.full(253 - len(fwd), fwd[-1])])
        win = ext9[i:i + 6]
        offsets = {
            "T0": 0,
            "MAXEXT5": int(np.argmax(win)),
            "EXTTHR": next((j for j in range(6) if win[j] >= 0.08), 5),
            "CONFIRM": 1 if c[i + 1] > c[i] else 5,
            "DELAY5": 5,
        }
        sigma = max((e["atm"] or 0.575) / 1.15, 0.15)
        floor = 100.0 / (1 + e["dist"]) * 1.10
        hold_w = fwd / fwd[0] * 100.0
        hr, hd = ret_dd(hold_w)
        row = dict(sym=e["sym"], date=e["date"], ext9=float(ext9[i]),
                   ext21=float(ext21[i]), ext9_atr=float(ext9_atr[i]),
                   dist=e["dist"], ret5=e["ret5"], offsets=offsets,
                   hold=dict(ret=hr, dd=hd), arms={})
        for sname, (expiry, strike) in STRUCTS.items():
            row["arms"][sname] = {}
            for arm in ARMS:
                w = wealth_arm(list(fwd), offsets[arm], expiry, strike,
                               sigma, floor)
                r, dd = ret_dd(w)
                row["arms"][sname][arm] = dict(ret=r, dd=dd)
        rows.append(row)
        print(f"{e['sym']:6s} {e['date']} ext9 {100*ext9[i]:+5.1f}% "
              f"ext21 {100*ext21[i]:+5.1f}% atr {ext9_atr[i]:+.2f} "
              f"maxext@{offsets['MAXEXT5']} hold ret {100*hr:+6.1f}% "
              f"dd {100*hd:6.1f}%", flush=True)

    n = len(rows)
    summary = dict(n=n, names=len({r["sym"] for r in rows}))
    print(f"\nn={n} names={summary['names']}")
    for sname in STRUCTS:
        summary[sname] = {}
        for arm in ARMS:
            r = np.array([x["arms"][sname][arm]["ret"] for x in rows])
            dd = np.array([x["arms"][sname][arm]["dd"] for x in rows])
            summary[sname][arm] = dict(mean_ret=float(r.mean()),
                                       mean_dd=float(dd.mean()),
                                       median_ret=float(np.median(r)))
            print(f"{sname:7s} {arm:8s} ret {100*r.mean():+7.2f}% "
                  f"med {100*np.median(r):+7.2f}% DD {100*dd.mean():7.2f}%")
        hr = np.array([x["hold"]["ret"] for x in rows])
        hd = np.array([x["hold"]["dd"] for x in rows])
        print(f"{'hold':7s} {'':8s} ret {100*hr.mean():+7.2f}% "
              f"DD {100*hd.mean():7.2f}%")
        # paired diffs vs T0
        summary[sname]["vs_T0"] = {}
        for arm in ARMS[1:]:
            ddd = np.array([x["arms"][sname][arm]["dd"]
                            - x["arms"][sname]["T0"]["dd"] for x in rows])
            dr = np.array([x["arms"][sname][arm]["ret"]
                           - x["arms"][sname]["T0"]["ret"] for x in rows])
            summary[sname]["vs_T0"][arm] = dict(
                dd_diff=float(ddd.mean()), dd_ci=boot_ci(ddd),
                ret_diff=float(dr.mean()), ret_ci=boot_ci(dr))
            print(f"  {arm} vs T0: DD {100*ddd.mean():+.2f}pp "
                  f"CI[{100*boot_ci(ddd)[0]:+.2f},{100*boot_ci(ddd)[1]:+.2f}] "
                  f"ret {100*dr.mean():+.2f}pp")

    # ext9 tercile buckets: differentiation
    ext = np.array([r["ext9"] for r in rows])
    q1, q2 = np.percentile(ext, [33.3, 66.7])
    summary["ext9_terciles"] = [float(q1), float(q2)]
    summary["ext9_stats"] = dict(mean=float(ext.mean()),
                                 median=float(np.median(ext)),
                                 p10=float(np.percentile(ext, 10)),
                                 p90=float(np.percentile(ext, 90)))
    print(f"\next9 at trigger: mean {100*ext.mean():+.1f}% "
          f"med {100*np.median(ext):+.1f}% terciles "
          f"{100*q1:+.1f}% / {100*q2:+.1f}%")
    buckets = []
    for lo, hi, label in [(-9, q1, "low"), (q1, q2, "mid"), (q2, 9, "high")]:
        sel = [r for r in rows if lo <= r["ext9"] < hi] if label != "high" \
            else [r for r in rows if r["ext9"] >= q2]
        b = dict(label=label, n=len(sel),
                 ext9_mean=float(np.mean([r["ext9"] for r in sel])),
                 hold_ret=float(np.mean([r["hold"]["ret"] for r in sel])),
                 hold_dd=float(np.mean([r["hold"]["dd"] for r in sel])))
        for sname in STRUCTS:
            b[sname] = dict(
                dd_benefit=float(np.mean(
                    [r["arms"][sname]["T0"]["dd"] - r["hold"]["dd"]
                     for r in sel])),
                ret_delta=float(np.mean(
                    [r["arms"][sname]["T0"]["ret"] - r["hold"]["ret"]
                     for r in sel])))
        b["weekly_minus_long_dd"] = b["weekly"]["dd_benefit"] \
            - b["long"]["dd_benefit"]
        buckets.append(b)
        print(f"bucket {label:4s} n={b['n']} ext9 {100*b['ext9_mean']:+.1f}% "
              f"hold ret {100*b['hold_ret']:+.1f}% dd {100*b['hold_dd']:.1f}% | "
              f"weekly DDben {100*b['weekly']['dd_benefit']:+.2f}pp "
              f"long DDben {100*b['long']['dd_benefit']:+.2f}pp "
              f"wk-long {100*b['weekly_minus_long_dd']:+.2f}pp")
    summary["buckets"] = buckets

    # bars
    bars = {}
    for arm in ["EXTTHR", "CONFIRM"]:
        ok_any, worse_other = False, False
        for sname in STRUCTS:
            v = summary[sname]["vs_T0"][arm]
            if v["dd_ci"][0] > 0 and v["ret_diff"] >= -0.02:
                ok_any = True
            if v["dd_diff"] < 0 and v["dd_ci"][1] < 0:
                worse_other = True
        bars[arm] = bool(ok_any and not worse_other)
    headroom = {s: summary[s]["vs_T0"]["MAXEXT5"]["dd_diff"] for s in STRUCTS}
    bars["headroom_pp"] = {s: float(100 * v) for s, v in headroom.items()}
    diff = buckets[2]["weekly_minus_long_dd"] - buckets[0]["weekly_minus_long_dd"]
    bars["differentiation_pp"] = float(100 * diff)
    bars["bar1_timing"] = bool(any(bars[a] for a in ["EXTTHR", "CONFIRM"]))
    bars["bar3_differentiation"] = bool(diff >= 0.02)
    summary["bars"] = bars
    print("\nBARS", json.dumps(bars, indent=1))
    out = dict(summary=summary, rows=rows)
    (pathlib.Path(__file__).parent / "summary.json").write_text(
        json.dumps(out, indent=1))
    print("written summary.json")


if __name__ == "__main__":
    main()
