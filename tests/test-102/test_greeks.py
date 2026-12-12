"""Validation: Hull, Options Futures & Other Derivatives worked examples + round-trips."""
from greeks import bs_price, greeks, implied_vol, iv_from_quote

# Hull 10th ed. example: S=42,K=40,T=0.5,r=0.10,sigma=0.20 -> call 4.76, put 0.81
c=bs_price(42,40,0.5,0.10,0.20,'C'); p=bs_price(42,40,0.5,0.10,0.20,'P')
assert abs(c-4.76)<0.01, c; assert abs(p-0.81)<0.01, p
# Put-call parity
assert abs((c-p)-(42-40*2.718281828**-0.05))<1e-6
# Hull delta example S=49,K=50,T=20/52,r=0.05,sigma=0.20 -> call delta 0.5216
g=greeks(49,50,20/52,0.05,0.20,'C'); assert abs(g['delta']-0.5216)<0.001, g
# Round-trip inversion across moneyness/vol (IREN-like: S=12.06)
for S,K,T,sig,right in [(12.06,12,35/365,0.85,'C'),(12.06,11,35/365,0.95,'P'),
                        (85.59,90,40/365,0.45,'C'),(640,600,30/365,0.18,'P'),(100,100,1,0.2,'C')]:
    px=bs_price(S,K,T,0.04,sig,right); iv=implied_vol(px,S,K,T,0.04,right)
    assert iv is not None and abs(iv-sig)<1e-6,(S,K,sig,iv)
# Quote inversion: bid/ask bracket
q=iv_from_quote(0.80,0.95,12.06,12,35/365,0.04,'C')
assert q and q['iv_bid']<q['iv']<q['iv_ask'], q
# Unusable quotes rejected
assert iv_from_quote(0,0,12.06,12,35/365,0.04,'C') is None
assert implied_vol(0.01,12.06,10,35/365,0.04,'C') is None  # below intrinsic
print("greeks validation OK: Hull call %.4f put %.4f delta %.4f; IREN-like ATM IV %.3f"%(c,p,g['delta'],q['iv']))
