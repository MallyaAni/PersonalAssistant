# Test #118 memo — options-only delta ramp, larger spread
# (2026-12-13, before results)

## Where #115-#117 left it
Convex entry-wing spread + early thrust trigger validated:
hist snap +4.28pp (#117), debit 1.86pts, whipsaw bounded.
Unsolved: share restoration. Any restored shares re-import
MC drawdown in reclaim-then-rollover paths (MC DD -2.96/
-5.10pp vs -2 bar); daily-close alignment gate never binds
because reclaim and state confirmation are the same close.
Spread-only: MC DD -0.69/-0.73pp (passes), snap capture
only +0.45/+0.70pp mean, +0.46/+0.67 median wealth pts
(bar +2). Bounded whipsaw, insufficient capture at 1x size.

## Reasoning for #118 design (not fitted)
1. Never restore shares. Delta ramp through options only:
   buy the 90d entry-wing spread LARGER (primary 2x sleeve
   shares), then roll up/out as price rises. Each roll
   re-centers long strike at spot and widens wing to +25%,
   restoring net delta toward share-equivalent while max
   loss at every step is the net debit paid. Rollover after
   a roll costs the remaining spread value, not share
   drawdown: whipsaw bounded by construction, which is
   exactly the MC failure mode of #115-#117 removed.
2. Sizing: spread-only capture scales ~linearly in size,
   DD cost also ~linearly (debit drag). 1x: capture +0.5,
   DD -0.7. Arithmetic says ~2-3x could reach capture bar
   while DD stays inside -2pp IF rolls add capture beyond
   first-leg wing cap. Primary 2x pre-committed; 1x/1.5x/3x
   sensitivity, not candidates. Tier 4 margin, fills at
   mid (Ani), so larger size is a money question only.
3. Roll triggers are price levels already in system
   (entry reclaim 100, +10% 110, +25% 125) plus time roll
   at <=21d remaining while in-the-money and put alive.
   No new fitted thresholds. Put never bought back early;
   held to expiry/assignment as control.
4. Intraday thrust confirmation: NOT honestly testable.
   39 episodes span years; intraday bar history available
   to us reaches days/weeks, not episode dates. Daily-close
   trigger frozen as #116/#117. Stated data limit, not
   silently proxied. Live hook already polls intraday;
   if #118 passes, alert fires intraday on live state,
   which is leading in deployment even though backtest
   granularity is daily close.

## Risks / honest expectations
Debit at 2x ~3.7pts hist; whipsaw episodes lose most of
it, bar whipsaw >= -4pp is the binding constraint hist.
MC snapback median wealth +2pts needs rolls to work in
simulated paths where snapbacks are rarer/slower. If 2x
fails capture but 3x passes with DD inside bar, that is
sizing evidence for a new registration, not a pass.
