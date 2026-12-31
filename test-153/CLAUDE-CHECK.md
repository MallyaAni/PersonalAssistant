# Claude's check of #153 stage 2 (Dec 30, 2026)

**Both verdicts confirmed: A fails, B is closed.** The locked files are unchanged. My own code, straight from `later-prices.npz`:

| | Buddy | Claude |
|---|---|---|
| A, bad stretches smaller by | 6.9% | 7.3% (95% 5% to 11%) |
| A, extra over simply holding a bit less of everything | -0.008 | -0.004 (95% -0.09 to +0.11) |
| B, bad stretches smaller by | 2.5% | 3.2% |
| B, extra over holding a bit less | -0.032 | -0.009 (second half -0.023) |

The small gaps come from different random baskets. 122 dates, April 2017 to November 2026, 674 to 716 companies a date.

- **Data:** 93 moves beyond 40% fall inside a scored window. The 25 largest are events I recognise (GameStop and AMC in 2021, March
  2020, Avis, biotech readouts), and only two of the 93 reversed within three sessions, the mark of a bad print (GameStop in June 2024 and
  National Beverage in January 2021, both real). The impossible moves (EGRX -99.7%) are outside every scored window.
- **"Defense is proven" is too strong.** Sizing by risk still made bad stretches about 7% smaller after 2017, but it gave up return
  (+0.95 against +1.03 per 20 sessions) and did no better than holding a bit less of everything. What is proven is that less exposure hurts less.
- **Display:** the registration says a failed A is marked "not confirmed after 2017". The dashboard still said "not a target". Patch included.
