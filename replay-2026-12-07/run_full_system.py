#!/usr/bin/env python3
"""Replay Nov30 IREN / Dec3 SNDK episodes through Dec 11 close with
full tested system: put conversion + snapback re-entry (#112 EMA9 /
#114 DEEP_EMA9) + covered-call side (#113 gated CALL20, uncover).
Daily-close triggers as in tests; fire times/contracts from README.
Premium/marks modeled mid, IV=RV60x1.15+skew, leverage path as engine."""
import json, pathlib, sys
import numpy as np
BASE = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(BASE/"test-112")); sys.path.insert(0, str(BASE/"delta-analyst"))
from engine import fetch, indicators, run_arm, bs_call
import selector as S

EP = {
 "IREN": dict(fire="2026-11-30", fire_time="2026-11-30 09:30 ET (5m)",
   entry=14.65, room=0.0205, rv60=1.188, shares=8514,
   put_contract="May 21 2027 $10.00 put x42", put_prem_listed=2.73),
 "SNDK": dict(fire="2026-12-03", fire_time="2026-12-03 09:30 ET (1m)",
   entry=95.83, room=0.0833, rv60=1.088, shares=600,
   put_contract="May 21 2027 $67.50 put x3", put_prem_listed=16.74),
}
END = "2026-12-11"

def main():
    out = {}
    for sym, ep in EP.items():
        ohlc = fetch(sym); dates = [r[0] for r in ohlc]
        i0, i1 = dates.index(ep["fire"]), dates.index(END)
        h=np.array([r[2] for r in ohlc]); l=np.array([r[3] for r in ohlc])
        c=np.array([r[4] for r in ohlc]); v=np.array([r[5] for r in ohlc],float)
        e9,e21,e50,at,vw,stack,slope = indicators(c,h,l,v)
        # normalized path from entry price (fire intraday), closes after
        days = dates[i0:i1+1]
        closes = c[i0:i1+1]
        P1 = np.concatenate([[100.0], closes[1:]/ep["entry"]*100])
        # pad to 253 for engine, evaluate wealth at horizon index
        H = len(P1)-1
        def pad(a): return np.concatenate([a, np.full(253-len(a), a[-1])])
        k = 100.0/ep["entry"]
        d = dict(n=1, P=pad(P1)[None,:],
                 E9=pad(e9[i0:i1+1]*k)[None,:], E21=pad(e21[i0:i1+1]*k)[None,:],
                 VW=pad(vw[i0:i1+1]*k)[None,:], STACK=pad(stack[i0:i1+1].astype(float))[None,:],
                 SCORE=np.zeros((1,253)), RES=np.array([100*(1+ep["room"])]),
                 IV=S.iv_path(pad(P1)[None,:], ep["rv60"], 1.15),
                 GATE=np.array([True]))  # room<=10% and vol rich both episodes
        variants = {
          "hold": {}, "put_only": dict(put=(180,-0.30)),
          "put+EMA9_112": dict(put=(180,-0.30), reconvert="EMA9"),
          "put+DEEP_EMA9_114": dict(put=(180,-0.30), reconvert="DEEP_EMA9"),
          "put+DEEP_ENTRY_114": dict(put=(180,-0.30), reconvert="DEEP_ENTRY"),
          "call_gated_only": dict(call=(180,0.20), gate_call=True),
          "both_gated": dict(put=(180,-0.30), call=(180,0.20), gate_call=True),
          "both+uncover_ENTRY10": dict(put=(180,-0.30), call=(180,0.20), gate_call=True, uncover="ENTRY10"),
          "full_deep+uncover": dict(put=(180,-0.30), call=(180,0.20), gate_call=True,
                                    reconvert="DEEP_EMA9", uncover="ENTRY10"),
        }
        res = {}
        for name, kw in variants.items():
            W, tt, tpx = run_arm(d, **kw)
            res[name] = dict(ret_pct=float(W[0,H]-100),
                trigger_day=(days[int(tt[0])] if 0 <= tt[0] <= H else None),
                trigger_price=(float(tpx[0]/100*ep["entry"]) if 0 <= tt[0] <= H else None))
        # call contract modeled premium at fire
        iv_call = ep["rv60"]*1.15 + 0.03
        call_prem = float(bs_call(ep["entry"], ep["entry"]*1.20, 180/365, iv_call))
        daily = []
        armed_deep = False
        for j, dt in enumerate(days):
            px = ep["entry"] if j==0 else float(closes[j])
            if j>0 and px <= 0.90*ep["entry"]: armed_deep = True
            daily.append(dict(date=dt, close=round(float(closes[j]),2),
                vs_entry_pct=round(100*(px/ep["entry"]-1),1),
                ext9_pct=round(100*(closes[j]/e9[i0+j]-1),1),
                stack=int(stack[i0+j]), deep_armed=bool(armed_deep)))
        out[sym] = dict(episode=ep, horizon_sessions=H, daily=daily,
            call_gate_pass=True, call_strike_raw=round(ep["entry"]*1.20,2),
            call_premium_modeled=round(call_prem,2), variants=res)
        print(f"\n{sym} fire {ep['fire_time']} ${ep['entry']} room {100*ep['room']:.1f}% "
              f"call gate PASS strike raw ${ep['entry']*1.2:.2f} prem modeled ${call_prem:.2f}")
        for row in daily: print(" ", row)
        for name, r in res.items():
            print(f"  {name:22s} ret to Dec11 {r['ret_pct']:+.2f}% trigger {r['trigger_day']}")
    (pathlib.Path(__file__).parent/"full-system-results.json").write_text(
        json.dumps(out, indent=1, default=str))
    print("\nwritten full-system-results.json")

if __name__ == "__main__": main()
