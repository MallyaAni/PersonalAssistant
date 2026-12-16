# Test #128 summary — A/A+ breakout vs wait-for-dip (2026-12-16)
Registration: ../test-128-registration.md (written before running).
Data: daily completed grades + Yahoo daily OHLCV, 2022-10-03..2026-12-16,
209 non-overlapping events. Resistance = prior-20-session highest close
(proxy; historical zones not archived). Costs 0.10% per filled entry.

- Breakout buy 20d: mean +3.57%, median +2.35%, win 59.8% (5d +0.63%, 10d +1.43%)
- Wait-dip paired 20d: mean +0.82%, median 0%, fill rate 52.2%;
  conditional on fill mean +1.57%, median +1.88%, win 57.8% (n=109)
- QQQ same dates 20d: mean +1.73%, median +1.75%, win 65.1%
- Dumb baseline all A/A+ days 20d: mean +3.24%, median +1.77% (n=9,868 overlapping)
- Mean worst drawdown 20d: breakout -6.57% vs wait-dip -3.62%
- Halves spread (breakout-dip): +5.54pp (n=104), -0.02pp (n=105)
- By grade: A mean +3.73% (n=153), A+ mean +3.14% (n=56)

Bars: 1 PASS (n>=50), 2 PASS (beats dip and QQQ), 3 PASS (median/win),
4 FAIL (drawdown worse by 2.95pp > 2pp), 5 FAIL (second-half spread ~0).
Verdict: FAIL as registered. No live rule change recommended. Waiting for a
dip forfeits about half the moves (52% fill) and mean return, but breakout
buying carries materially worse drawdown and showed no edge in the recent
half. Framing fix only: A/A+ breakouts framed two-sided, never flat no-buy
(stock_signal_discipline skill, Dec 16 2026).

CLS Dec 16 2026: close $230.11 vs Dec 15 $203.42 (+13.1%), volume 3.48M
(~1.4x recent average), through the $218.80 trigger named Dec 15, but still
below $236.30-$244.36 resistance and the Dec 1-3 closes ~$230. Confirmed
trigger reclaim, not a clean breakout into open space; not a Test #128 event
(close below prior-20 high). Overhead supply is the failed-breakout case.
