#!/usr/bin/env python3
"""Test #117 last-week replay: IREN Nov 30 / SNDK Dec 3 conversions
through Fri Dec 11, 2026 close. Daily-close trigger evaluation as
tested; conversion fire times from replay-2026-12-07 (5m/1m).
Modeled mid premiums (BS, IV=RV60x1.15 + skew, leverage path)."""
import importlib.util, json, pathlib, sys
import numpy as np
BASE = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(BASE/"test-112")); sys.path.insert(0, str(BASE/"delta-analyst"))
from engine import fetch, indicators, run_arm, bs_call
import selector as S
spec = importlib.util.spec_from_file_location("r116", BASE/"test-116/run.py")
r116 = importlib.util.module_from_spec(spec); spec.loader.exec_module(r116)
spec117 = importlib.util.spec_from_file_location("r117", BASE/"test-117/run.py")
r117 = importlib.util.module_from_spec(spec117); spec117.loader.exec_module(r117)
spec115 = importlib.util.spec_from_file_location("r115", BASE/"test-115/run.py")
r115 = importlib.util.module_from_spec(spec115); spec115.loader.exec_module(r115)

EP = {
 "IREN": dict(fire="2026-11-30", fire_time="2026-11-30 09:30 ET (5m granularity)",
   entry=14.65, room=0.0205, dist=14.65/12.97-1, rv60=1.188, shares=8514,
   put_contract="May 21 2027 $10.00 put x42", put_prem_listed=2.73,
   entry_strike_call="$14.50/$15.00 call (entry $14.65)"),
 "SNDK": dict(fire="2026-12-03", fire_time="2026-12-03 09:30 ET (1m granularity)",
   entry=95.83, room=0.0833, dist=95.83/86.34-1, rv60=1.088, shares=600,
   put_contract="May 21 2027 $67.50 put x3", put_prem_listed=16.74,
   entry_strike_call="$95.00/$97.50 call (entry $95.83)"),
}
END = "2026-12-11"

def main():
    out = {}
    for sym, ep in EP.items():
        ohlc = fetch(sym); dates = [r[0] for r in ohlc]
        i0, i1 = dates.index(ep["fire"]), dates.index(END)
        o = np.array([r[1] for r in ohlc]); h = np.array([r[2] for r in ohlc])
        l = np.array([r[3] for r in ohlc]); c = np.array([r[4] for r in ohlc])
        v = np.array([r[5] for r in ohlc], float)
        e9,e21,e50,at,vw,stack,slope = indicators(c,h,l,v)
        days = dates[i0:i1+1]; closes = c[i0:i1+1]
        # normalized path: index0 = entry (intraday fire price), then closes
        P1 = np.concatenate([[100.0], closes[1:]/ep["entry"]*100])
        Hh = len(P1)-1; k = 100.0/ep["entry"]
        def pad(a): return np.concatenate([a, np.full(253-len(a), a[-1])])
        # indicator series aligned to P1: index0 uses fire-day indicators
        idx = list(range(i0, i1+1))
        def series(arr): return pad(np.array([arr[i] for i in idx])*k)
        d = dict(n=1, P=pad(P1)[None,:], E9=series(e9)[None,:],
                 E21=series(e21)[None,:], VW=series(vw)[None,:],
                 AT=series(at)[None,:], STACK=pad(np.array([stack[i] for i in idx],float))[None,:],
                 SLOPE=pad(np.array([slope[i] for i in idx]))[None,:],
                 VOL=pad(np.array([v[i] for i in idx]))[None,:],
                 OP=pad(np.concatenate([[100.0], o[i0+1:i1+1]*k]))[None,:],
                 SCORE=np.zeros((1,253)), RES=np.array([100*(1+ep["room"])]),
                 IV=S.iv_path(pad(P1)[None,:], ep["rv60"], 1.15),
                 GATE=np.ones(1,bool),
                 rows=[dict(sym=sym, date=ep["fire"], dist=ep["dist"])])
        pre = 60; j0 = i0-pre
        def hseries(arr): return pad(np.concatenate([arr[j0:i0]*k, [arr[i0]*k], arr[i0+1:i1+1]*k]))
        dh = dict(d); dh.update(
            P=pad(np.concatenate([c[j0:i0]*k, P1]))[None,:],
            E9=hseries(e9)[None,:], E21=hseries(e21)[None,:],
            VW=hseries(vw)[None,:], AT=hseries(at)[None,:],
            VOL=pad(v[j0:i1+1])[None,:],
            OP=pad(np.concatenate([o[j0:i0]*k, [100.0], o[i0+1:i1+1]*k]))[None,:],
            IV=S.iv_path(pad(np.concatenate([c[j0:i0]*k, P1]))[None,:], ep["rv60"], 1.15))
        # alignment() arms on first close<=90 in extended series; restrict
        # arming to post-entry by masking pre-entry prices above 90
        dh["P"] = dh["P"].copy(); dh["P"][0,:pre] = np.maximum(dh["P"][0,:pre], 90.01)
        score_h, comps_h, arm_h = r116.alignment(dh, 90.0)
        score = score_h[:, pre:pre+253]
        comps = {kk: vv[:, pre:pre+253] for kk, vv in comps_h.items()}
        arm_t = np.array([arm_h[0]-pre if arm_h[0] >= 0 else -1])
        trig116_h, _ = r116.lead_trigger(dh, 0.20, 90.0, 40)
        trig116 = trig116_h[:, pre:pre+253]
        trig115, score115 = r115.trigger_mask(d)
        # wealth at Dec 11 under each formulation (primary 180/-30)
        Wh,_,_ = run_arm(d)
        Wc,_,_ = run_arm(d, put=(180,-0.30))
        W116,tt116,px116,s2a,s2b,debit,_ = r116.run116(d,(180,-0.30),"LEAD_CONVEX",{})
        W117,tt117,px117,s2a117,s2b117,debit117,_,gd117 = r117.run116(d,(180,-0.30),"LEAD90_GATED",{})
        W115,tt115,px115,s2 = r115.run115(d,(180,-0.30),"CONVEX_STAGE")
        # hypothetical spread debit at Dec 11 close (illustration only)
        px = closes[-1]; iv_now = float(d["IV"][0,Hh])
        debit_hyp = float(bs_call(px, px, 90/365, iv_now)
                          - bs_call(px, ep["entry"], 90/365, iv_now-0.03))
        contracts = ep["shares"]//200  # match put contracts (42/3)
        daily = []
        for j, day in enumerate(days):
            t = j  # P1 index: 0=entry, j>=1 close of days[j]
            daily.append(dict(date=day, close=float(closes[j]),
                norm=float(P1[t]), ema9=float(e9[idx[j]]), ema21=float(e21[idx[j]]),
                vwap5=float(vw[idx[j]]), atr=float(at[idx[j]]),
                volume=float(v[idx[j]]),
                alignment=float(score[0,t]),
                comps={kk: float(vv[0,t]) for kk,vv in comps.items()},
                armed=bool(arm_t[0] >= 0 and t >= arm_t[0]),
                gate_met=bool(score[0,t] >= 0.20 and closes[j] > e9[idx[j]]
                              and comps["thrust"][0,t] > 0),
                at_or_above_entry=bool(closes[j] >= ep["entry"]),
                trig116=bool(trig116[0,t]), score115=int(score115[0,t]),
                trig115=bool(trig115[0,t])))
        out[sym] = dict(episode={kk: ep[kk] for kk in
                        ("fire","fire_time","entry","shares","put_contract","put_prem_listed")},
            arm_session=int(arm_t[0]), arm_date=days[int(arm_t[0])] if arm_t[0]>=0 else None,
            arm_level_price=0.90*ep["entry"],
            trig117_session=int(tt117[0]), trig116_session=int(tt116[0]),
            trig115_session=int(tt115[0]),
            stage2a117_session=int(s2a117[0]), stage2b117_session=int(s2b117[0]),
            spread_debit117_pts=None if not np.isfinite(debit117[0]) else float(debit117[0]),
            wealth_dec11=dict(hold=float(Wh[0,Hh]), hold_exp=float(Wc[0,Hh]),
                              lead117=float(W117[0,Hh]), lead116=float(W116[0,Hh]), convex115=float(W115[0,Hh])),
            ret_dec11_pct=dict(hold=float(Wh[0,Hh]-100), hold_exp=float(Wc[0,Hh]-100),
                               lead117=float(W117[0,Hh]-100), lead116=float(W116[0,Hh]-100), convex115=float(W115[0,Hh]-100)),
            hypothetical_spread_at_dec11_close=dict(
                long_strike_atm=px, short_strike_entry=ep["entry"],
                listed_short_strike_note=ep["entry_strike_call"],
                expiry_days=90, contracts=contracts,
                modeled_debit_per_share=debit_hyp,
                modeled_debit_total=debit_hyp*contracts*100, iv=iv_now),
            daily=daily)
        r = out[sym]
        print(f"\n{sym} entry {ep['entry']} {ep['fire_time']} put {ep['put_contract']} prem {ep['put_prem_listed']}")
        print(f" arm level ${r['arm_level_price']:.2f} armed {r['arm_date']} (session {r['arm_session']}); "
              f"#117 trigger session {r['trig117_session']}, #116 trigger session {r['trig116_session']}, #115 trigger session {r['trig115_session']}")
        for row in daily:
            print(f"  {row['date']} close {row['close']:.2f} norm {row['norm']:.1f} EMA9 {row['ema9']:.2f} "
                  f"VWAP5 {row['vwap5']:.2f} align {row['alignment']:+.3f} thrust {row['comps']['thrust']:+.2f} "
                  f"vol {row['comps']['vol']:+.2f} armed {row['armed']} gate {row['gate_met']} #115score {row['score115']}")
        print(" ret to Dec11 %:", {kk: round(vv,2) for kk,vv in r["ret_dec11_pct"].items()})
        print(" hypothetical 90d entry-wing spread at Dec11 close:", r["hypothetical_spread_at_dec11_close"])
    (pathlib.Path(__file__).parent/"replay-last-week.json").write_text(json.dumps(out,indent=1))
    print("\nwritten replay-last-week.json")

if __name__=="__main__": main()
