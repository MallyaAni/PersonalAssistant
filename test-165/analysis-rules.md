# Rules for the free check of Test #165, written before it was run

Dec 31, 2026, Claude. Ani approved step 2 of the plan and nothing else: no paid data, no accounts, nothing live. These rules were committed before any return was joined to a results day.
What I had seen before: how the two real legs did (#160), and that price jumps on heavy volume lost money on old years (#155). That second result is close to question 2, so I expect little from it.

**Order** = rank correlation between a score and the next 20 sessions, averaged over weekly dates. **Money** = points per 20 sessions of the best fifth of the jumpiest third over holding that
third, 60-session books, after 0.10 a trade. **Big winners, big losers** = best and worst 5% of the jumpiest third by plain return over the next 20 sessions, on each date.

## What may be read

- **Real sentiment data: old years only,** January 2010 to February 2017, and from 2004 for the SEC-dated large companies. No results day after February 2017 is joined to a return.
- **2017 to 2026:** only the two legs of #160, which are already used there, beside made-up sentiment.
- Prices and quarter ends come from the public archive of #145. Companies gone before March 2015 are missing.

## Results days

sec.gov and finra.org cannot be reached from where I work. So there are two versions.

1. **Found by volume, for every company.** The heaviest session, against the median of its last 60, between 10 and 50 days after a quarter ends (75 after a year ends). On each date only sessions up
   to that date count, and only a session with at least 1.5 times the usual volume. Until one shows up, the last quarter's day stays. Quarter ends follow the company's own calendar, which is known
   in advance.
2. **Dated by the SEC, for large companies.** Dates of results filings (8-K, item 2.02) from the public package `stocks-earnings-dates` 0.1.9 on PyPI, about 450 companies before 2017. They are in today's
   S&P 500 or Nasdaq 100, so they were picked with hindsight. The session is the heavier one of the filing day and the next.

**Audit line:** version 1 is used only if at least 75% of its days fall on the SEC's day or the session after it, for the companies in both.

**Strength of the news** = return of that session less the list's average, over the stock's own swing. It loses half its weight every 20 sessions. No news counts as the middle.

## Question 1: where do big winners come from?

The gain of each big winner is split into months without a results day, and before, on and after the day. The same for big losers, and for the heaviest day of weeks that hold no results. No line, this
is a description.

## Question 2: does a strong results day come before more big winners than big losers?

The exam is the plan's kill rule for a sentiment leg. **It passes only if all three hold:**

1. order on clean returns in the whole list above zero in the first and the second half of the dates, and t at least 1.5;
2. its best fifth of the jumpiest third holds more big winners than big losers;
3. equal say of company figures, prices and this score makes at least 0.10 points more money than the two alone, January 2013 to February 2017.

No turning round of the sign afterwards. The SEC-dated companies are shown and do not decide, because of the hindsight in the list. How often a true leg of known strength would pass this exam is shown too.

## Question 3: what chance would sentiment have?

- **Made-up sentiment:** one news item per company about every 63 sessions, fading like the real one. Its value is noise plus a share of the truth: what the stock did over the next 60 sessions without its
  sector and the market, early sessions counting more. The share is set so that its order is 1, 1.5, 2 and 3 times the average order of the two real legs.
- **Per draw:** the same is made for the old years, where the weights of D are learned and the challenger is chosen (C or D, whichever made more money). Then B and the challenger meet on 2017 to 2026.
- **Bars 1 to 6 and 8 of the plan.** Bar 7 needs companies we do not have, and A would have to be trained anew each time, so both are left out. The chance shown is therefore a little too high.
- **Line, as approved:** if a leg twice as good as theirs passes less than one time in twenty, **stop**.

## Question 4: the two free sources

Programs for Buddy, `pull_events.py` (SEC) and `pull_shorts.py` (FINRA). Lines fixed now:

| Input | Direction | Audit | Exam |
|---|---|---|---|
| Results days with the SEC's time | good news up | at least 60% of the list each year | question 2 again |
| Short-sale share of volume, average of five sessions | high is bad | files for 95% of sessions, 60% of the list each year, total between 5% and 70% of all volume for 95% of company-days | question 2 |
| Company news filings without results, last 20 sessions | none agreed, so taken from the first half of the dates | at least 60% of the list each year | asked of the second half only: t 1.5, winners over losers, +0.10 |

## Go or stop

- **Stop** if question 3 misses its line.
- **Go,** and ask Ani for about $400, if question 3 holds and at least one of the stand-in, the short-sale share or the news filings passes its exam.
- **Otherwise: do not buy.** If the two free sources have not been run yet, that is said, and they are the only thing that could still change it.

## Amendment 1, after the audit of the results days and before any return was read

**The first way of finding results days failed its own audit line:** 56% right, 75% asked. Quiet results of calm companies look like any other day. So the first version is out.

The question is about *strong* results days, and those can be found. About 25 ways were tried, judged only against the SEC's dates of 376 large companies. Volume and the size of the move on the
day itself were read, nothing later. What is used now:

- **Score of a session** = its volume against its own last 60 sessions and against the list's that day (logarithm), plus 0.3 for each swing the stock moved (six at most), plus the company's habit: how
  its earlier quarters looked at the same distance from the quarter end. Earlier quarters only.
- **It counts as a strong results day** if the best session so far had at least 2.5 times the usual volume and a move of at least two swings. Otherwise the last strong day stays and fades.
- **Audit:** 80% right per quarter, 80% in the jumpiest third, 75% as it looked on the weekly dates at the time. The method was chosen on this same comparison, so the figures flatter a little. A strong day
  exists for 35% of quarters. At any time about half the list has one.

**No news and quiet news both count as the middle.** Where a found day is wrong, it is mostly another day with heavy news. Nothing else in these rules changes.
