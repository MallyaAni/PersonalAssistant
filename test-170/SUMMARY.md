# Test #170: the fair list changes the numbers, not the verdict. Not passed, closed

December 31, 2026, Claude. The full report for #169 and #170 is `test-169/SUMMARY.md`.

- **Why:** every stock test since #143 left out the board's companies to stay clear of its tuning. That took the winners off the list, while QQQ kept them. The fair list is the original one of March 2017, by rule. 39 board companies are back.
  IREN, CRWV, PLTR and the other late ones stay out, because the failed companies of their class are missing.
- **Nothing was chosen anew.** Scores, weights and systems are those of #169.

| April 2017 to November 24, 2026 | Growth a year | Against QQQ | Bars met |
|---|---|---|---|
| QQQ | 19.1% | | |
| Large companies, no charts | 16.0% | -3.0 (t -0.6) | 0 of 6 |
| Jumpy companies, half charts | 20.6% | +1.4 (t 0.3), halves -2.7 and +5.5 | 3 of 6 |
| Best of 1,800 (strong week charts, jumpy, 20 names) | 26.4% | +7.2 (t 1.4) | luck does as well in 73% of cases |

- Without its three best companies the jumpy system is 0.2 points behind QQQ.
- The scale with half charts beats the letter here too (luck 1.0%), and all three chart timeframes together pass their bar (2.1%).

**The two biases, measured on old years** (`old-years.txt`): leaving out the board's companies costs the average stock 0.3 points a year and my jumpy system 2.7. Seeing only companies that still exist gives the average stock 3.7 and the average
jumpy stock 8.6, my jumpy system -1.3.

**One wrong series found:** the public archive holds another security under NEE before February 2017. The program does not join it.

Files: `closest.txt` puts the best region through old years, survivors, costs and shaking, `third-era.txt` through 1998 to 2010. `letter-or-scale.txt` compares the letter with the scales in money.
