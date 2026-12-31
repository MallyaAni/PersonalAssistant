#!/usr/bin/env python3
"""Test #156, part C: is the gap pattern only in the opening print, or is it still there at 09:35?

  python3 first_minutes.py selftest
  python3 first_minutes.py run --sample yahoo-names.npz --out DIR

Reads the five-minute samples built by test-154/samples.py. For stocks that opened well above or below the market in their
own daily ranges, shows what waiting saves, measured from the opening print and from 09:35, to 10:15, 11:30 and 15:55,
beyond what the day's average stock did over the same minutes.
"""
import argparse
import json
import os
import sys
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-154"))
import when_to_buy as w  # noqa: E402

warnings.filterwarnings("ignore")
GAP, STARTS, STOPS = 0.25, {"opening print": 0, "09:35": 1}, {"10:15": 9, "11:30": 24, "15:55": 77}


def measure(s):
    ok = w.usable(s)
    gap = np.where(ok, (s["open"][:, 0] / s["prior_close"] - 1) / s["atr"], np.nan)
    own = gap - np.nanmedian(gap, axis=1)[:, None]
    out = {"stock_days": int(ok.sum()), "days": int((ok.sum(axis=1) >= 20).sum()), "typical_range_pct": float(100 * np.nanmedian(s["atr"][ok]))}
    for side, pick in (("gap up", ok & (own >= GAP)), ("gap down", ok & (own <= -GAP))):
        out[side] = {"events": int(pick.sum())}
        for a, i in STARTS.items():
            for b, j in STOPS.items():
                pct = 100 * (1 - s["open"][:, j] / s["open"][:, i])
                units = pct / (100 * s["atr"])
                day = np.nanmean(np.where(ok, units, np.nan), axis=1)
                x = np.array([np.mean(units[d][pick[d]]) - day[d] if pick[d].sum() >= 3 else np.nan for d in range(len(units))])
                p = np.array([np.mean(pct[d][pick[d]]) if pick[d].sum() >= 3 else np.nan for d in range(len(units))])
                out[side][f"{a} to {b}"] = {"ranges_beyond_the_day": float(np.nanmean(x)), "t": w.tstat(x), "pct_paid": float(np.nanmean(p)), "days": int(np.isfinite(x).sum())}
    g, d = out["gap up"], out["gap down"]
    out["still there from the opening print"] = bool(g["opening print to 15:55"]["t"] >= 2 and d["opening print to 15:55"]["t"] <= -2)
    out["still there from 09:35"] = bool(g["09:35 to 15:55"]["t"] >= 2 and d["09:35 to 15:55"]["t"] <= -2)
    return out


def selftest():
    def tweak(seed, bad_print=0.0, fade=0.0):
        s = w.walk(60, 700, seed)
        gap = np.log(s["open"][:, 0] / s["prior_close"])
        if bad_print:                                                        # the first print overshoots; every later price is right
            s["open"][:, 0] = s["prior_close"] * np.exp(gap * (1 + bad_print))
        if fade:                                                             # a slow giveback through the whole day
            give = np.exp(-fade * gap[:, None, :] * np.linspace(0, 1, w.BARS)[None, :, None])
            for k in ("open", "high", "low", "close"):
                s[k] = s[k] * give
        return s
    say = lambda o: f"print {o['still there from the opening print']}, 09:35 {o['still there from 09:35']}"       # noqa: E731
    flat, print_only, slow = measure(tweak(1)), measure(tweak(2, bad_print=0.3)), measure(tweak(3, fade=0.3))
    print("no pattern:", say(flat), "| bad opening print only:", say(print_only), "| slow giveback:", say(slow))
    assert not flat["still there from the opening print"] and not flat["still there from 09:35"]
    assert print_only["still there from the opening print"] and not print_only["still there from 09:35"]
    assert slow["still there from the opening print"] and slow["still there from 09:35"]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "run"])
    a.add_argument("--sample")
    a.add_argument("--out")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    s = w.load(x.sample)
    tag = os.path.splitext(os.path.basename(x.sample))[0]
    out = measure({k: v for k, v in s.items() if k not in ("days", "names")})
    json.dump(out, open(f"{x.out}/first-minutes-{tag}.json", "w"), indent=1)
    print(tag, out["stock_days"], "stock-days,", out["days"], "days, typical range %.1f%%" % out["typical_range_pct"])
    for side in ("gap up", "gap down"):
        print(side, out[side]["events"], "events; waiting saves, beyond the day's average stock (daily ranges) | paid (%)")
        for k, v in out[side].items():
            if isinstance(v, dict):
                print(f"   {k:26s} {v['ranges_beyond_the_day']:+.3f} (t {v['t']:+.1f}) | {v['pct_paid']:+.2f}%")
    print("still there from the opening print:", out["still there from the opening print"], "; from 09:35:", out["still there from 09:35"])
    return None


if __name__ == "__main__":
    main()
