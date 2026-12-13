# Test #112 — Snapback re-entry (RECONVERT) after conversion
# (registered 2026-12-13, before results)

Ani (voice, Dec 13): "if there's a strong snapback the shares
would have gotten better in a strong snapback in a short amount
of time. Are you accounting for that?" Partially: selector score
carries a rally opportunity-cost term and the #109 MC includes
rally paths, so structure choice prices the snapback. Gap: the
live rule has no re-entry. Once converted (cash + short put),
nothing buys the put back / rebuys shares when a snapback
confirms, so the sleeve rides at put delta (~0.2) through the
recovery instead of full share delta.

## Hypothesis
A causal snapback-confirmation trigger, fired after conversion,
restores share delta early enough to capture materially more of
the recovery than hold-to-expiry, without giving back the
drawdown protection (whipsaw: reconvert, then price rolls over
again and the sleeve is fully exposed with the put already
bought back at a loss).

## Setup (frozen)
- Episodes: the 59 #107/#109 strength-trigger episodes; primary
  sample = 39 with >=200 forward sessions (as #110/#111), daily
  OHLCV Yahoo PIT, 252-session horizon.
- Convert at t0 close, 50% sleeve, modeled mid, no haircut
  (Ani fills at mid). Primary structure 180d / -30% (selector
  pick in both Dec 2026 replay episodes); robustness structure
  365d / -20% (#110/#111 long template). IV = event atm/1.15
  path vol, entry IV x1.15 VRP + maturity-flattened skew, IV
  leverage effect and skew decay as selector.simulate. Costs:
  7.5bp share legs, $0.65/contract, as selector.
- Control HOLD_EXP: hold cash + short put to expiry; at expiry
  assigned if ITM else rebuy shares at spot (restore), then hold
  shares. No roll (isolates re-entry; live selector re-decides
  at expiry while trigger persists — labeled difference).
  Early-assignment rule as selector.simulate.
- RECONVERT action (once per episode, first trigger): at signal
  close, buy back put at modeled mid, rebuy sleeve shares at
  spot, hold shares to horizon. No second conversion inside the
  horizon (isolates the rule; live re-arm requires trigger to
  clear first). Residual cash (premium - buyback - price move)
  stays cash; negative cash = margin, wealth accounting exact.
- All triggers causal, daily-close granularity, evaluated from
  session 1 after t0, and (except DELTA10/FIXED20) require an
  "armed" dip first so day-1 noise cannot undo the conversion:
  armed = a close below EMA9 after t0.

## Re-entry arms (frozen definitions)
1. EMA9: armed, then close back above EMA9.
2. VWAP2: armed vs 5-session volume-weighted typical price
   (daily VWAP proxy as #111, labeled; intraday VWAP history
   does not exist for these episodes), then 2 consecutive
   closes above it.
3. TRENDUP (grade-upgrade proxy, labeled): PIT grade history
   does not exist for these episodes, so grade upgrade itself
   is untestable historically. Proxy: EMA stack (close>9>21>50)
   reaches 3/3 after having been <3/3 post-conversion.
4. ALIGN0: #111 combined score recomputed daily (c_vwap,
   c_ext, c_trend live; c_res vs event resistance level;
   c_vol fixed at entry iv_pct) falls to <= 0 after session 5.
   Alignment collapse = extension state gone.
5. DELTA10: |put delta| <= 0.10 after session 5 (spot rallied
   away / time decay; put cheap, delta mostly gone).
6. ENTRY: armed, then close back above conversion price
   (plain snapback confirmation benchmark).
7. FIXED20: unconditional reconvert at session 20 (dumb
   baseline every smart trigger must beat).

## Metrics
Per arm x structure: trigger rate, median trigger session,
mean/median ret and mean DD over 252 sessions, paired diff vs
HOLD_EXP with bootstrap 95% CI. Snapback subset (frozen):
episodes with a >=10% drawdown from entry within 60 sessions
AND a later close >= entry price within 252 — capture there is
the question Ani asked. Whipsaw (frozen): trigger fires, then
close falls >=10% below trigger price within next 20 sessions;
report whipsaw rate among triggers and mean wealth cost vs
HOLD_EXP on those episodes.

## Monte Carlo (rally/snapback paths)
Selector gen_paths, sigma 0.60 and 1.00, 6000 paths, primary
structure, same arms computed on simulated closes (EMA9/VWAP
proxy from closes, volume flat). Snapback paths: min <= -10%
in first 60 sessions and max after trough >= +30% vs entry.
Report arm vs HOLD_EXP median wealth on snapback paths and
mean DD overall.

## Bars (frozen)
1. Historical: best arm by mean ret diff vs HOLD_EXP
   (primary structure) has ret diff >= +2pp, DD diff >= -1pp
   (not materially worse), median ret diff > 0, and beats
   FIXED20 ret diff. Same arm not worse than -1pp ret on the
   robustness structure.
2. MC: that arm improves median wealth vs HOLD_EXP by >= 1pt
   (per 100) on snapback paths at both sigmas, overall mean
   DD not worse by > 1pp.
3. Whipsaw rate of that arm <= 40% of its triggers.
Integration only if all bars pass for one named arm: RECONVERT
alert in delta hook (track converted episode state: entry,
structure, armed flag), state file + dashboard/desk analyst
line, README. Else report honestly, no live change; the
opportunity-cost term in the selector remains the only
snapback accounting, stated plainly to Ani.

## Outcome (2026-12-13)
n=39 episodes. Historical triggers fired median session 8-16 in
90-100% of episodes: a close below EMA9 is noise, so RECONVERT
undid the conversion (ret diff +25 to +35pp in a rally-dominated
sample, hold +251%, but DD protection surrendered on the
365/-20 structure, -11pp). MC: ret diff ~0 to -1pp, DD diff
-5 to -10pp, snapback median wealth diff -3.4/-3.8pts.
Bar 1 PASS on letter (ENTRY), bar 2 FAIL, bar 3 PASS.
Overall FAIL. Formulation failed; deep-dip-armed version is
#114. No live change. Detail: test-112/summary.json.
