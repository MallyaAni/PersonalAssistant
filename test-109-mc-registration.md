# Test #109 addendum — Monte Carlo engine + scenario analysis
FROZEN 2026-12-13 before MC results. Ani: "you kind of have to build a
simulation"; "think of how the structure is expected to play out";
expiration + strike decide the delta (with spot and IV) — delta is not
an independent dial, choosing strike+expiry IS choosing delta and its
path. Historical 59-event test (#109 main) stays as validation; MC is
what evaluates long-dated structures history cannot (no LEAPS quotes,
few terminal outcomes).

## Framing
Cells are STRIKE x EXPIRY choices. Entry delta is an output, reported
per cell, with delta path (median delta at 60s/252s/expiry, and delta
conditional on price -20%/-40%). Same strike, longer expiry = higher
delta, more premium, slower delta decay — that tradeoff is the test.

## Calibration (from universe price history 2022-01 to 2026-11, computed
2026-12-13 before MC)
29 names: median ann vol 48%, mean 52%; IREN 115%, SNDK 105%, APLD 129%
(Ani-like names are 2x median). Median drift +21%/yr (bull sample,
not assumed forward). Days <-7%: median 4.6/yr, IREN 36/yr.
|r| autocorr lag1 0.06-0.17 (vol clustering real but modest daily).
Two vol regimes run: typical sigma0=50%, Ani-like sigma0=110%.

## Path model (daily steps, 504 sessions = 2yr, 20,000 paths, seed 109)
- Log vol AR(1): ln sigma_t = (1-phi) ln sigma_bar + phi ln sigma_{t-1}
  + eta, phi=0.97 daily, eta sd 0.08; sigma_bar = regime vol.
- Returns: r_t = mu/252 - 0.5 sigma_t^2/252 + sigma_t/sqrt(252) z
  + jump; jumps Poisson lambda=6/yr, jump log-size N(-0.06, 0.07)
  (crash days; calibrated to <-7% day frequency order of magnitude).
- Drift regimes (probabilities stated, sensitivity-checked):
  bull mu=+25% (p=0.45), flat mu=0% (p=0.35), bear mu=-35% for first
  126 sessions then 0% (p=0.20). Strength trigger far from support:
  momentum continuation vs mean reversion is genuinely uncertain, hence
  mixture, not a point drift. Sensitivity: bull-heavy (0.6/0.3/0.1),
  bear-heavy (0.3/0.4/0.3).
- IV for pricing/marks: IV_t = 1.15 x sigma_bar_long x leverage factor
  exp(-0.6 x min(cum log return since entry,0)) capped [0.7, 2.2]x
  entry IV (IV rises when price falls; long-dated IV moves muted vs
  front, factor damped vs spot vol). Entry IV also gets skew add by
  moneyness: +6 vol pts at -10% strike, +10 at -20%, +14 at -30%,
  scaled sqrt(180/expiry_days) capped 1 (skew flattens with maturity).
  VRP markup 1.15 sensitivity 1.00 / 1.30. This markup is the seller's
  edge assumption and is labeled as such: at 1.00 the premium is fair
  value and conversion should only reshape, not create, return.
- Fills: sell at BS mid x 0.93 (LEAPS spread), buyback x 1.07, stock
  7.5bps, $0.65/contract. r=4%, q=0.

## Structures
Strike distance {-10%, -20%, -30%} x expiry {45d benchmark, 180d, 365d,
730d} x sleeve {30%, 50%} (+15% reference at 365d/-20%). Norm 1000 sh.
At expiry: ITM assignment at strike, OTM rebuy sleeve at expiry price;
then hold shares to 504s horizon. Early assignment rule as main test.
Management variant: 50% profit-take on 365d cells.
Baselines: Hold all shares; Cash sleeve (30/50) held to horizon.

## Metrics per cell (distribution across paths, not just mean)
Wealth at 504s (mean/median/p5/p95), maxDD along path (mean, p95 worst),
P(beat Cash), P(beat Hold), assignment rate, premium % sleeve, entry
delta, delta path medians, CVaR5 of wealth. Snapshot at 60s and 252s
(mark-to-model) for comparability with historical test.

## Scenario breakdown (Ani: how structure plays out)
Classify each path: (1) rally continues (504s return > +30%),
(2) flat/chop (-15%..+30%), (3) slow grind down (end < -15%, no
20-session drop >25%), (4) fast crash + IV spike (some 20s drop >25%,
end < -15%), (5) crash then recovery (20s drop >25% but end >= -15%).
Per scenario x structure: frequency, mean wealth vs Hold and vs Cash,
assignment rate, premium kept. Structure justified by which paths it
wins/loses x path probability.

## Bars (MC; adoption still needs Ani + historical consistency)
A structure is MC-supported iff, in BOTH vol regimes:
1. Mean maxDD >=1pp shallower than Hold.
2. Mean wealth > same-sleeve Cash and P(beat Cash) >= 0.55.
3. Median wealth >= Cash median - 2pp (not winning only in tail).
4. Signs of 1-2 hold under VRP 1.00 and bear-heavy drift mix.
Report all cells. If nothing passes, say which bar kills it and why,
mechanically. MC is a model: conclusions are conditional on calibration
above, stated in every summary.

## Correction 2026-12-13 (before accepting MC results)
First MC run had jump drag arithmetic error: lambda=6/yr x mean -6% =
-36%/yr expected drag on top of drift, giving 78% crash paths, which
contradicts the calibration (median name 4.6 days/yr below -7% total,
diffusion included). Fixed: lambda=2/yr, jump N(-0.05,0.06), and drift
compensated by -lambda*E[jump] so mu is total expected return incl.
jumps. Bars/grid unchanged. First run discarded as calibration bug,
not evidence.
Scenario classifier correction: original "any 20-session drop >25%"
fires on ~all paths over 504 sessions at 50-110% vol (485 overlapping
windows), leaving flat/grind empty. Replaced with end-return + trough
classification: rally end>+30%; crash end<-30%; grind -30%<end<-15%;
crash_recovery trough<-40% and end>=-15% (and not rally); else flat/chop.
Descriptive only, bars unchanged.

## Outcome (2026-12-13, 20k paths/regime, 504 sessions)
VERDICT: FAIL all cells on frozen MC bars — but failure is specific:
bar 1 DD passes everywhere long-dated; bars 2-3 (vs Cash) fail in
Ani-like 110% vol and VRP=1.00 sensitivity.
Typical 50% vol: Hold mean wealth 127.8 median 89.3 DD -60.1%.
K-20%/730d/s50 (entry delta 0.22, premium 16.9% sleeve): mean 115.0
median 103.2, DDimp +15.97pp, vsCash +1.2, P(beat cash) 0.66,
P(beat hold) 0.63, assigned 45%. K-30%/730d/s50: median 101.2,
DDimp +17.50pp, P(beat cash) 0.71. 730d cells pass bars 1-3 in
typical regime; shorter expiries fail P(beat cash)>=0.55 (0.45-0.47:
rebuy at expiry re-exposes sleeve, median path is down from vol drag,
cash wins median, conversion wins mean via rally tail).
Ani-like 110% vol: Hold median 28.1 DD -88.7%. K-20/730/s50 median
58.4, DDimp +21.27pp, P(beat hold) 0.82, but vsCash mean -0.5,
P(beat cash) 0.42 — at 110% vol assignment 73% and re-entry into a
crashing name eats the premium vs simply staying cash. VRP=1.00
(fair premium) kills vs-Cash sign: edge vs cash IS the variance risk
premium assumption. 50% profit-take mgmt HURTS in MC (mean wealth
down, DDimp roughly halved vs hold-to-expiry): buying back early
re-exposes sleeve before the cushion is needed. Historical 60s mgmt
looked good only because horizon ended before re-exposure cost.
Scenario table (typical, K-20/730/s50, vs Hold / vs Cash, wealth pts
on 100 start): rally 33% -69.1/+8.5; flat 12% +4.8/+8.4; grind 9%
+18.0/+6.7; crash 38% +18.4/-10.2; crash-recovery 8% +7.6/+9.0.
Structure wins vs Hold in every non-rally path, loses mean to Hold
only via rally tail; vs Cash wins everywhere except crash.
Delta path: same -20% strike, entry delta 45d 0.14 / 180d 0.23 /
365d 0.23 / 730d 0.22 at 50% vol (0.24/0.19/0.14 at 110% vol —
strike is closer in vol units); 730d median delta rises 0.22->0.26
by 252s typical, 0.14->0.18 Ani-like. Longer expiry = premium
1.8%->16.9% of sleeve at same strike, delta decays far slower.
Formulation vs idea: long-dated conversion as DD/median-wealth
improver vs Hold is strongly supported in both engines; as a
beat-cash return enhancer at Ani-like vol it is NOT — cash is the
better crash asset, conversion is the better hold-shares compromise.
No live adoption without Ani.
