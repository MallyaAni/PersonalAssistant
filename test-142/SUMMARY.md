# Test #142 summary: confirmed-close support trim vs holding (2026-12-29)

Registration: ../test-142-registration.md, frozen 2026-12-29 22:38:07 UTC
before any return was computed.
sha256 registration 9f90b9682ab08f55c9c3711f7b2adcf2b00bd7d77535b91458baa7f10b4d36fe
sha256 run.py 4cac6938e563b41e2416c116237e90bbef0aa338d51fe1eb0984378c6476779d
Run once, by Claude. Stage 1 only.

## Verdict: FAIL, both arms. Kill criteria met.
The trigger may not issue an instruction. It stays as information.

416 S&P 500 names never used in a house test, signals 2014-02-10 to
2018-01-08 (986 sessions), 20 sessions held, 0.10% cost, pp of the slice.

| | A: as committed | B: only above 21-day EMA |
|---|---|---|
| Signals / dates | 75,127 / 986 | 38,643 / 974 |
| Signals per name per year | 46 | 24 |
| Benefit of trimming vs holding | -1.12 | -0.93 |
| 95% range (21-session blocks) | -1.94 to -0.26 | -1.60 to -0.23 |
| Trims that beat holding | 42% | 43% |
| Same trades on shifted dates | -0.89 | -0.88 |
| Beats this share of shifted calendars (bar 97.5%) | 0.8% | 43.9% |
| One-line rule (20-session low) | -1.40 | -1.69 |
| First half / second half | -0.32 / -1.89 | +0.01 / -1.69 |
| Legs passed (1 hold, 2 shifted, 3 one-line, 4 halves) | 3 only | 3 only |

Reported only: +5 sessions -0.42 / -0.31. Names with ATR of 3% or more of
price -2.02 (9,980 signals) / -1.59 (3,907). Market below its 200-day
average -0.96 / -0.72.

## Why
- "Support" is usually only 0.4 ATR below the last close (0.34 to 0.44 in
  the archived nightly files, 0.40 here), so an ordinary down day breaks it.
- After a break these stocks did slightly better than on other dates
  (arm A beats only 0.8% of shifted calendars): it sells dips.
- Selling 15% of what is left at every signal leaves half the position
  after a median 39 sessions and almost nothing after four years.

## Checks
- Recomputed from scratch with separate code: 75,139 signals, -1.115.
- Zones: same support and inside zones as the live builder
  (desk/build_zones_trendlines.py, f379d03) on 1,500 of 1,500 random
  name-dates. The builder reached the repo after this test had run.
- Archived files, 4 Dec zones against the 11 Dec 2026 close: 80 of 120
  names broke a support, 77 of them already below their 21-day EMA.
- Agrees with #132 (downtrend support-loss trims -0.38pp of a 12.5% sleeve
  at +5) and #140 (-0.129pp, 12,096 events). Does not support #132's idea
  that the trend gate rescues the trim.

## Limits
2018 index members, so survivors, in a mostly rising market: this hurts
leg 1 (holding) but not leg 2 (shifted dates). Calmer names than Ani's.
Prices exclude dividends, which flatters trimming by about 0.15pp.
The nightly notes sometimes apply a narrower version by hand (a named
level, heavy volume, e.g. the 16 Nov plan). That version is not tested here.

## Reproduce
curl -o bars.csv https://raw.githubusercontent.com/plotly/datasets/master/all_stocks_5yr.csv
sha256 6aea253cd19de60b568143991aaf1fa482456565c389205658d236e595e716cf
python3 test-142/run.py --bars bars.csv --repo . --out /tmp/results.json
