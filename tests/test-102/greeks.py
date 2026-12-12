"""Black-Scholes pricing, IV inversion from real bid/ask, Greeks. Test #102.
European approx for American equity options (early-assignment handled in sim per spec).
Validated in test_greeks.py against Hull textbook values + round-trip inversion."""
import math
from math import log, sqrt, exp, erf

def _ncdf(x): return 0.5*(1+erf(x/sqrt(2)))
def _npdf(x): return exp(-x*x/2)/sqrt(2*math.pi)

def bs_price(S,K,T,r,sigma,right,q=0.0):
    if T<=0 or sigma<=0: return max(0.0,(S-K) if right=='C' else (K-S))
    d1=(log(S/K)+(r-q+0.5*sigma**2)*T)/(sigma*sqrt(T)); d2=d1-sigma*sqrt(T)
    if right=='C': return S*exp(-q*T)*_ncdf(d1)-K*exp(-r*T)*_ncdf(d2)
    return K*exp(-r*T)*_ncdf(-d2)-S*exp(-q*T)*_ncdf(-d1)

def greeks(S,K,T,r,sigma,right,q=0.0):
    if T<=0 or sigma<=0:
        delta=(1.0 if S>K else 0.0) if right=='C' else (-1.0 if S<K else 0.0)
        return dict(price=bs_price(S,K,T,r,sigma,right,q),delta=delta,gamma=0.0,theta=0.0,vega=0.0)
    d1=(log(S/K)+(r-q+0.5*sigma**2)*T)/(sigma*sqrt(T)); d2=d1-sigma*sqrt(T)
    delta=exp(-q*T)*(_ncdf(d1) if right=='C' else _ncdf(d1)-1)
    gamma=exp(-q*T)*_npdf(d1)/(S*sigma*sqrt(T))
    theta=(-S*exp(-q*T)*_npdf(d1)*sigma/(2*sqrt(T))
           - (r*K*exp(-r*T)*_ncdf(d2) if right=='C' else -r*K*exp(-r*T)*_ncdf(-d2))
           + (q*S*exp(-q*T)*_ncdf(d1) if right=='C' else -q*S*exp(-q*T)*_ncdf(-d1)))/365
    vega=S*exp(-q*T)*_npdf(d1)*sqrt(T)/100  # per 1 vol point
    return dict(price=bs_price(S,K,T,r,sigma,right,q),delta=delta,gamma=gamma,theta=theta,vega=vega)

def implied_vol(price,S,K,T,r,right,q=0.0,lo=1e-4,hi=5.0):
    """Bisection inversion. Returns None if price outside no-arbitrage bounds."""
    intrinsic=max(0.0,(S*exp(-q*T)-K*exp(-r*T)) if right=='C' else (K*exp(-r*T)-S*exp(-q*T)))
    cap=S*exp(-q*T) if right=='C' else K*exp(-r*T)
    if price<=intrinsic+1e-9 or price>=cap: return None
    for _ in range(200):
        mid=(lo+hi)/2
        if bs_price(S,K,T,r,mid,right,q)<price: lo=mid
        else: hi=mid
    return (lo+hi)/2

def iv_from_quote(bid,ask,S,K,T,r,right,q=0.0):
    """IV at mid; also IV at bid/ask to bound inversion uncertainty. None if unusable."""
    if bid is None or ask is None or ask<=0 or bid<0 or ask<bid: return None
    mid=(bid+ask)/2
    iv=implied_vol(mid,S,K,T,r,right,q)
    if iv is None: return None
    return dict(iv=iv,iv_bid=implied_vol(bid,S,K,T,r,right,q) if bid>0 else None,
                iv_ask=implied_vol(ask,S,K,T,r,right,q),mid=mid,spread=ask-bid)
