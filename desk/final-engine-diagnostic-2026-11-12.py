#!/usr/bin/env python3
"""Funnel diagnostic for the final-engine run (NOT part of the
registered run): decomposes rule-3 legs inside registered windows,
measures the streak-start -> first-confirmation lag distribution, and
cross-checks #61's published episode entries against the engine's
window rule. Read-only; changes nothing."""
import importlib.util
import json

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location(
    "eng", "final-engine-backtest-2026-11-12.py")
eng = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eng)

WS, WIDX = eng.WIN_SESSIONS, eng.WIDX
chassis = eng.Chassis33()
cal = chassis.make_cal(eng.WIN_END)
sig_e1 = chassis.build_signal(cal)
riskon = {d.strftime("%Y-%m-%d"): bool(sig_e1.loc[d]) for d in cal}

# ---- machinery sanity: TL_SIG base rate over the whole universe ----
tl_days = sum(1 for v in eng.TL_SIG.values() if v)
print(f"TL_SIG true (ticker,bar) pairs: {tl_days} of {len(eng.TL_SIG)}")

# ---- leg decomposition over registered windows -------------------
legs = {"wdays": 0, "rankable": 0, "tl": 0, "conf": 0, "wk": 0, "qq": 0,
        "pricerules": 0, "pricerules_riskon": 0, "pricerules_riskon_guardok": 0}
first_conf_lag = {}   # (ticker, streak_start) -> sessions from window open
for w in eng.WINDOWS:
    t = w["ticker"]
    for i in range(w["open_i"], w["close_i"] + 1):
        d = WS[i]
        legs["wdays"] += 1
        if not w["rankable"]:
            continue
        legs["rankable"] += 1
        idx = eng.BAR_IDX[t].get(d)
        if idx is None:
            continue
        tl = eng.TL_SIG[(t, idx)]
        cf = int(eng.COND[t]["conf"][idx]) >= 2
        wk = bool(eng.COND[t]["weekly_ok"][idx])
        qq = eng.QQQ_GATE.get(d, False)
        legs["tl"] += int(tl); legs["conf"] += int(cf)
        legs["wk"] += int(wk); legs["qq"] += int(qq)
        if tl and cf and wk and qq:
            legs["pricerules"] += 1
            if (t, w["streak_start"]) not in first_conf_lag:
                first_conf_lag[(t, w["streak_start"])] = i - w["open_i"] + 1
            if riskon.get(d, False):
                legs["pricerules_riskon"] += 1
                if not eng.guard_blocked(d):
                    legs["pricerules_riskon_guardok"] += 1
print("window-day leg decomposition (rankable windows only for legs):")
print(json.dumps(legs, indent=1))

# ---- lag from STREAK start to first price-rule day (no window cap) -
lags = []
for st in eng.STREAKS:
    t, s0 = st["ticker"], st["start"]
    if s0 not in WIDX or not st["rankable"]:
        continue
    i0 = WIDX[s0]
    found = None
    for i in range(i0, len(WS)):
        d = WS[i]
        idx = eng.BAR_IDX[t].get(d)
        if idx is None:
            continue
        ok, _ = eng.entry_conditions(t, idx)
        if ok:
            found = i - i0 + 1
            break
    lags.append(found)
lags_hit = [x for x in lags if x is not None]
print(f"streaks rankable with any later price-rule day: {len(lags_hit)}"
      f" of {len(lags)}; lag (sessions from streak start): "
      f"median {np.median(lags_hit) if lags_hit else None}, "
      f"share <=20: {np.mean([x <= 20 for x in lags_hit]):.2%}, "
      f"share <=60: {np.mean([x <= 60 for x in lags_hit]):.2%}")

# ---- #61 cross-check: its entries vs the 20-session window ---------
for variant in ["X", "Y"]:
    eps = pd.read_csv(f"combined-swing-backtest/episodes_{variant}.csv")
    inside = 0
    rows = []
    for _, e in eps.iterrows():
        if e["streak_start"] in WIDX and e["entry_date"] in WIDX:
            lag = WIDX[e["entry_date"]] - WIDX[e["streak_start"]] + 1
            rows.append((e["ticker"], e["streak_start"], e["entry_date"], lag))
            inside += int(lag <= 20)
    print(f"#61 variant {variant}: {len(eps)} episodes; entry lag from "
          f"streak start <=20 sessions for {inside}; lags: "
          f"{sorted(r[3] for r in rows)}")
