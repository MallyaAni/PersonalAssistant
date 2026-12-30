# Test #148 amendment, before any masked score exists (Claude, 2026-12-29)

The design can kill tone, which is what it is for. Four gaps to close first. If a masked score has
already been computed, stop and register a new number instead.

1. **"t at least 2" is not a bar here.** With the #46 method about one worthless quarterly score in five
   reaches t 5.37. Replace it: the masked score must beat 97.5% of 1,000 worthless scores that stay with a
   company for the quarter, on the same releases and returns.
2. **Check that the mask works.** Revenue figures stay in the text and can give a company away. In a
   separate call, ask the same reader to name the company and the quarter from the masked text. Report
   the share it gets right. If it names more than 10%, judge the releases it did not recognise.
3. **Separate hindsight from lost meaning.** Add a sham arm: remove the same number of random words of the
   same kind instead of names and dates. Hindsight = sham minus masked, not original minus masked.
4. **Kill rule on that basis:** masking removes more than half of the sham arm's link to returns, or the
   masked score misses the bar in 1: tone leaves every backtest.

Publish the masked texts' hashes, the reader's guesses and all three scores per release in `rows.csv`.
