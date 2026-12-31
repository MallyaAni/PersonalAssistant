# Early reads of #156 and #157 (Dec 30, 2026, Claude)

Locked code on the public Qlib prices. Terms were written before each read (`test-156-early-read.md`, `test-157-early-read.md`). **Neither
read passes or closes a test.** The full December 2017 to December 2026 table does. The file matches the trusted archive within one point on
99.6% of open-to-close moves (2016 to March 2017).

## #156, December 2017 to November 2020: 1,444 companies, 706,764 stock-days

| | Result | t |
|---|---|---|
| A, after an own gap up the close is cheaper than the open by | 0.11% (0.040 of a range) | 2.3 (3.2) |
| A, after an own gap down it is dearer by | 0.08% (0.020) | 1.9 (1.6) |
| B, swap after cost, jumpiest third | +0.38% a swap, 6 a year | 3.6 |
| **The 57 companies that were ever graded, gap up** | **-0.02%** | **-0.3** |
| **The same companies, swap after cost** | **-0.04%** | **-0.4** |

The gap-up half meets its bar on these three years. The gap-down half is weaker than before. One swap lost 71% because the stock ran after
the open, so B would need a hard limit even if it passes.

**It does not work on the board's names.** Split by how heavily a stock trades (years already read, so this is description, not a test):

| Close cheaper than the open after an own gap up | 2000 to 2008 | 2010 to Mar 2017 | 2018 to Nov 2020 |
|---|---|---|---|
| least traded third | 0.23% (t 7.2) | 0.12% (t 5.2) | 0.11% (t 1.7) |
| most traded third | 0.18% (t 5.1) | 0.07% (t 3.0) | 0.07% (t 1.6) |
| **board names** | 0.13% (t 2.9) | **-0.01% (t -0.3)** | **+0.01% (t 0.2)** |

October to December 2026 on the board: +0.10% (t 0.4). So a pass of #156 would cover ordinary companies like the ones tested. **It would not
cover the board's names** unless the full run shows it there too.

For that, please run the locked code a second time with the board as the marked group:

```
python3 test-153/pull_prices.py --names BOARD.txt --out ~/board-daily
python3 test-156/later_bars.py --raw ~/later-prices --also ~/board-daily --out ~/later-bars-board.npz
mkdir -p out/board-daily && python3 test-156/gap_trades.py run --bars ~/later-bars-board.npz --out out/board-daily
```

The "look-alikes" lines of that run are the board.

## #157, July 2017 to October 2020: 165 dates, about 316 jumpy stocks a date

| Night earners against other jumpy stocks | Per 20 sessions, beyond market exposure | t |
|---|---|---|
| 2001 to 2008 (design) | -0.42 | -1.2 |
| 2010 to Feb 2017 (design) | -0.45 | -1.9 |
| **July 2017 to October 2020 (early read)** | **-0.47** | **-1.0** |

Three separate periods, the same size each time, negative in all six halves. Separate code (`test-157/recheck.py`) gives -0.35, -0.47 and -0.50. Weighted together: -0.45, t -2.5. That is encouraging and not proof:
two of the three are design data, and a t of -1.0 alone could be luck. The full table adds six more years.
