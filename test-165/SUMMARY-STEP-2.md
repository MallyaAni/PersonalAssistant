# Test #165, step 2: the free check says stop

Dec 31, 2026, Claude. Approved by Ani: this step only. No paid data, no account, nothing live. Nobody has looked at real sentiment data on the unseen years.

**Recommendation: stop here and do not buy the sentiment data. Next spend: $0.** Had it said go, the decision would have been one month of four feeds at $99 each, about $400: results against estimates, guidance,
rating changes and options.

![Left: how good sentiment would have to be. Right: where big winners' gains fall](free-check.png)

## In plain words, for Ani

- **Ani was right that the learned grade never had a sentiment part. But that is not what holds it back.** I gave the grade made-up news that was right by a known amount. News twice as good as our other two parts lifted the result
  from -0.04 to +0.05. The bar is +0.30. Not one of 300 tries got there.
- **The real thing looks weaker than that.** A strong results day, up or down, is a free stand-in for good and bad news. From 2010 to 2017 it was less than half as good as either of our parts, and mixing it in made
  the old-year result worse (-0.11).
- **Why:** prices take in news at once. Of what the big winners gained, a fifth fell on the results day itself and only 7 to 15% after it.

## 1. What chance would sentiment have? The approved stop line is hit

Made-up sentiment beside the two real parts of #160, April 2017 to November 2026. Money in points per 20 sessions after costs. 300 tries each.

| Sentiment as good as our parts, times | Order | Equal say | Sentiment proposes | Learned weights | Money bar reached | All bars passed |
|---|---|---|---|---|---|---|
| 0 (knows nothing) | 0.000 | -0.06 | -0.05 | -0.05 | 0% | 0% |
| 1 | 0.015 | 0.00 | +0.03 | 0.00 | 0% | 0% |
| 1.5 | 0.022 | +0.02 | +0.07 | +0.04 | 0% | 0% |
| **2** | **0.029** | **+0.05** | **+0.11** | **+0.09** | **0%** | **0%** |
| 3 | 0.044 | +0.10 | +0.19 | +0.18 | 1% | 0% |

- **The line was: under one in twenty at twice the strength, stop.** It is 0 in 300.
- The bar comes into reach at four to five times the strength of our parts (60 tries each: +0.20 to +0.36 at five times).
- **Friendlier assumptions do not save it** (150 tries each, shown only). At twice the strength, news that works slowly for 60 sessions passes 0%, and news that knows the plain big winners 0%. Books renewed every month instead
  of every 60 sessions: 2%, or 7% without the faulty bar below. Picking the best of the three mixes afterwards reaches the money bar 2 times in 300.
- **The closest call, stated openly:** those 7% are above the one in twenty. They need another way of holding than the approved one, one bar taken out, and news five times as good as the stand-in in section 2.

## 2. Does a strong results day come before more big winners than big losers? Hardly

January 2010 to February 2017, 358 weekly dates, about 890 companies.

| | Stand-in | Needed |
|---|---|---|
| Order | +0.006 (t 1.1), both halves above zero | t 1.5 |
| Big winners and big losers in its best fifth | 4.7% and 4.4% | more winners: yes, barely |
| Added to the two parts, 2013 to 2017 | **-0.11** (t -1.2) | +0.10 |

- **Exam not passed.** Our two parts have an order of 0.015 and 0.016 on old years.
- The top of its margin of error, corrected for days found wrongly, is about 0.023. That is less than the 0.029 that already fails above.
- **Looked at afterwards, no bar:** monthly books -0.05, only news of the last 20 sessions in monthly books +0.06 (t 1.2). News between 6 and 20 sessions old did rank stocks correctly (+0.040, t 2.6), older news not at
  all. That is one of three ages I looked at, and it did not turn into money.
- **Large companies with results dates from the SEC,** picked with hindsight, so shown only: 2010 to 2017 +0.009 (t 1.3), money -0.31. October 2004 to 2009 -0.017 (t -1.7), money -0.47.
- A deliberate leak, reading results five sessions early, lights up at once (+0.062, t 8.8). So the test can see a signal when there is one.

## 3. Where do big winners come from?

| Share of the gain of the best 5% | Every company, days found by volume | Large companies, days from the SEC |
|---|---|---|
| Months without (strong) results | 65% | 51% |
| Before the day | 7% | 14% |
| **On the day** | **21%** | **20%** |
| After it, same month | 7% | 15% |

## 4. The two free sources were not reachable from here

- sec.gov and finra.org are blocked where I work. I did not go round that.
- `pull_events.py` (SEC filing times), `pull_shorts.py` (FINRA short-sale files) and their exam are ready and tested on made-up files: `bash run.sh sources`, about an hour.
- **They cannot turn the stop.** Section 1 is about any sentiment source, however good its data. So this run is for the record only. If the hosts are allowed for this chat (Settings, Capabilities), I can do it myself.

## Faults found on the way

1. **Bar 6 of the plan was wrong.** "Every part pays" can hardly be passed on these years, whatever sentiment does, because company figures lost money there. I knew that figure and should have seen it. The stop does
   not rest on it: the money bar alone fails 300 times out of 300. With that bar set aside, the check passes 38% at five times the strength and 100% at ten, so it can say yes.
2. **My estimate in the plan was too kind.** I wrote that an order of 0.04 would close the gap. At 0.044 the grade only reaches +0.10.
3. **The first way of finding results days was right 56% of the time.** My own line was 75%, so it was replaced before any return was read. The new way is right 80% per quarter and 75% as it looked at the time.
4. **The exam in section 2 is blunt.** Even a real part twice as good would pass it only 9% of the time, because news fades and books are held 60 sessions. Section 1 decides, not section 2.

## Limits

Companies gone before March 2015 are missing. The made-up sentiment is steadier than real news would be, which flatters it. Bar 7 and the joint model were not simulated, which flatters it too.

## What would reopen this

A dated source that ranks a broad list of companies at an order of 0.06 or more on old years. The best real part so far, prices, stands at 0.017.

## For Buddy: how to check it

`bash run.sh check` rebuilds the main numbers from public data in about an hour and a half, `bash run.sh variants` the versions shown only. The line for 2004 to 2009 needs `--older google.npz` from
`test-154/thirty_years.py`. Expected: stand-in +0.0061 and -0.11, chance check 0 of 300 at twice the strength. `recompute.py` is separate code and gives +0.0062 and
-0.11, and +0.06 against +0.05 for equal say at twice the strength. `rows-stand-in.npz` holds every company and date behind section 2. Rules: `analysis-rules.md`, committed before the first return was read, with one amendment, also before.
