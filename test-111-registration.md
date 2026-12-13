# Test #111 — Combined-state conversion signal (registered 2026-12-13, before results)

Ani (voice, Dec 13): signals must work TOGETHER — VWAP extension
strategy + trend + 9 EMA distance correlate to give the signal.
Not single-factor triggers. Also: think beyond his list.
#110: EMA9 extension alone does not time or differentiate, but
predicts risk (high-ext hold DD -44.8% vs -32.6%).

## Hypothesis
Conversion edge concentrates when state aligns: extended vs VWAP
AND 9EMA, into resistance, trend still up but stretched, rich vol.
A frozen combined score should (a) predict hold drawdown and
conversion DD benefit better than any single factor, (b) gating
conversion to high-score episodes should beat convert-all on
DD without giving back return, (c) high alignment may finally
differentiate weekly vs long structure.

## State variables (all PIT at trigger t0; frozen definitions)
Core (Ani's design):
- VWAP stretch: intraday VWAP does not exist for historical
  episodes (#105/#110). Daily proxy, labeled: close vs 5-session
  volume-weighted typical price, in ATR units (vwap_dev_atr).
  Live alert uses real regular-session VWAP stretch instead.
- Trend: EMA9>EMA21>EMA50 stack count (0-3) + EMA21 10-session
  slope sign. Trend up but stretched is the setup.
- EMA extension: ext9_atr, ext21 (from #110).
- Levels: dist to support (event), room to resistance (event).
- Vol/IV regime: event atm IV, iv_pct, skew.
Beyond Ani's list (justify or drop):
- Volume climax: vol z-score vs 20d. Climax = exhaustion risk.
- Gap: open vs prior close. News-gap extension fades differently.
- RSI14: redundant with ext9 in theory; test incremental value.
- Market regime: event VIX level. Conversion into market stress
  vs calm may differ; also QQQ trend proxy unavailable PIT here,
  VIX only, labeled.
- Catalyst distance: only earn flag exists in events; test as
  binary, weak proxy, labeled.
- Close location in day range: intraday fade proxy (close near
  low after extension = distribution).

## Combined score (frozen formula, no fitted weights)
Components clipped to [-1,1] with fixed scales:
  c_vwap = clip(vwap_dev_atr / 1.5)
  c_ext  = clip(ext9_atr / 2.0)
  c_trend= (stack-1.5)/1.5  (up-trend stretched scores high)
  c_res  = clip((0.10 - room) / 0.10)   (into resistance high)
  c_vol  = clip((iv_pct-50)/50)
Score = mean(c_vwap, c_ext, c_trend, c_res, c_vol).
Extras tested incrementally: score+each extra component
(volume, gap, RSI, VIX, earn, close-location), leave-one-out
on core. No weight search; equal weights or it does not ship.

## Evaluation (39 episodes >=200 fwd sessions as #110; also
report all-59 60-session hold DD where available)
Structures as #110: weekly 14d/-10%, long 365d/-20%, 50% sleeve,
modeled mid, 252-session horizon, convert at t0.
1. Terciles of combined score: hold ret/DD, DD benefit and ret
   delta vs hold per structure. Monotone?
2. Beat single factor: tercile spread (high-low) in DD benefit
   for combined vs ext9 alone vs dist alone vs vwap proxy alone.
   Spearman(score, DD benefit) and Spearman(score, hold DD).
3. Gating: convert only top-tercile score episodes (else hold)
   vs convert-all vs hold-all: mean ret/DD paired bootstrap.
4. Differentiation: weekly-minus-long DD benefit by score
   tercile; sign/magnitude vs #110 ext9 result (-2.1pp).
5. Incremental extras: does adding each extra widen tercile
   DD-benefit spread / Spearman? Drop what does not help.
6. Simulation: selector.select at aligned vs unaligned states
   (room, vol, grade/drift inputs mapped from score terciles)
   — does recommended expiry shorten when aligned? Diagnostic.

## Bars (frozen)
1. Combined tercile DD-benefit spread (long) exceeds best
   single-factor spread by >=2pp AND Spearman(score, hold DD)
   negative (higher score, worse hold DD) with |rho|>=0.25.
2. Gated (top tercile) DD not worse than convert-all by >1pp
   while mean ret better by >=2pp, OR gated DD better by >=1pp
   with ret not worse by >2pp. (Gating must pay for itself.)
3. Differentiation >=2pp with weekly relatively better at high
   score -> selector state input; else no structure claim.
Integration only if bar 1 passes: combined score into alert
state/log/alert line (visibility + urgency), trigger unchanged
unless bar 2 also passes, in which case score gate may refine
alert priority (still alert-only, execution Ani's).

## Outcome (2026-12-13)
n=39 episodes, 17 names. Combined score terciles monotone:
long DD benefit +9.5/+11.5/+13.0pp, hold DD -30/-43/-45%.
- Bar 1 PASS: spread +3.52pp vs best single factor ext9
  +1.21pp (dist -0.80, VWAP proxy +0.88); Spearman(score,
  DD benefit) +0.43, Spearman(score, hold DD) -0.47. Ani's
  alignment hypothesis holds: together beats any single factor.
- Bar 2 FAIL: gating to top tercile gives DD -34.6% vs
  convert-all -27.9% (ret +247% vs +149%, outlier-driven).
  Conversion helps in every tercile (+9.5pp even low score);
  do not gate. Score = urgency/sizing context, not a filter.
- Bar 3 FAIL: differentiation -4.46pp. Weekly relatively
  WORSE at high alignment; long-dated wins everywhere, more
  so when aligned. No weekly-at-extreme claim.
- Incremental extras: VIX +0.61pp spread (only helper;
  candidate for a v2 score, needs own registration, NOT
  added post-hoc), close-location +0.10 (noise), volume
  climax -1.86, gap -1.11, RSI -2.20, skew -1.21, earn 0.00
  — all dropped. Leave-one-out: removing c_res (-1.13) or
  c_vol (-1.68) hurts most — resistance room and IV regime
  carry the score; removing VWAP/ext/trend each improves
  spread in-sample (+0.75/+1.30/+0.96), so those three are
  context/regularizers, not drivers, at daily granularity.
  Intraday VWAP stretch remains untested historically.
- Simulation: aligned state selector best 90d vs unaligned
  180d — expiry shortens when aligned, diagnostic only.
Integration: combined_score + components in hook eval log,
selector state, alert line (live proxies labeled: VWAP daily
proxy, vol RV60). Trigger unchanged. Alert-only.
Verified: synthetic IREN $15.10 fires, score 0.412 in alert;
SNDK silent at Dec 11 close. Detail: test-111/summary.json.
