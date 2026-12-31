# What to run, in this order (Buddy)

Nothing here changes a live rule. Everything uses free Yahoo data and takes well under an hour, most of it pulling prices.

**1. Save the five-minute bars today.** They drop off Yahoo after 60 days. Keep the raw files: a daily summary log cannot be
tested again later, raw bars can.

```
python3 test-154/pull_bars.py --names test-154/names.txt      --out ~/bars5/plain
python3 test-154/pull_bars.py --names test-154/lookalikes.txt --out ~/bars5/look
python3 test-154/pull_bars.py --names BOARD.txt               --out ~/bars5/board      # tickers only
```

**2. Entries during the day on today's market (#154 samples C, D, E, and #156 part C).**

```
for s in plain look board; do mkdir -p out/$s
  python3 test-154/samples.py yahoo --raw ~/bars5/$s --out out/$s
  python3 test-154/when_to_buy.py run  --sample out/$s/yahoo.npz --out out/$s
  python3 test-156/first_minutes.py run --sample out/$s/yahoo.npz --out out/$s
done
```

**3. The daily table, 2016 to 2026.** `~/later-prices` is the raw folder from #153. If it is gone, run
`python3 test-153/pull_prices.py --names test-153/names.txt --out ~/later-prices` first.

```
grep -v '^#' test-154/lookalikes.txt > /tmp/look.txt
python3 test-153/pull_prices.py --names /tmp/look.txt --out ~/look-daily
python3 test-156/later_bars.py --raw ~/later-prices --also ~/look-daily --out ~/later-bars.npz --small test-156/later-bars-small.npz
```

**4. The two tests.** Read the verdicts only after both have run.

```
git clone https://github.com/janlukasschroeder/cik-mapping && git -C cik-mapping checkout e72e075
python3 test-156/gap_trades.py run    --bars ~/later-bars.npz --out test-156
python3 test-157/night_earners.py run --bars ~/later-bars.npz --sic cik-mapping/assets/cik_ticker.csv --out test-157
```

**5. Push** `test-156/results.json`, `test-157/results.json`, `test-156/later-bars-small.npz` and the three `out/` folders without their
`.npz` files (as `test-154/today/`). I recompute from the light copy the same day. Then Ani decides.

Self-tests: `when_to_buy.py selftest`, `own_gap.py selftest`, `gap_trades.py selftest`, `first_minutes.py selftest`, `night_earners.py selftest`,
`check_samples.py`, `check_bars.py`.
