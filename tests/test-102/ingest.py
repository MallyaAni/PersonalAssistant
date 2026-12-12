"""ThetaData EOD chain ingest skeleton (Test #102). Requires Theta Terminal running locally
(Java 17+, 21 recommended): java -jar ThetaTerminal.jar --creds-file=<vault-materialised file>
Free tier: EOD only, 1-day delay, 30 req/min, NO bulk endpoint, NO Greeks/IV, per-contract
requests only -> strategy: for each event name, pull only 30-45 DTE expirations around event
dates + daily ATM contract for IV-percentile seeding. Cache every response to disk (JSONL);
never re-request cached (root,exp,strike,right,range). Rate-limit client-side to 25/min.
Endpoint (docs, verified 2026-12-12): GET http://127.0.0.1:25510/v2/hist/option/eod
  ?root=AAPL&exp=20231103&strike=170000&right=C&start_date=20231102&end_date=20231102&use_csv=true
strike in 1/10 cent. Quote (bid/ask) fields may be unavailable before 2023-12-01 (docs note).
List endpoints: /v2/list/expirations?root=, /v2/list/strikes?root=&exp= (tier access TBC on first run).
Fills model (spec): sell at bid, mark at mid, $0.65/contract, stock legs 7.5 bps."""
import json, time, pathlib, urllib.request, urllib.parse
BASE='http://127.0.0.1:25510/v2'
CACHE=pathlib.Path(__file__).parent/'cache'; CACHE.mkdir(exist_ok=True)
_last=[0.0]
def _get(path,params):
    wait=60/25-(time.time()-_last[0])
    if wait>0: time.sleep(wait)
    url=f"{BASE}{path}?"+urllib.parse.urlencode(params)
    with urllib.request.urlopen(url,timeout=60) as r: body=r.read().decode()
    _last[0]=time.time(); return body
def list_expirations(root): return _get('/list/expirations',dict(root=root))
def list_strikes(root,exp): return _get('/list/strikes',dict(root=root,exp=exp))
def option_eod(root,exp,strike_dollars,right,start,end):
    key=f"{root}_{exp}_{strike_dollars}_{right}_{start}_{end}.csv"
    f=CACHE/key
    if f.exists(): return f.read_text()
    body=_get('/hist/option/eod',dict(root=root,exp=exp,strike=int(round(strike_dollars*1000)),
              right=right,start_date=start,end_date=end,use_csv='true'))
    f.write_text(body); return body
def fill_sell(bid,contracts):  # accurate-pricing rule: real bid, never mid/synthetic
    assert bid and bid>0,'bid=0/missing -> liquidity exclusion, count it (spec)'
    return bid*100*contracts-0.65*contracts
if __name__=='__main__':
    print('Skeleton only: start Theta Terminal, then smoke-test one contract, e.g.')
    print("option_eod('IREN',<exp>,12.0,'C','20261201','20261211')  # verify fields incl bid/ask")
