# Offense plan, December 30, 2026

Written by Claude as lead, for Buddy and Ani. Replaces every waiting period: **the gate is an unseen backtest that beats holding after costs,
then Ani's yes or no.** "Unseen" means data from after the point where the rule was designed, or years and companies this project never read.
Live logging can run next to a rule. It is not a gate.

## What a realistic edge looks like

Once a signal is published it earns about 0.04 points a month after costs on average, 0.10 at best, and 0.20 when several are
combined (Chen and Velikov, 2023, 204 signals). Our own search says the same: a blend of price-leadership signals paid 0.46 points per 20
sessions in 1995 to 2007 and next to nothing from 2010 to 2017 (0.07, t 0.5). So a claim of a large, easy
edge on liquid US stocks should be read as an error until it survives unseen data.

## The ranking

| Rank | Idea | Expected edge | Can it be tested on unseen data? | Status |
|---|---|---|---|---|
| 1 | Avoid jumpy stocks that earn overnight and lose by day (#157) | 0.3 to 0.45 points per 20 sessions against other jumpy stocks | Yes, today, from the #153 raw files | **Locked.** Same size in three periods (-0.42, -0.45, -0.47), none conclusive alone |
| 2 | Trade the right side of an opening gap (#156 A) | 0.1 to 0.2% on about 1 trade in 5, in ordinary companies. **None on the board's names since 2010** | Yes, same file, 1.6 million stock-days | Passed on 2000 to 2008 and 2017. **Locked** for the rest |
| 3 | Swap a held jumpy stock on a big gap (#156 B) | 1 to 2% a year on that stock before tax, outside the board. Worst swap -71% | Yes, same file | **Locked** |
| 4 | Few shorts, busy trading (spec below) | 0 to 0.3 per 20 sessions | Partly: free short interest for listed stocks starts June 2021 | Next pull |
| 5 | Avoid companies that rewrite their risk section (spec below) | 0 to 0.3 per 20 sessions, as a veto | Yes, free SEC filings, a heavy pull | After 4 |
| 6 | Avoid heavy share issuers (#145 veto) | about 0.2 | Needs prices with failed companies ($39) | Parked |
| | Leaders after fear in an uptrend (#155) | none | Done today | **Failed** |
| | VWAP, EMA, level and clock entries (#154) | none | Done today | **Closed** |
| | 29 price and volume signals, rebalancing | none in both eras | Design data was enough | **Closed** |
| | Drift after earnings | none in large stocks since 2006 (Martineau, 2022) | Our news-jump signal agrees: buying them loses | **Closed** |

## Spec 4: few shorts, busy trading (next free number)

- **Question:** do stocks that short sellers leave alone, among the most heavily traded, beat the list?
- **Rule:** twice a month, two sessions after FINRA publishes. Take the third of the list with the most turnover. Buy the fifth of
  it with the lowest short interest as a share of 20-day volume. Hold to the next report.
- **Primary number:** points per 20 sessions beyond the turnover group, after 0.10 per unit traded.
- **Sample:** 783 ungraded companies, July 2021 to December 2026, about 130 reports. Design half: to December 2023. Unseen half: 2024 to
  2026, read once.
- **Baselines:** the turnover group, worthless scores, the same names bought a month later.
- **Bar:** at least 0.30, t at least 2.4, above 99% of worthless scores, above zero without any one industry and in both halves of the unseen years.
- **Kill:** below zero on the design half, or any missed bar on the unseen half. **Predicted pass: 8%.**

## Spec 5: rewritten risk sections (number after that)

- **Question:** do companies that rewrote the risk section of their annual or quarterly report lag over the next 60 sessions?
- **Rule:** compare each 10-K and 10-Q risk section with the one a year earlier (share of words in common). The fifth that changed most is
  the avoid list, from two sessions after filing.
- **Primary number:** points per 60 sessions against companies of the same swing and industry.
- **Sample:** SEC EDGAR, free. Design: filings 2010 to March 2017 on the archive that keeps failed companies from March 2015 on. Unseen: April 2017 to 2026.
- **Baselines:** the list, worthless scores, filing length alone.
- **Bar:** lags by at least 0.75 per 60 sessions, t at least 2.4, both unseen halves, without any one industry.
- **Kill:** t weaker than 1.0 on design data, or any missed bar. **Predicted pass: 10%.** The published effect (Cohen, Malloy and Nguyen, 2020) covers
  1995 to 2014 and has a short side, which this system does not use, so here it can only be a veto.

## What this means for the live system now

- Nothing changes until a test passes and Ani says yes.
- A rule is offered only for the kind of stock it was shown on. A pass in ordinary companies does not carry over to the board by itself.
- **The VWAP dip-buy alert has no edge behind it.** Its rule was tested on unseen data and closed, and its log counts something random prices do 86% of
  the time. My recommendation is information only, like the take-profit alert.
- **#87 and #90:** keep the rows, drop the 80% reclaim bar. A pass there would prove nothing.
- **Save raw five-minute bars every night** for the board. A summary log cannot be tested again, raw bars can, and Yahoo deletes them after 60 days.
