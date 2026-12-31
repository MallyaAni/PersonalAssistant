# Test #173, piece 7: no exit earns anything. A loss limit protects, a broken line does not

December 31, 2026, Claude. Rules and bars locked in `../test-173-registration.md` before any table. Free data, no options, nothing live.

![Left: what each exit adds after costs. Right: what it does for the worst purchases](exits.png)

## In plain words, for Ani

- **None of 13 exits makes money.** A stock that has just broken a line, hit a stop or run up 25% does afterwards what the average stock does. Selling it only costs the trade.
- **The EMA-21 exit costs about half a point a year and does not protect.** The worst twentieth of jumpy purchases ended at -34% with it, and at -34% when the same number of stocks was sold at random.
- **A fixed loss limit does protect.** Selling 8% under the purchase cut the worst twentieth from -41% to -28%. Random selling got to -34%. The price: about 1.2 points a year on these years.
- **So an exit is insurance, not an edge.** If you want it, a plain loss limit is the honest version. Buying less protects as well, and needs no trade.

## Numbers, jumpiest third, unseen years

Every stock of the fair list bought every week, April 2017 to September 2026, held 60 sessions, 333,459 purchases in all. The money of a sold stock goes into the average stock of the same third by swing.

| Rule | Sold early | Adds before costs, points a year (t) | After costs (t) | Worst twentieth with the rule | Sold at random as often |
|---|---|---|---|---|---|
| Held to the end | | | | -41% | |
| Two closes below the 21-day EMA | 58% | -0.1 (-0.2) | -0.5 (-1.9) | -34% | -34% |
| Close below the 9-day EMA | 54% | -0.2 (-0.5) | -0.6 (-2.0) | -34% | -34% |
| Close below the 50-day average | 47% | -0.3 (-0.9) | -0.7 (-2.0) | -35% | -36% |
| Close below the 200-day average | 24% | +0.1 (0.3) | -0.1 (-0.4) | -37% | -38% |
| Week closes below the 21-week EMA | 33% | 0.0 (0.0) | -0.3 (-1.0) | -36% | -37% |
| **8% under the purchase** | 57% | -0.8 (-2.2) | **-1.2 (-3.4)** | **-28%** | -34% |
| 20% under the purchase | 22% | -0.3 (-1.2) | -0.5 (-1.7) | -32% | -38% |
| 3 usual moves under the high (about 2 ATR) | 89% | 0.0 (-0.1) | -0.8 (-2.3) | -27% | -30% |
| 25% under the high | 24% | -0.3 (-0.8) | -0.4 (-1.3) | -33% | -38% |
| 25% over the purchase | 23% | +0.1 (0.3) | -0.1 (-0.2) | -40% | -40% |
| RSI over 75 | 22% | +0.2 (0.5) | 0.0 (-0.1) | -40% | -40% |
| Scale falls into the lower half | 17% | -0.1 (-0.5) | -0.3 (-1.2) | -39% | -40% |
| Letter falls to C | 10% | 0.0 (0.1) | -0.1 (-0.4) | -40% | -40% |

**Bars:** the best of 26 tries reaches a t of 0.7, luck alone does as well in 97% of cases. No rule passes, in either group.

## What to keep in mind

1. **The list is tilted against stops.** It holds only companies that still exist, and a stop saves most in those that do not. Measured on old years: with the failed companies the 8% limit added 0.5 points a year among jumpy stocks, without them it cost 0.2. So the true cost of the 8% limit on the unseen years is nearer to half a point than to 1.2.
2. **The closest thing to a working exit was the 200-day average.** On old years it added 0.7 points a year among jumpy stocks (t 3.6), from 1998 to 2010 0.4 (t 1.3), since 2017 0.1 (t 0.3). It costs next to nothing, but it is not proven.
3. **This is about exits alone.** Together with a good reason to buy, "sell when the reason is gone" can still make sense. #169 found that holding while the score is in the upper half was the best of five exits there.
4. **Taxes are left out.** Loss limits realize losses, which helps in a taxable account. Selling after 25% does the opposite.

## Checks

`recheck.py`, separate code, purchase by purchase for four rules: same figures. Self-test: noise passes in none of 12 made-up worlds, a planted fall after the 50-day average is found (t 19).

## For Buddy

`cd test-173 && python3 exits.py selftest`, then `WORK=~/test-165-work python3 exits.py run --bars $WORK/bars-fair.npz --rows $WORK/rows-fair --out $WORK/out-173` (two minutes, after `test-171/run.sh`). `--third` adds 1998 to 2010 from the price file of #154.
