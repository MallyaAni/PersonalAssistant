# Test #147 results — intraday entry timing

Registration locked before run (01b8ff04). 3,510 stock-dates, 65 tickers,
54 dates, Yahoo 5m bars, finished bars only, fill next bar open, missed
fill = cash 0 to +5-session close, 0.05% cost. Open arm mean -1.83pp.

| Arm | Fill % | Diff vs open pp | t (by date) | Entry improvement filled pp | Verdict |
|---|---|---|---|---|---|
| VWAP wait | 97.4 | +0.161 | 1.98 | +0.204 | FAIL (bar +0.20, t>=2) |
| 9/21 EMA wait | 79.9 | +0.223 | 0.95 | -0.451 | FAIL |
| Prior-day-low level wait | 51.2 | +1.174 | 3.70 | +1.079 | PASS |

Sensitivity (not bar): filled-only diff VWAP +0.187, EMA -0.466, level
+1.024pp. Halves by date: level +1.29 / +1.06pp; VWAP +0.24/+0.08;
EMA +0.37/+0.07.

Caveats: one market phase (~54 sessions, board names the system knows);
level arm fills only half — part of gain is avoided exposure in a falling
window, though filled-only diff is also +1.02pp. PASS here means candidate
for shadow/forward confirmation, not live adoption. Rows: rows.csv.
