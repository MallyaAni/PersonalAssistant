"""Test #102 pilot: SNDK+IREN mechanics (A8). NOT a statistical verdict.
Arms A cash / B covered calls / C sell+short puts / D dynamic analyst (A1-A5,A7,A10,A11-lite).
Fills: options sell bid / buy ask, $0.65/contract; stock 7.5bps; exec T+1 close (A3).
Chains cached to cache/chain_<SYM>_<date>.csv; contract histories cache/hist_*.csv.
Rate limit 25/min client-side. IV seed: weekly ATM IV grid (pilot mechanics;
full run uses daily 252 per spec) - disclosed in output.
"""
import datetime, json, math, pathlib, sys, time
import pandas as pd
sys.path.insert(0, "/home/hatch/workspace/custom-connectors/custom.thetadata/bin")
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from greeks import greeks, iv_from_quote

BASE = pathlib.Path(__file__).parent
CACHE = BASE / "cache"; CACHE.mkdir(exist_ok=True)
DATA = BASE.parent / "data"
R = 0.04  # approx risk-free; sensitivity in full run
_last = [0.0]
def throttle():
    w = 60/25 - (time.time() - _last[0])
    if w > 0: time.sleep(w)
    _last[0] = time.time()

_client = None
def client():
    global _client
    if _client is None:
        from manual_grpc import make_manual_client
        _client, _ = make_manual_client()
    return _client

def chain(sym, date):
    """EOD chain, all expirations <=65 DTE, cached."""
    f = CACHE / f"chain_{sym}_{date}.csv"
    if f.exists(): return pd.read_csv(f)
    throttle()
    dt = datetime.date.fromisoformat(str(date))
    df = client().option_history_eod(dt, dt, sym, "*", strike="*", right="both", max_dte=65)
    df.to_csv(f, index=False)
    return df

def contract_hist(sym, exp, strike, right, start, end):
    f = CACHE / f"hist_{sym}_{exp}_{strike}_{right}_{start}_{end}.csv"
    if f.exists(): return pd.read_csv(f)
    throttle()
    df = client().option_history_eod(datetime.date.fromisoformat(str(start)),
        datetime.date.fromisoformat(str(end)), sym, str(exp),
        strike=f"{float(strike):.3f}", right=right)
    df.to_csv(f, index=False)
    return df

def prices(sym):
    df = pd.read_csv(DATA / "prices" / f"{sym}.csv", parse_dates=["Date"])
    return df.set_index("Date")["Close"].sort_index()

def norm_chain(df):
    """Normalise ThetaData EOD columns to date,exp,strike,right,bid,ask."""
    cols = {c.lower(): c for c in df.columns}
    def pick(*names):
        for n in names:
            if n in cols: return cols[n]
        raise KeyError(f"missing {names} in {list(df.columns)}")
    out = pd.DataFrame({
        "exp": pd.to_datetime(df[pick("expiration","exp")]).dt.date,
        "strike": df[pick("strike")].astype(float),
        "right": df[pick("right")].astype(str).str.upper().str[0],
        "bid": df[pick("bid")].astype(float),
        "ask": df[pick("ask")].astype(float),
    })
    return out

def atm_iv(ch, spot, date):
    ch = ch.copy()
    ch["dte"] = [(e - date).days for e in ch["exp"]]
    ch = ch[(ch.dte >= 21) & (ch.dte <= 45)]
    if ch.empty: return None
    exp = min(ch.exp.unique(), key=lambda e: abs((e-date).days-35))
    sub = ch[(ch.exp == exp) & (ch.bid > 0)]
    if sub.empty: return None
    row = sub.iloc[(sub.strike-spot).abs().argsort()[:1]].iloc[0]
    q = iv_from_quote(row.bid, row.ask, spot, row.strike, max((exp-date).days,1)/365, R,
                      "C" if row.right=="C" else "P")
    return q["iv"] if q else None

def iv_seed(sym, px):
    f = CACHE / f"ivseed_{sym}.csv"
    if f.exists(): return pd.read_csv(f, parse_dates=["date"])
    rows = []
    dates = [d for d in px.index if d >= pd.Timestamp("2023-06-01")][::5]
    for d in dates:
        try:
            iv = atm_iv(norm_chain(chain(sym, d.date())), float(px.loc[d]), d.date())
        except Exception as e:
            iv = None; print("seed fail", sym, d.date(), type(e).__name__)
        if iv: rows.append({"date": d, "iv": iv})
    out = pd.DataFrame(rows); out.to_csv(f, index=False)
    return out

def pick_contract(ch, spot, date, right, target_delta=0.30, dte_band=(21,45), dte_target=35):
    ch = ch.copy(); ch["dte"] = [(e-date).days for e in ch["exp"]]
    ch = ch[(ch.right==right) & (ch.dte>=dte_band[0]) & (ch.dte<=dte_band[1]) & (ch.bid>0)]
    ch = ch[(ch.ask-ch.bid) <= ch[["ask"]].assign(m=(ch.bid+ch.ask)/2).apply(
        lambda r: max(0.25*r.m, 0.10), axis=1)]  # A7 liquidity
    if ch.empty: return None
    exp = min(ch.exp.unique(), key=lambda e: (abs((e-date).days-dte_target), -(e-date).days))
    sub = ch[ch.exp==exp]
    best = None
    for _, row in sub.iterrows():
        T = max((exp-date).days,1)/365
        q = iv_from_quote(row.bid, row.ask, spot, row.strike, T, R, right)
        if not q: continue
        g = greeks(spot, row.strike, T, R, q["iv"], right)
        if abs(g["gamma"]) > 0.05: continue  # A5 gamma cap
        score = abs(abs(g["delta"])-target_delta)
        cand = dict(exp=exp, strike=float(row.strike), right=right, bid=float(row.bid),
                    ask=float(row.ask), iv=q["iv"], **g)
        # A5 theta efficiency tiebreak within 0.05 delta
        if best is None or score < best[0]-0.05 or (
                score <= best[0]+0.05 and abs(g["theta"])/max(abs(g["delta"]),1e-9) >
                abs(best[1]["theta"])/max(abs(best[1]["delta"]),1e-9)):
            best = (score, cand)
    return best[1] if best else None

def zones_pit(px, upto):
    """A11-lite: 5-session fractal pivots on closes <= upto, clustered 0.5*ATR14."""
    s = px.loc[:upto].tail(504)
    if len(s) < 60: return None, None
    atr = s.diff().abs().tail(14).mean()
    piv_hi, piv_lo = [], []
    v = s.values
    for i in range(2, len(v)-2):
        if v[i] == max(v[i-2:i+3]): piv_hi.append(v[i])
        if v[i] == min(v[i-2:i+3]): piv_lo.append(v[i])
    spot = float(s.iloc[-1])
    res = min([p for p in piv_hi if p > spot], default=None)
    sup = max([p for p in piv_lo if p < spot], default=None)
    w = 0.5*atr
    return ((sup-w, sup+w) if sup else None), ((res-w, res+w) if res else None)

class Arm:
    def __init__(self, name, spot):
        self.name=name; self.shares=100.0; self.cash=0.0; self.opts=[]  # dicts: exp,strike,right,contracts(short<0),hist
        self.start_value=100*spot; self.path=[]; self.premium=0.0; self.switches=0
        self.assigned=0; self.called=0; self.ledger=[]
    def sell_stock(self, n, px):
        self.shares-=n; self.cash+=n*px*(1-0.00075); self.ledger.append(("sell_stock",n,px))
    def buy_stock(self, n, px):
        self.shares+=n; self.cash-=n*px*(1+0.00075); self.ledger.append(("buy_stock",n,px))
    def sell_opt(self, c, contracts):
        self.cash += c["bid"]*100*contracts - 0.65*contracts
        self.premium += c["bid"]*100*contracts
        self.opts.append({**c, "contracts": -contracts})
        self.ledger.append(("sell_opt",c["right"],c["strike"],str(c["exp"]),contracts,c["bid"]))
    def buy_opt(self, o, ask):
        n = abs(o["contracts"])
        self.cash -= ask*100*n + 0.65*n
        self.ledger.append(("buy_opt",o["right"],o["strike"],str(o["exp"]),n,ask))
        self.opts.remove(o)
    def delta_eq(self, spot, date):
        d = self.shares
        for o in self.opts:
            T = max((o["exp"]-date).days,0)/365
            g = greeks(spot, o["strike"], T, R, o.get("iv",0.5), o["right"])
            d += o["contracts"]*100*g["delta"]
        return d

def mark(arm, sym, date, spot, hist_cache):
    val = arm.cash + arm.shares*spot
    for o in list(arm.opts):
        if date >= o["exp"]:
            if o["right"]=="C" and spot > o["strike"]:
                n = min(arm.shares, abs(o["contracts"])*100)
                arm.shares -= n; arm.cash += n*o["strike"]; arm.called += 1
                val = arm.cash + arm.shares*spot
            elif o["right"]=="P" and spot < o["strike"]:
                n = abs(o["contracts"])*100
                arm.shares += n; arm.cash -= n*o["strike"]; arm.assigned += 1
                val = arm.cash + arm.shares*spot
            arm.opts.remove(o); continue
        key = (o["exp"], o["strike"], o["right"])
        h = hist_cache.get(key)
        mid = None
        if h is not None and len(h):
            hh = norm_chain(h)
            # hist rows are this contract across dates; date col may exist in raw
            raw_dates = pd.to_datetime(h[[c for c in h.columns if c.lower() in
                        ("date","timestamp","created")][0]]).dt.date if any(
                        c.lower() in ("date","timestamp","created") for c in h.columns) else None
            if raw_dates is not None:
                m = hh[raw_dates.values <= date]
                if len(m): mid = float((m.iloc[-1].bid + m.iloc[-1].ask)/2)
        if mid is None:  # BS mark fallback, counted in report
            T = max((o["exp"]-date).days,0)/365
            mid = greeks(spot, o["strike"], T, R, o.get("iv",0.5), o["right"])["price"]
            arm.__dict__["bs_marks"] = arm.__dict__.get("bs_marks",0)+1
        val += o["contracts"]*100*mid
    arm.path.append((str(date), val))
    return val

def run_event(sym, trigger, px, vix, seed):
    idx = px.index.get_loc(trigger)
    exec_i = idx+1
    if exec_i+60 >= len(px): return {"sym":sym,"trigger":str(trigger.date()),"excluded":"window"}
    exec_date = px.index[exec_i].date(); spot = float(px.iloc[exec_i])
    try:
        ch = norm_chain(chain(sym, exec_date))
    except Exception as e:
        return {"sym":sym,"trigger":str(trigger.date()),"excluded":f"chain {type(e).__name__}"}
    iv_now = atm_iv(ch, spot, exec_date)
    trailing = seed[seed.date < pd.Timestamp(exec_date)].tail(52)  # weekly grid ~252 sess
    iv_pct = (float((trailing.iv < iv_now).mean()*100)
              if iv_now and len(trailing) >= 20 else None)
    rv20 = float(px.iloc[exec_i-20:exec_i].pct_change().std()*math.sqrt(252))
    cut = 15*min(max(rv20/0.40,0.7),1.8)  # A10
    sup, res = zones_pit(px, px.index[exec_i])
    v = float(vix.asof(px.index[idx])) if len(vix) else None
    v5 = float(vix.asof(px.index[idx-5])) if idx>=5 and len(vix) else None
    crash = v is not None and (v>=30 or (v>=25 and v5 and v/v5-1>=0.20))
    gate = 40 if (v is not None and 20<=v<30) else (65 if (v is not None and v<15) else 50)
    if crash: cut = 25.0
    arms = {n: Arm(n, spot) for n in ["A","B","C","D","Hold"]}
    arms["A"].sell_stock(15, spot)
    call = pick_contract(ch, spot, exec_date, "C")
    put = pick_contract(ch, spot, exec_date, "P")
    hist_cache = {}
    def ensure_hist(c):
        if c and (c["exp"],c["strike"],c["right"]) not in hist_cache:
            end = px.index[exec_i+60].date()
            hist_cache[(c["exp"],c["strike"],c["right"])] = contract_hist(
                sym, c["exp"], c["strike"], c["right"], exec_date, end)
    if call:
        n = max(1, round(cut/(100*abs(call["delta"]))))
        arms["B"].sell_opt(call, min(n,1))  # coverage cap 100 shares = 1 contract/100sh normalised... 
        # NOTE normalised 100sh: 1 contract max covered; shortfall recorded
        arms["B"].__dict__["delta_shortfall"] = cut - 100*abs(call["delta"])*min(n,1)
        ensure_hist(call)
    else:
        arms["B"].sell_stock(15, spot); arms["B"].__dict__["excluded_opt"]=True
    arms["C"].sell_stock(15, spot)
    if put:
        n = max(1, round((cut/2)/(100*abs(put["delta"]))))
        # cash-secured check
        while n>0 and put["strike"]*100*n > arms["C"].cash + put["bid"]*100*n:
            n -= 1
        if n>0: arms["C"].sell_opt(put, n); ensure_hist(put)
    # D choice
    d = arms["D"]; choice = "A"
    mean20 = float(px.iloc[exec_i-20:exec_i].mean())
    if iv_pct is not None and iv_pct >= gate:
        if spot >= mean20 and call: choice="B"
        elif spot < mean20 and put and not crash: choice="C"
        elif call: choice="B"
    if choice=="B" and call:
        d.sell_opt(call, 1)
    elif choice=="C" and put:
        d.sell_stock(15, spot)
        n = max(1, round((cut/2)/(100*abs(put["delta"]))))
        while n>0 and put["strike"]*100*n > d.cash + put["bid"]*100*n: n-=1
        if n>0: d.sell_opt(put, n)
    else:
        d.sell_stock(15, spot)
    d.__dict__["choice"]=choice; d.__dict__["state"]="trimmed"; d.__dict__["last_switch"]=0
    # daily marks + D dynamic switches (A2/A11-lite: mean/zone reclaim)
    for j in range(61):
        i = exec_i+j; date = px.index[i].date(); s = float(px.iloc[i])
        for a in arms.values(): mark(a, sym, date, s, hist_cache)
        if j==60: break
        # D switch check at close j, execute next session j+1 (approx at j+1 close in loop via flag)
        if d.switches < 4 and j - d.__dict__["last_switch"] >= 5 and j>0:
            m20 = float(px.iloc[i-20:i].mean()); atr = float(px.iloc[i-14:i].diff().abs().mean())
            deq = d.delta_eq(s, date)
            restore = d.__dict__["state"]=="trimmed" and s >= m20 + 0.5*atr and deq <= 95
            recut = d.__dict__["state"]=="restored" and s <= m20 - 0.5*atr and deq >= 90
            if restore or recut:
                ns = float(px.iloc[i+1])
                if restore:
                    for o in list(d.opts):
                        h = hist_cache.get((o["exp"],o["strike"],o["right"]))
                        ask = o["ask"]
                        if h is not None and len(h):
                            hh = norm_chain(h); ask = float(hh.iloc[min(j,len(hh)-1)].ask) or ask
                        d.buy_opt(o, ask)
                    if d.shares < 100: d.buy_stock(100-d.shares, ns)
                    d.__dict__["state"]="restored"
                else:
                    if d.shares > 85: d.sell_stock(d.shares-85, ns)
                    d.__dict__["state"]="trimmed"
                d.switches += 1; d.__dict__["last_switch"]=j
    out = {"sym":sym,"trigger":str(trigger.date()),"exec":str(exec_date),"spot":spot,
           "iv":iv_now,"iv_pct":iv_pct,"rv20":rv20,"cut":cut,"vix":v,"crash":crash,
           "support":sup,"resistance":res,"choice_D":choice,"arms":{}}
    for n,a in arms.items():
        vals = [v for _,v in a.path]
        peak, mdd = vals[0], 0.0
        for x in vals:
            peak=max(peak,x); mdd=min(mdd, x/peak-1)
        out["arms"][n] = {"ret60": vals[-1]/a.start_value-1, "maxdd": mdd,
            "premium": a.premium, "switches": a.switches, "assigned": a.assigned,
            "called": a.called, "bs_marks": a.__dict__.get("bs_marks",0),
            "delta_shortfall": a.__dict__.get("delta_shortfall"),
            "ledger": a.ledger, "final": vals[-1]}
    return out

def main():
    vix = pd.read_csv(DATA/"vix_close.csv", parse_dates=["Date"]).set_index("Date")["VIX_close"]
    results = []
    for sym in ["IREN","SNDK"]:
        px = prices(sym); seed = iv_seed(sym, px)
        print(sym, "iv seed points", len(seed))
        for y in [2024,2025]:
            for qm in [1,4,7,10]:
                cand = px.index[(px.index.year==y)&(px.index.month==qm)]
                if len(cand)==0:
                    results.append({"sym":sym,"trigger":f"{y}Q{(qm-1)//3+1}","excluded":"no price history (SNDK pre-spin)"})
                    continue
                r = run_event(sym, cand[0], px, vix, seed)
                print(json.dumps({k:v for k,v in r.items() if k!="arms"}, default=str))
                results.append(r)
    (BASE/"pilot_results.json").write_text(json.dumps(results, indent=1, default=str))
    ok = [r for r in results if "arms" in r]
    print(f"\nPILOT events run {len(ok)} excluded {len(results)-len(ok)}")
    for n in ["A","B","C","D","Hold"]:
        rets = [r["arms"][n]["ret60"] for r in ok]
        if rets: print(n, "mean ret60 %.2f%%"%(100*sum(rets)/len(rets)),
                       "mean maxDD %.2f%%"%(100*sum(r["arms"][n]["maxdd"] for r in ok)/len(ok)))

if __name__ == "__main__":
    main()
