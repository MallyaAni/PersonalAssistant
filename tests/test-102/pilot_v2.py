"""Test #102 pilot v2 (A12): 1000-share normalisation, Arm C margin sizing,
zero-volume fill policy + sensitivity. CACHE ONLY (no key, no network).
Marks: cached contract hist > cached chain quote (<=7d) > BS (counted).
Mechanics only, NOT a verdict."""
import datetime, json, math, pathlib, sys
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from greeks import greeks, iv_from_quote

BASE = pathlib.Path(__file__).parent
CACHE = BASE / "cache"; DATA = BASE.parent / "data"; R = 0.04
NORM = 1000.0; TRIM = 150.0

def prices(sym):
    df = pd.read_csv(DATA / "prices" / f"{sym}.csv", parse_dates=["Date"])
    return df.set_index("Date")["Close"].sort_index()

def norm_chain(df):
    cols = {c.lower(): c for c in df.columns}
    def pick(*names):
        for n in names:
            if n in cols: return cols[n]
        return None
    out = pd.DataFrame({
        "exp": pd.to_datetime(df[pick("expiration", "exp")]).dt.date,
        "strike": df[pick("strike")].astype(float),
        "right": df[pick("right")].astype(str).str.upper().str[0],
        "bid": df[pick("bid")].astype(float), "ask": df[pick("ask")].astype(float),
        "volume": df[pick("volume")].astype(float) if pick("volume") else 0.0})
    return out

_chain_cache = {}
def chain(sym, date):
    f = CACHE / f"chain_{sym}_{date}.csv"
    if not f.exists(): return None
    if f.name not in _chain_cache: _chain_cache[f.name] = norm_chain(pd.read_csv(f))
    return _chain_cache[f.name]

# mark index: (sym, exp, strike, right) -> sorted [(date, bid, ask)] from cached chains+hists
_mark_idx = None
def mark_index():
    global _mark_idx
    if _mark_idx is not None: return _mark_idx
    idx = {}
    for f in CACHE.glob("chain_*.csv"):
        sym, date = f.stem.split("_")[1], f.stem.split("_")[2]
        ch = chain(sym, date)
        d = datetime.date.fromisoformat(date)
        for r in ch.itertuples():
            idx.setdefault((sym, r.exp, r.strike, r.right), []).append((d, r.bid, r.ask))
    for f in CACHE.glob("hist_*.csv"):
        parts = f.stem.split("_"); sym, exp, strike, right = parts[1], parts[2], float(parts[3]), parts[4][0]
        df = pd.read_csv(f); ch = norm_chain(df)
        dates = pd.to_datetime(df[[c for c in df.columns if c.lower() in ("date", "timestamp", "created")][0]], utc=True).dt.date
        for d, r in zip(dates, ch.itertuples()):
            idx.setdefault((sym, datetime.date.fromisoformat(exp), strike, right), []).append((d, r.bid, r.ask))
    for k in idx: idx[k] = sorted(set(idx[k]))
    _mark_idx = idx; return idx

def quote_on(sym, exp, strike, right, date, max_age=7):
    rows = mark_index().get((sym, exp, strike, right), [])
    cand = [x for x in rows if x[0] <= date and (date - x[0]).days <= max_age]
    return cand[-1] if cand else None

def atm_iv(ch, spot, date):
    ch = ch.copy(); ch["dte"] = [(e - date).days for e in ch["exp"]]
    ch = ch[(ch.dte >= 21) & (ch.dte <= 45)]
    if ch.empty: return None
    exp = min(ch.exp.unique(), key=lambda e: abs((e - date).days - 35))
    sub = ch[(ch.exp == exp) & (ch.bid > 0)]
    if sub.empty: return None
    row = sub.iloc[(sub.strike - spot).abs().argsort()[:1]].iloc[0]
    q = iv_from_quote(row.bid, row.ask, spot, row.strike, max((exp - date).days, 1) / 365, R, row.right)
    return q["iv"] if q else None

def pick_contract(ch, spot, date, right, allow_zero_vol=False, target_delta=0.30):
    ch = ch.copy(); ch["dte"] = [(e - date).days for e in ch["exp"]]
    ch = ch[(ch.right == right) & (ch.dte >= 21) & (ch.dte <= 45) & (ch.bid > 0)]
    if not allow_zero_vol: ch = ch[ch.volume > 0]  # A12 fill policy
    mid = (ch.bid + ch.ask) / 2
    ch = ch[(ch.ask - ch.bid) <= [max(0.25 * m, 0.10) for m in mid]]  # A7
    if ch.empty: return None
    exp = min(ch.exp.unique(), key=lambda e: (abs((e - date).days - 35), -(e - date).days))
    best = None
    for row in ch[ch.exp == exp].itertuples():
        T = max((exp - date).days, 1) / 365
        q = iv_from_quote(row.bid, row.ask, spot, row.strike, T, R, right)
        if not q: continue
        g = greeks(spot, row.strike, T, R, q["iv"], right)
        if abs(g["gamma"]) > 0.05: continue
        score = abs(abs(g["delta"]) - target_delta)
        cand = dict(exp=exp, strike=float(row.strike), right=right, bid=float(row.bid),
                    ask=float(row.ask), volume=float(row.volume), iv=q["iv"], **g)
        if best is None or score < best[0] - 0.05 or (
                score <= best[0] + 0.05 and abs(g["theta"]) / max(abs(g["delta"]), 1e-9) >
                abs(best[1]["theta"]) / max(abs(best[1]["delta"]), 1e-9)):
            best = (score, cand)
    return best[1] if best else None

class Arm:
    def __init__(self, name, spot):
        self.name = name; self.shares = NORM; self.cash = 0.0; self.opts = []
        self.start_value = NORM * spot; self.path = []; self.premium = 0.0
        self.switches = 0; self.assigned = 0; self.called = 0; self.ledger = []
        self.bs_marks = 0; self.chain_marks = 0; self.no_trade = 0; self.collateral = None
    def sell_stock(self, n, px):
        self.shares -= n; self.cash += n * px * (1 - 0.00075); self.ledger.append(("sell_stock", n, px))
    def buy_stock(self, n, px):
        self.shares += n; self.cash -= n * px * (1 + 0.00075); self.ledger.append(("buy_stock", n, px))
    def sell_opt(self, c, contracts):
        self.cash += c["bid"] * 100 * contracts - 0.65 * contracts
        self.premium += c["bid"] * 100 * contracts
        self.opts.append({**c, "contracts": -contracts})
        self.ledger.append(("sell_opt", c["right"], c["strike"], str(c["exp"]), contracts, c["bid"], c["volume"]))
    def buy_opt(self, o, ask):
        n = abs(o["contracts"]); self.cash -= ask * 100 * n + 0.65 * n
        self.ledger.append(("buy_opt", o["right"], o["strike"], str(o["exp"]), n, ask))
        self.opts.remove(o)
    def delta_eq(self, spot, date):
        d = self.shares
        for o in self.opts:
            T = max((o["exp"] - date).days, 0) / 365
            d += o["contracts"] * 100 * greeks(spot, o["strike"], T, R, o.get("iv", 0.5), o["right"])["delta"]
        return d

def mark(arm, sym, date, spot):
    for o in list(arm.opts):
        if date >= o["exp"]:
            if o["right"] == "C" and spot > o["strike"]:
                n = min(arm.shares, abs(o["contracts"]) * 100)
                arm.shares -= n; arm.cash += n * o["strike"]; arm.called += 1
            elif o["right"] == "P" and spot < o["strike"]:
                n = abs(o["contracts"]) * 100
                arm.shares += n; arm.cash -= n * o["strike"]; arm.assigned += 1
            arm.opts.remove(o)
    val = arm.cash + arm.shares * spot
    for o in arm.opts:
        q = quote_on(sym, o["exp"], o.get("strike_raw", o["strike"]), o["right"], date)
        if q and q[2] > 0:
            mid = (q[1] + q[2]) / 2 / o.get("split_f", 1); arm.chain_marks += 1
        else:
            T = max((o["exp"] - date).days, 0) / 365
            mid = greeks(spot, o["strike"], T, R, o.get("iv", 0.5), o["right"])["price"]
            arm.bs_marks += 1
        val += o["contracts"] * 100 * mid
    arm.path.append((str(date), val)); return val

def sell_puts(arm, put, cut_eq, spot):
    """A12: n by delta target, cash-secure vs total position value."""
    n = max(1, round((cut_eq / 2) / (100 * abs(put["delta"]))))
    while n > 0 and put["strike"] * 100 * n > NORM * spot: n -= 1
    arm.collateral = put["strike"] * 100 * n
    if n > 0: arm.sell_opt(put, n)
    else: arm.no_trade += 1
    return n

def run_event(sym, trigger, px, vix, seed, allow_zero_vol):
    idx = px.index.get_loc(trigger); exec_i = idx + 1
    if exec_i + 60 >= len(px): return {"sym": sym, "trigger": str(trigger.date()), "excluded": "window"}
    exec_date = px.index[exec_i].date(); spot = float(px.iloc[exec_i])
    ch = chain(sym, exec_date)
    if ch is None: return {"sym": sym, "trigger": str(trigger.date()), "excluded": "chain not cached"}
    iv_now = atm_iv(ch, spot, exec_date)
    trailing = seed[seed.date < pd.Timestamp(exec_date)].tail(52)
    iv_pct = float((trailing.iv < iv_now).mean() * 100) if iv_now and len(trailing) >= 20 else None
    rv20 = float(px.iloc[exec_i - 20:exec_i].pct_change().std() * math.sqrt(252))
    cut_eq = 150 * min(max(rv20 / 0.40, 0.7), 1.8)  # A10 x10 (A12)
    v = float(vix.asof(px.index[idx])) if len(vix) else None
    v5 = float(vix.asof(px.index[idx - 5])) if idx >= 5 and len(vix) else None
    crash = v is not None and (v >= 30 or (v >= 25 and v5 and v / v5 - 1 >= 0.20))
    gate = 40 if (v is not None and 20 <= v < 30) else (65 if (v is not None and v < 15) else 50)
    if crash: cut_eq = 250.0
    arms = {n: Arm(n, spot) for n in ["A", "B", "C", "D", "Hold"]}
    arms["A"].sell_stock(TRIM, spot)
    call = pick_contract(ch, spot, exec_date, "C", allow_zero_vol)
    put = pick_contract(ch, spot, exec_date, "P", allow_zero_vol)
    if call:
        n = min(max(1, round(cut_eq / (100 * abs(call["delta"])))), int(NORM // 100))
        arms["B"].sell_opt(call, n)
        arms["B"].delta_shortfall = cut_eq - 100 * abs(call["delta"]) * n
    else:
        arms["B"].sell_stock(TRIM, spot); arms["B"].no_trade += 1
    arms["C"].sell_stock(TRIM, spot)
    if put: sell_puts(arms["C"], put, cut_eq, spot)
    else: arms["C"].no_trade += 1
    d = arms["D"]; choice = "A"; mean20 = float(px.iloc[exec_i - 20:exec_i].mean())
    if iv_pct is not None and iv_pct >= gate:
        if spot >= mean20 and call: choice = "B"
        elif spot < mean20 and put and not crash: choice = "C"
        elif call: choice = "B"
    if choice == "B" and call:
        d.sell_opt(call, min(max(1, round(cut_eq / (100 * abs(call["delta"])))), 10))
    elif choice == "C" and put:
        d.sell_stock(TRIM, spot); sell_puts(d, put, cut_eq, spot)
    else:
        d.sell_stock(TRIM, spot)
    d.state = "trimmed"; d.last_switch = 0
    for j in range(61):
        i = exec_i + j; date = px.index[i].date(); s = float(px.iloc[i])
        for a in arms.values(): mark(a, sym, date, s)
        if j == 60: break
        if d.switches < 4 and j - d.last_switch >= 5 and j > 0:
            m20 = float(px.iloc[i - 20:i].mean()); atr = float(px.iloc[i - 14:i].diff().abs().mean())
            deq = d.delta_eq(s, date)
            restore = d.state == "trimmed" and s >= m20 + 0.5 * atr and deq <= 950
            recut = d.state == "restored" and s <= m20 - 0.5 * atr and deq >= 900
            if restore or recut:
                ns = float(px.iloc[i + 1])
                if restore:
                    for o in list(d.opts):
                        q = quote_on(sym, o["exp"], o.get("strike_raw", o["strike"]), o["right"], date)
                        d.buy_opt(o, q[2] if q and q[2] > 0 else o["ask"])
                    if d.shares < NORM: d.buy_stock(NORM - d.shares, ns)
                    d.state = "restored"
                else:
                    if d.shares > NORM - TRIM: d.sell_stock(d.shares - (NORM - TRIM), ns)
                    d.state = "trimmed"
                d.switches += 1; d.last_switch = j
    out = {"sym": sym, "trigger": str(trigger.date()), "exec": str(exec_date), "spot": spot,
           "iv": iv_now, "iv_pct": iv_pct, "rv20": rv20, "cut_eq": cut_eq, "vix": v,
           "crash": crash, "choice_D": choice,
           "call": {k: call[k] for k in ("strike", "bid", "ask", "volume", "delta")} | {"exp": str(call["exp"])} if call else None,
           "put": {k: put[k] for k in ("strike", "bid", "ask", "volume", "delta")} | {"exp": str(put["exp"])} if put else None,
           "arms": {}}
    for n, a in arms.items():
        vals = [x for _, x in a.path]; peak, mdd = vals[0], 0.0
        for x in vals: peak = max(peak, x); mdd = min(mdd, x / peak - 1)
        # A6 accounting: premium reconciles to ledger; ret reconciles to path
        prem_ledger = sum(e[5] * 100 * e[4] for e in a.ledger if e[0] == "sell_opt")
        out["arms"][n] = {"ret60": vals[-1] / a.start_value - 1, "maxdd": mdd, "premium": a.premium,
            "premium_ledger_diff": abs(prem_ledger - a.premium), "switches": a.switches,
            "assigned": a.assigned, "called": a.called, "bs_marks": a.bs_marks,
            "chain_marks": a.chain_marks, "no_trade": a.no_trade, "collateral": a.collateral,
            "delta_shortfall": getattr(a, "delta_shortfall", None), "ledger": a.ledger, "final": vals[-1]}
    return out

def run(allow_zero_vol):
    vix = pd.read_csv(DATA / "vix_close.csv", parse_dates=["Date"]).set_index("Date")["VIX_close"]
    results = []
    for sym in ["IREN", "SNDK"]:
        px = prices(sym); seed = pd.read_csv(CACHE / f"ivseed_{sym}.csv", parse_dates=["date"])
        for y in [2024, 2025]:
            for qm in [1, 4, 7, 10]:
                cand = px.index[(px.index.year == y) & (px.index.month == qm)]
                if len(cand) == 0:
                    results.append({"sym": sym, "trigger": f"{y}Q{(qm-1)//3+1}", "excluded": "no price history"})
                    continue
                results.append(run_event(sym, cand[0], px, vix, seed, allow_zero_vol))
    return results

def summarise(results, label):
    ok = [r for r in results if "arms" in r]
    print(f"\n{label}: events {len(ok)} excluded {len(results)-len(ok)}")
    s = {}
    for n in ["A", "B", "C", "D", "Hold"]:
        rets = [r["arms"][n]["ret60"] for r in ok]; dds = [r["arms"][n]["maxdd"] for r in ok]
        s[n] = {"mean_ret60": sum(rets) / len(rets), "mean_maxdd": sum(dds) / len(dds),
                "premium_total": sum(r["arms"][n]["premium"] for r in ok),
                "no_trade": sum(r["arms"][n]["no_trade"] for r in ok),
                "bs_marks": sum(r["arms"][n]["bs_marks"] for r in ok),
                "chain_marks": sum(r["arms"][n]["chain_marks"] for r in ok),
                "called": sum(r["arms"][n]["called"] for r in ok),
                "assigned": sum(r["arms"][n]["assigned"] for r in ok),
                "switches": sum(r["arms"][n]["switches"] for r in ok)}
        print(n, "ret %+.2f%% maxDD %.2f%% prem $%.0f no_trade %d bs %d chain %d called %d assigned %d sw %d" % (
            100 * s[n]["mean_ret60"], 100 * s[n]["mean_maxdd"], s[n]["premium_total"], s[n]["no_trade"],
            s[n]["bs_marks"], s[n]["chain_marks"], s[n]["called"], s[n]["assigned"], s[n]["switches"]))
    return s

if __name__ == "__main__":
    primary = run(allow_zero_vol=False)
    sens = run(allow_zero_vol=True)
    # A6: crossed quotes in exec chains; fill hand-check; premium identity
    ok = [r for r in primary if "arms" in r]
    crossed = 0
    for r in ok:
        ch = chain(r["sym"], datetime.date.fromisoformat(r["exec"]))
        crossed += int((ch.bid > ch.ask).sum())
    prem_diff = max(a["premium_ledger_diff"] for r in ok for a in r["arms"].values())
    first_fill = next((r for r in ok if r["arms"]["B"]["ledger"] and r["arms"]["B"]["ledger"][0][0] == "sell_opt"), None)
    hand = None
    if first_fill:
        e = first_fill["arms"]["B"]["ledger"][0]
        ch = chain(first_fill["sym"], datetime.date.fromisoformat(first_fill["exec"]))
        row = ch[(ch.exp == datetime.date.fromisoformat(e[3])) & (ch.strike == e[2]) & (ch.right == e[1])]
        hand = {"sym": first_fill["sym"], "exec": first_fill["exec"], "contract": e[1:6],
                "chain_bid": float(row.iloc[0].bid) if len(row) else None,
                "chain_volume": float(row.iloc[0].volume) if len(row) else None, "match": bool(len(row) and float(row.iloc[0].bid) == e[5])}
    a6 = {"crossed_quotes_exec_chains": crossed, "max_premium_ledger_diff": prem_diff, "fill_hand_check": hand,
          "c_traded_events": sum(1 for r in ok if any(e[0] == "sell_opt" for e in r["arms"]["C"]["ledger"])),
          "d_choices": {c: sum(1 for r in ok if r["choice_D"] == c) for c in "ABC"}}
    print("A6", json.dumps(a6, default=str))
    out = {"primary_volume_gt0": {"summary": summarise(primary, "PRIMARY vol>0"), "events": primary},
           "sensitivity_zero_vol_ok": {"summary": summarise(sens, "SENSITIVITY zero-vol ok"), "events": sens},
           "a6": a6}
    (BASE / "pilot_v2_results.json").write_text(json.dumps(out, indent=1, default=str))
    print("wrote pilot_v2_results.json")
