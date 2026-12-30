# Test #144 summary: do the destination location rules pick a better entry? (2026-12-29)

Registration: ../test-144-registration.md, frozen 2026-12-29 23:35:46 UTC
before any return was computed.
sha256 registration 170feba05ae32d4cb943ae151dc2690f51e547724bbc45865634e08360335f26
sha256 run.py 177b8fecfc173b6ca7740f05ecc4019b8c5354e69b04ba891b8c9fa2669142fa (first run, before the correction)
Run once, by Claude.

## Correction (2026-12-29, 21:40 ET): my volume error, same verdict

The list needs $20M of daily trading. I multiplied the raw price by a volume
that the source had already adjusted for later splits, so stocks that split
later entered the list too early. Fixed in `run.py` (one line), rerun once,
and confirmed with separate code (-0.189 and -0.821).

| Against the list, 20 sessions | First run | Corrected |
|---|---|---|
| A: at support | -0.15 | **-0.19** (95% -0.46 to +0.06) |
| B: breakout | -0.61 | **-0.82** (95% -1.26 to -0.43) |
| Stocks | 1,111 | 1,081 |

Both arms still fail every leg. The table below is the first run, kept in
`results-first-run.json`; `results.json` holds the corrected run.

## Verdict: FAIL, both arms. Kill criteria met.
Breakouts stay off and this formulation is closed. Being at support is
information, not a reason to buy.

1,111 US stocks and 1,027 sessions (2010-01-04 to 2014-01-31) that no house
test has used, about 200 stocks on the list each day. Points against the
average of the same day's list, 20 sessions, averaged by date.

| | A: at support with 1.5 ATR of room (live) | B: breakout (off) |
|---|---|---|
| Picks / dates | 31,893 / 1,027 | 16,142 / 977 |
| Excess | -0.15 | -0.61 |
| 95% range (21-session blocks) | -0.43 to +0.10 | -0.93 to -0.31 |
| Same picks on shifted dates | -0.24 | -0.05 |
| Beats this share of shifted calendars (bar 97.5%) | 59.6% | 9.2% |
| One-line rule | -0.12 | -0.35 |
| First half / second half | +0.11 / -0.41 | -0.73 / -0.50 |
| Legs passed | none | none |

Reported only: 5 sessions -0.07 / -0.18. The single name the engine's own
ranking would take (most room first): average +0.15, median -0.44, better
than the list on 48% of days.

## Why A adds nothing
"At support" is true for 76% and 80% of names in the archived nightly files
of 4 and 11 December 2026, so it hardly selects. The 1.5 ATR room rule does
the selecting (14% and 17% of names), and it does not help either.

## Checks
- Zones equal the live builder's (f379d03) on 800 of 800 random name-dates;
  the location verdict equals destination_check on 120 of 120 names in the
  archived files.
- Recomputed from scratch with separate code: same picks, -0.151 and -0.613.
- Without the 1% most extreme rows: -0.06 and -0.51.

## Limits
Grades are not part of this test. The rules might behave differently among
A/A+ names only. Companies listed in March 2015, so earlier failures are
missing (same for picks and list). The 5-day earnings exclusion could not be
applied.

## Reproduce
git clone https://github.com/eliangcs/pystock-data (2015/0001 to 0003_initial)
python3 test-144/run.py --prices p1/prices.csv p2/prices.csv p3/prices.csv \
  --seen test-144/seen.txt --repo . --out /tmp/results.json
