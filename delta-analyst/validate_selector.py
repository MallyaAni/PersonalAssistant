#!/usr/bin/env python3
"""Validate the structure selector on historical trigger episodes.

59 strength events from Tests #107/#109 (results_raw.json in
test-107/ + test-109/): state at trigger = dist to support, room
to resistance, ret5, ATM IV (real cached chain), skew. For each
event the selector picks a structure from the full grid
(7d..3yr x -10..-40% x sleeve 30/50) conditioned on that state.
Realized outcome: simulate the picked structure (and the fixed
template: -20% strike, 365d, 50% sleeve — midpoint of the old
-20/-30%, 1-2yr, 30-50% template) on the actual forward price
path (Yahoo daily closes, 252 sessions), premium at modeled mid
from event ATM IV, roll-while-trigger-persists, assignment/rebuy
mechanics identical to selector.simulate. Compare vs Hold:
return, maxDD, and the selector score components realized.

Caveats: modeled premium (no LEAPS/weekly quotes in cache),
grade/catalyst unknown per event (neutral), 252-session horizon
(3yr structures marked, not expired).
"""
import datetime, json, pathlib, sys, urllib.request
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import selector as S

BASE = pathlib.Path(__file__).parent.parent
CACHE = pathlib.Path("/tmp/dra-price-cache"); CACHE.mkdir(exist_ok=True)


def fetch_closes(sym):
    f = CACHE / f"{sym}.json"
    if f.exists():
        return json.loads(f.read_text())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?range=10y&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    res = d["chart"]["result"][0]
    ts, closes = res["timestamp"], res["indicators"]["quote"][0]["close"]
    out = [[datetime.datetime.utcfromtimestamp(t).date().isoformat(), c]
           for t, c in zip(ts, closes) if c is not None]
    f.write_text(json.dumps(out))
    return out


def realized(ev, closes, expiry, strike, sleeve):
    """252-session realized wealth path per 100 start."""
    dates = [c[0] for c in closes]
    try:
        i = dates.index(ev["date"])
    except ValueError:
        i = min(range(len(dates)), key=lambda j: abs(
            (datetime.date.fromisoformat(dates[j])
             - datetime.date.fromisoformat(ev["date"])).days))
    fwd = [c[1] for c in closes[i:i + 253]]
    if len(fwd) < 200:
        return None
    spot = fwd[0]
    norm = np.array(fwd) / spot * 100.0
    price = np.empty((1, S.STEPS + 1))
    price[0, :len(norm)] = norm
    price[0, len(norm):] = norm[-1]     # pad flat past data end
    sigma = max((ev["atm_iv"] or 0.575) / 1.15, 0.15)
    iv = S.iv_path(price, sigma, 1.15)
    floor = 100.0 / (1 + ev["dist"]) * 1.10
    res = S.simulate(price, iv, strike, expiry, sleeve,
                     trigger_floor=floor)
    w = res["wealth"][0] / 100.0
    hold = price[0]
    return dict(
        ret252=float(w[252] / 100 - 1), hold_ret252=float(hold[252] / 100 - 1),
        dd252=float(S.maxdd(w[None, :253])[0]),
        hold_dd252=float(S.maxdd(hold[None, :253])[0]),
        assigned=res["assigned_rate"], rolls=res["mean_rolls"])


def main(n_paths=1500):
    ev107 = {(e["sym"], e["date"]): e for e in
             json.loads((BASE / "test-107/results_raw.json").read_text())["events"]}
    ev109 = json.loads((BASE / "test-109/results_raw.json").read_text())["events"]
    rows = []
    for e in ev109:
        ctx = ev107.get((e["sym"], e["date"]), {})
        ev = dict(sym=e["sym"], date=e["date"], atm_iv=e["atm_iv"],
                  dist=ctx.get("dist", 0.15), room=ctx.get("room"),
                  ret5=ctx.get("ret5"))
        state = dict(spot=e["spot"], dist_to_support=ev["dist"],
                     room_to_resistance=ev["room"],
                     rv60=max((e["atm_iv"] or 0.575) / 1.15, 0.15),
                     grade=None, catalyst_days=None)
        pick = S.select(state, n_paths=n_paths)["best"]
        closes = fetch_closes(e["sym"])
        got = realized(ev, closes, pick["expiry_days"],
                       pick["strike_dist"], pick["sleeve"])
        tmpl = realized(ev, closes, 365, -0.20, 0.50)
        if got is None or tmpl is None:
            print(e["sym"], e["date"], "insufficient forward data")
            continue
        rows.append(dict(sym=e["sym"], date=e["date"],
                         pick={k: pick[k] for k in
                               ("expiry_days", "strike_dist", "sleeve",
                                "score")},
                         selector=got, template=tmpl))
        print(f"{e['sym']:6s} {e['date']} pick {pick['expiry_days']:>4}d "
              f"K{pick['strike_dist']*100:+.0f}% s{int(pick['sleeve']*100)} "
              f"ret {got['ret252']*100:+6.1f}% dd {got['dd252']*100:6.1f}% | "
              f"tmpl ret {tmpl['ret252']*100:+6.1f}% dd {tmpl['dd252']*100:6.1f}% | "
              f"hold ret {got['hold_ret252']*100:+6.1f}% dd {got['hold_dd252']*100:6.1f}%",
              flush=True)
    def agg(key, field):
        return float(np.mean([r[key][field] for r in rows]))
    summary = dict(
        n=len(rows),
        selector=dict(ret252=agg("selector", "ret252"),
                      dd252=agg("selector", "dd252")),
        template=dict(ret252=agg("template", "ret252"),
                      dd252=agg("template", "dd252")),
        hold=dict(ret252=agg("selector", "hold_ret252"),
                  dd252=agg("selector", "hold_dd252")),
        pick_expiry_counts={str(e): sum(1 for r in rows
                                        if r["pick"]["expiry_days"] == e)
                            for e in S.EXPIRIES},
        pick_strike_counts={str(k): sum(1 for r in rows
                                        if r["pick"]["strike_dist"] == k)
                            for k in S.STRIKES},
        selector_beats_template_dd=float(np.mean(
            [r["selector"]["dd252"] > r["template"]["dd252"] for r in rows])),
        selector_beats_template_ret=float(np.mean(
            [r["selector"]["ret252"] > r["template"]["ret252"] for r in rows])),
    )
    out = dict(summary=summary, rows=rows)
    (BASE / "delta-analyst" / "validation-results.json").write_text(
        json.dumps(out, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1500)
