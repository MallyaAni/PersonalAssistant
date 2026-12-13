# Test #108 — pre-registration FROZEN 2026-12-13, before results
Delta optimization of the strength-conversion risk analyst. Ani's hypothesis:
#107's strike (at support, >=3% OTM, low delta) collected too little premium
to cushion drawdown; strike/expiry choice, not the mechanism, was wrong.
Research first: files/test-108-research-memo.md sets the grid.
No live adoption without Ani regardless of result. A failed cell/formulation
is not the idea failing (Ani's standing rule).

## One question
On the exact #107 events/gates/mechanics, does choosing the sold put by
target delta (closer to the money = more premium) and expiry improve the
drawdown cushion vs Hold while still beating Cash on return?

## Events / gate (identical to #107)
Same 59 events / 22 names (strength trigger dist>=10%, ret5>=5%, cooldown 60,
2023-06-01+, cached chains), same 1,000-share norm, 150-share sleeve =
1.5 contracts, same gates (VIX<30 not spiking, IVpct>=50 or skew>=+3),
same exit/re-entry (hold to expiry; real-quote profit-take at <=10% of
premium; expiry ITM = assignment; expiry OTM = rebuy sleeve at expiry close).
ONLY strike/expiry selection changes. Earnings gate window extends to the
selected contract's expiry (part of the expiry change). Management rules
(50% profit / 21-DTE roll) deliberately held fixed to isolate delta; they
are the next formulation axis if this grid fails.

## Grid (8 cells + baselines), justified in research memo
Target |put delta| in {0.16, 0.30, 0.40, 0.50}
  (1SD premium-selling standard / CSP standard / want-shares band /
   ATM PutWrite benchmark)
x expiry target {45, 60} DTE
  (literature theta/gamma optimum / longer cushion window).
Expiry: listed expiry nearest target within band (45: 38-52 DTE; 60: 53-75 DTE).
Strike: among puts at that expiry with bid>0, volume>0, spread <=25% of mid,
strike <= spot, IV invertible from mid: pick delta closest to target
(tie: lower strike). If closest |delta-target| > 0.07: no contract, Hold sleeve.
Baselines replicated: Hold, Cash, Analyst107 (support strike, nearest 35 DTE;
its chosen delta distribution reported to locate #107 in delta space).
Entry fills real bid, $0.65/contract, stock 7.5bps, as #107.

## Metrics per cell
Mean ret60, mean maxDD, Calmar, P(break-even), utility (as #107),
convert count, premium collected per converted event (% of sleeve value),
assignment rate among converted, mean chosen delta / strike distance / DTE.
Paired vs Cash (return, bootstrap CI) and vs Hold (DD improvement pp).

## Placebo (conversion-excess estimand, per #107 memo)
Per event, 10 random non-strength dates, same symbol, cached chain
(seed 108+i). For each draw: Hold + all 8 cells with same gates/mechanics.
Placebo excess per cell = mean(cell - Hold) over draws/events.
Analyst excess per cell = mean(cell - Hold) over the 59 strength events.
Timing claim requires Analyst excess > Placebo excess.

## Adoption bars (all must hold for a cell; else FAIL, no live change)
1. Cell mean ret60 > Cash, paired bootstrap 95% CI excludes 0.
2. Cell mean maxDD >=1.0pp shallower than Hold.
3. Not a lone spike: at least half of neighboring cells (adjacent delta,
   same expiry; same delta, other expiry) also beat Cash on mean return
   AND improve DD vs Hold by >0pp.
4. Analyst excess (return and utility) > Placebo excess for that cell.
5. Convert rate >=40% of gated events (implementable, as #107 bar 7).
All 8 cells reported regardless of outcome. No post-hoc grid changes.

## Known limits (stated in advance)
Daily marks Black-Scholes (cached chains sparse); entry fills real bid;
terminal payoff exact. 59 events, bull-heavy sample. Delta from BS IV at mid.
Sleeve is 15%, so DD improvement is mechanically bounded (memo section 5).

## Outcome (2026-12-13, cache-only run)
VERDICT: FAIL (no cell passes all bars; bar 2 DD fails every cell).
59 events/22 names, gated 38. Baselines replicate #107 exactly
(Hold +18.12%/-21.91%, Cash +15.39%/-19.14%, Analyst107 +17.79%/-21.50%;
Analyst107 chosen delta mean 0.17, i.e. already at the 16-delta band).
45-DTE cells ret/DD/convert/premium%-sleeve/assigned:
 d16 +17.63%/-21.42%/25/2.3%/16%; d30 +17.64%/-21.44%/29/5.0%/34%;
 d40 +17.69%/-21.45%/32/7.3%/41%; d50 +17.86%/-21.73%/16/6.8%/44%.
60-DTE cells: convert only 2-4 (cached chains have a 53-75 DTE expiry in
only 14/59 events) — untestable in cache, not evidence about 60 DTE.
All cells beat Cash on return (CI excl 0) and pass neighbor consistency;
d40_45 passes placebo-excess; DD improvement vs Hold max +0.49pp (d16_45)
and DECREASES with delta (+0.49/+0.47/+0.46/+0.18pp). Premium rises with
delta but strike distance shrinks (-18.6%/-8.0%/-2.2%/-0.5%) and assignment
rises; cushion comes from distance avoided, not premium collected, at a
15% sleeve. Formulation failed; idea not falsified: untested axes are
management (50% profit / 21-DTE roll), sleeve size, and true 60-DTE
(needs chain data beyond cache). No live change; live read HOLD IREN/SNDK.
Detail: files/test-108/summary.json, memo files/test-108-research-memo.md.
