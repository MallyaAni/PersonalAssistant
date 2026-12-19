# Test #133 — K/L/M/P/Q from logs + intraday VWAP×trend (2026-12-19)

Plain words: the logs DID have the data. Earnings history 120 tickers,
macro calendar 2022+, short interest 53 tickers. Simulated all five.
None gives a live buy. Trimming into earnings run-up is wrong (run-ups
kept rising). Macro fade is wrong. Squeeze breakout is weak-positive.
Expiry Friday drift is mild. News log itself is only hashes — earnings
reaction used as labeled proxy. Index removal: only future Dec 21 event
in logs, n=0 historical, forward only.

Universe: daily 119 tickers fetched, 0 failures reported; intraday
122 events from 120-ticker earnings log (expanded beyond 65 board),
Yahoo 5m 60d limit. Board-only vs pooled not separable intraday
(events mostly non-board); daily pooled is the result.

## Daily event sim (+1/+5 excess vs QQQ, mean%/win%/n)
- Q run-up>5% into earnings: +0.88/47.1/480, +1.91/52.1/480.
  No run-up: +0.70/51.1/1657, +0.97/50.2/1657. Above21: +1.57 +5.
  => Do NOT trim solely for run-up/extension into earnings.
- K proxy big up reaction: +0.37/48.3/232, +0.60/48.7/232.
  Big down: -0.28/43/223, +1.00/45.3/223. Small: best. No chase.
- M FOMC fade: +0.20/47.5/40. CPI fade -0.40/30.5/59 at +5 (fade loses),
  follow +0.20/62.7/59 +1. Jobs fade loses. => Do not fade macro.
- P hi days-to-cover>=5 + breakout: +0.59/50/30, +0.80/63.3/30.
  Hi no-break: -0.62 +1. Lo breakout: ~0. Weak, shadow.
- L expiry Friday QQQ next: +0.39/66.1/56, +0.68/62.5/56 vs other
  Fri +0.10/57.9/195. Mild drift, not a trade alone. Index L: n=0.

## Intraday 5m VWAP×trend (122 events, early≈10:00/mid≈midday)
Earnings day, trend DOWN, flushed <=-1% vs VWAP early: hold to close
-2.54% n15; mid flushed -1.62% n18. Trim/exit benefit real.
Trend DOWN stretched >=+1%: hold +0.33/+0.93% — do not trim strength
on earnings day in downtrend. Trend UP near VWAP: ~flat -0.2%.
=> Intraday rule candidate: earnings/news day + downtrend + flushed
below VWAP = trim, don't buy reclaim same day. Shadow forward.

## LIVE-READY TABLE A-R (Ani adoption decision; bars: fwd n>=30,
mean>0, win>=55% — none buy-side passes; trim-side closest)
A ext trim | SHADOW→live candidate | >=+3% VWAP, trend UP, near ceiling, 9:30-11:30 | trim 10-15% | +0.67/84.6/n13 up | FP cost: sold continuation, partial only
B flush+reclaim buy | DO NOT TRADE | — | wait | n2, B2 fails baseline | knife catch
C catch-up buy | DO NOT TRADE below21 | above21/ceiling-break never fired | hold core, no add | -7.49/15/n20 | chasing lagger
D rotation | SHADOW | trim proceeds to A/A+ at support | staged | +0.22/75/n8 | tiny n
E gap-up fade | DO NOT TRADE catalyst; SHADOW non-catalyst B | gap up no news | trim partial | ~0/n242, B slice +0.21/62/n37 | fading news gap
F gap reclaim buy | DO NOT TRADE generic; SHADOW F* near20d low+pace>=1 | reclaim+near low | starter | generic -0.88/n436; F* +5.04/64.5/n155 +5 in-sample | breakdown continuation
G bull trap trim | LIVE candidate | breakout fail back below ceiling, trend UP, basket down | trim 10-15% | +0.13/63.8/n138, +0.30 +5 | partial sale
H ceiling rejection x2 | LIVE candidate | 2 rejections, trend UP | trim 10-15% | +0.27/71.4/n21 | partial
I divergence | TRIM ext strength; DO NOT hold strength | ext>=2% vs basket | trim | strength hold -1.21/n363 | mean reversion
J leader-to-lagger | SHADOW | — | — | n1 | unknown
K news | PING risk, DO NOT chase; trim flushed downtrend | news day flushed<-1% VWAP + downtrend | trim partial | intraday -2.54/n15 hold | selling bounce
L index/expiry | PING window, DO NOT trade expiry alone; index removal avoid add | expiry Fri / removal week | hold/avoid | expiry +0.39/66/n56; index n0 | forced flow unknown
M macro | DO NOT fade; PING window | FOMC/CPI/jobs | hold, size check | fade loses CPI/jobs | fade into trend
N climax | DO NOT buy climax low; SHADOW fade climax high uptrend | — | — | low -3.15/n38 +5 | knife
O support loss | TRIM if trend UP not reclaimed; DO NOT trim washout downtrend; reclaim hold fails | close below support, above21 | trim 15% | up +0.13/69.7/n155; down -0.38 +5 | washout sale
P squeeze | SHADOW | DTC>=5 + breakout close>20d high | starter small | +0.80/63.3/n30 +5 | stale SI
Q ext into earnings | DO NOT trim for run-up alone; PING size | ret5>5% | hold, check size | runup +1.91/52/n480 +5 | selling winner pre-print
R quiet drift | DO NOT TRADE generic; SHADOW lagging QQQ | drift + RS<-1% | — | generic -1.67/n329; slice +0.51/64/n67 | drift fade

No live change made. Adoption is Ani's.
