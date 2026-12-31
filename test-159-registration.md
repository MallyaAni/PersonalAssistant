# Test #159: when to buy during the day, a small model on ten years of five-minute bars

Registered Dec 30, 2026, before any of these bars was downloaded. Branch `claude/first-model`. Author: Claude (lead).
Asked for by Ani: a model for intraday entries that uses VWAP and EMA together with trend, levels, volume and regime.

**Waiting for one thing: Ani's yes to a free data account** (below). Then it runs in one go.

## Question

She has decided to buy a stock today. Can a small model pick a better time than buying right away?

## Why again, after #154

#154 closed seven VWAP, EMA and level rules, on 71 large companies and 103 days of 2016. A small model on the same data learned nothing (0.010, t 0.9).
But that sample is short and holds none of her stocks. Alpaca's free plan lists five-minute bars since 2016, so the
question can be settled on her own names, with old years to learn from and later years it has never seen.

## Data

- **Names:** the 74 graded names, 101 look-alikes that are not on the board, and QQQ. They were picked in 2026, so failed companies are missing.
- **Bars:** five minutes, split-adjusted, all exchanges. Whole sessions only. Stocks trading at least 20 million dollars a day.
- **Old years:** 2016 to 2020. 2016 and 2017 only teach, 2018 to 2020 are scored.
- **Unseen years:** 2021 to December 2026.
- **The bars stay on her machine.** The repo is public. The download script refuses a folder inside it.
- **Her live logs** check the rebuilt numbers: `minute_bars.py check` compares every logged VWAP with the rebuilt one. If fewer than
  90% agree within 0.10%, stop and find out why before running the model.

## Inputs: ten, all known at the check

| Family | Input, distances in typical daily ranges (ATR14) |
|---|---|
| VWAP and EMA | price against VWAP; 9 against 21 EMA of fifteen-minute closes |
| Trend today | price against the open; the last hour |
| Levels | price against yesterday's low; against the 21-day average |
| Gap | own gap, less the day's typical gap |
| Volume | shares so far against the usual by that time |
| Regime | QQQ against its own VWAP |
| Clock | time of day |

**The grade is not an input.** It does not exist for these names in the old years, so a model could not learn from it. With `--grades` the result on names graded A or A+ is reported beside the rest.

## Model

- Two forms compete on the old years only: straight lines (ridge) and 150 trees of at most 8 leaves. The one that orders stocks better goes on. The other is dropped.
- **It learns** how a stock moves from the check to 15:55 against the average stock, in typical daily ranges. What the average stock did from that time of day in the earlier years is added back.
- **Walk-forward:** trained from scratch each January on all earlier years. Every answer ends the same day, so nothing overlaps.
- **Rule:** at 09:45 and every fifteen minutes, buy if the stock is not expected to be cheaper at 15:55. If that never comes, buy at 15:55.

## Bars on the unseen years

1. Board names: saves at least 0.02 of a typical daily range a purchase against buying at 09:45, t at least 2.2. For a stock that moves 5% a day that is 0.10% a purchase.
2. All names: saves something, t at least 2.2.
3. Board names, 2021 to 2023 and 2024 to 2026: both above zero.
4. Board names: at least as good as the best fixed way of the old years. The rivals are the ten rules of #154 (the live dip-buy alert is one of them) and buying at each fixed quarter of an hour.
5. Above 97.5% of the same purchase times dealt to the wrong stocks.
6. Board names: above zero without the five best days.

**Kill:** on the old years, order below t 1.0 or no saving. Then the unseen years stay closed. On the unseen years, any miss closes these inputs for intraday timing.

**What a pass would mean.** The desk may show "buy now" or "wait" for a stock she has already decided to buy. It says nothing about which stock. Then Ani decides. No waiting period.

## What to expect

- On the 2016 sample (69 days to learn, 34 to score) the final code saves nothing: straight lines -0.005 of a range (t -0.1), trees -0.017 (t -0.5).
- One day's average is off by 0.2 to 0.3 of a range by luck alone. Six unseen years can show a saving of about 0.012 to 0.018 or more. Perfect hindsight would save 0.37.
- **Predicted chance of a pass: 5%.** A miss is useful too. It ends the question on her own stocks.

## Checks on made-up data

- **Random prices, five markets:** none passed, and none would have opened the unseen years.
- **Planted pull to VWAP:** found (saves 0.039, t 21), better than the best fixed rule (0.024).
- **No peeking:** changing every later price changes no input and no purchase, retraining included.
- **Downloader:** rebuilds the exact bars from a pretend service that splits pages, refuses, stumbles and has a half day.

## Run it

```
# 1. Ani opens a free paper account at alpaca.markets and puts the two keys in the environment, never in the repo
export APCA_API_KEY_ID=...  APCA_API_SECRET_KEY=...
cd test-159
python3 minute_bars.py selftest && python3 entry_model.py selftest
python3 minute_bars.py pull  --out ~/minute-bars                    # about 5,000 calls, 180 a minute; run again if it stops
python3 minute_bars.py build --raw ~/minute-bars --out ~/minute-bars/all.npz
python3 minute_bars.py check --data ~/minute-bars/all.npz --log LOG.csv      # columns date,time,ticker,vwap
python3 entry_model.py run --data ~/minute-bars/all.npz --out ~/minute-results [--grades GRADES.csv]      # columns date,ticker,letter
# 2. push results-old.json, results-unseen.json and the two choices files (percentages, no prices) for the recompute
```

Needs `lightgbm`, `scipy`, `pandas`, 16 GB of memory. Minutes on any of her machines.

## Files

`test-159/minute_bars.py`, `test-159/entry_model.py`, `test-159/hashes.json`. Reuses `test-154/when_to_buy.py`, `test-154/samples.py` and the two name lists.
