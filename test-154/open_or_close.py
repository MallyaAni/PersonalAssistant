#!/usr/bin/env python3
"""Test #154, the two rules that daily bars can judge: buy at the close, and buy at the close only after a gap up.

  python3 open_or_close.py --archive DIR --letters ../test-151/letters.csv.gz --out DIR

Ungraded companies, January 2010 to March 2017, about 900 a day, including companies that later failed.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-152"))
import entries as e  # noqa: E402
import when_to_buy as w  # noqa: E402


def cells(t):
    """Saved by buying at the close, in typical daily ranges and in %, the opening gap, and which stock-days count."""
    close, open_, low = t["close"], t["open"], t["low"]
    high = 3 * t["typical"] - low - close
    prior = e.lagged(close)
    with np.errstate(all="ignore"):
        span = (np.maximum(high, prior) - np.minimum(low, prior)) / prior
        atr = e.lagged(e.rolling(np.where(span < 1, span, np.nan), 14, "mean", 10))
        pct = 100 * (open_ / close - 1)
        gap = (open_ / prior - 1) / atr
    ok = t["listed"] & np.isfinite(atr) & (atr > 0.002) & np.isfinite(pct) & np.isfinite(gap) & (np.abs(pct) < 60) & (np.abs(open_ / prior - 1) < 0.6)
    ok &= ((t["index"] >= e.START))[:, None]
    return pct / (100 * atr), pct, gap, atr, ok


def summary(units, pct, atr, ok, take, dates):
    """take: which stock-days wait for the close; the rest buy at the open and save nothing."""
    mine = w.by_day(np.where(take, units, 0.0), ok)
    keep = np.isfinite(mine)
    half = np.arange(len(mine)) < np.median(np.where(keep)[0])
    wild = np.zeros(ok.shape, bool)
    for d in np.where(keep)[0]:
        wild[d] = ok[d] & (atr[d] >= np.quantile(atr[d][ok[d]], 2 / 3))
    fired = np.array([units[d][ok[d] & take[d]].mean() if (ok[d] & take[d]).sum() >= 10 else np.nan for d in range(len(mine))])
    out = {"days": int(keep.sum()), "stock_days": int(ok.sum()), "share_waiting": float(np.mean(take[ok])),
           "vs_open": float(np.nanmean(mine)), "vs_open_t": w.tstat(mine), "vs_open_pct": float(np.nanmean(w.by_day(np.where(take, pct, 0.0), ok))),
           "when_waiting": float(np.nanmean(fired)), "when_waiting_t": w.tstat(fired),
           "first_half": float(np.nanmean(mine[half])), "second_half": float(np.nanmean(mine[~half])),
           "wild_third": float(np.nanmean(w.by_day(np.where(take, units, 0.0), wild))),
           "wild_third_pct": float(np.nanmean(w.by_day(np.where(take, pct, 0.0), wild))),
           "by_year": {str(y): float(np.nanmean(mine[dates.year == y])) for y in sorted(set(dates.year[keep]))}}
    out["pass"] = bool(out["vs_open"] >= w.BAR_SIZE and out["vs_open_t"] >= w.BAR_T and out["first_half"] > 0
                       and out["second_half"] > 0 and out["wild_third"] > 0)
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--archive", required=True)
    a.add_argument("--letters", required=True)
    a.add_argument("--out", required=True)
    x = a.parse_args()
    t = e.table(x.archive, x.letters)
    units, pct, gap, atr, ok = cells(t)
    # check: with the day's direction flipped at random the saving must vanish
    r = np.random.default_rng(1)
    blank = summary(units * r.choice([-1, 1], len(units))[:, None], pct, atr, ok, np.ones(ok.shape, bool), t["index"])
    print(f"check, days flipped at random: {blank['vs_open']:+.3f} (t {blank['vs_open_t']:+.1f})")
    out = {"close": summary(units, pct, atr, ok, np.ones(ok.shape, bool), t["index"]),
           "gap rule": summary(units, pct, atr, ok, gap >= w.STRETCH, t["index"])}
    json.dump(out, open(f"{x.out}/results-daily.json", "w"), indent=1)
    for k, v in out.items():
        print(k, json.dumps({a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()}))


if __name__ == "__main__":
    main()
