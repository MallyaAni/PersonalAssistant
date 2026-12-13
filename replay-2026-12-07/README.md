# Replay Dec 7-11, 2026 — IREN / SNDK through live delta analyst

Run 2026-12-13. PIT daily closes + Yahoo 1m bars (available from
Dec 3; 5m used for the Nov 30 IREN fire, labeled). Support tops PIT
from Dec 10 EOD zones: IREN $12.50-12.97 (trigger $14.27), SNDK
$80.66-86.34 (trigger $94.97). Alignment = live hook formulas
(daily proxies labeled). Premium modeled mid (BS, IV=RV60xVRP+skew),
no haircut. `run.py` reproduces; `results.json` is the full output.

## Headline: neither name triggered during Dec 7-11

Both episodes fired the week before and were already on entering
the week. Dec 7-11 was the drawdown the conversion cushions, not a
new trigger week. IREN Dec 9 close $14.29 was +10.2% above support
but ret5 was -12.1% (vs Dec 2 $16.26), so no fire — the earlier
"Dec 9 conversion" example was conditional and does not survive
the ret5 check. SNDK Dec 9 close $93.42 was +8.2% above support,
ret5 +3.7%, short on both legs; Dec 10 intraday high $96.30
crossed the trigger price but ret5 was deeply negative.

## Exact trigger times (episode fires)

| Name | Fire time (ET) | Granularity | Price | Dist | ret5 | ext9 | VWAP stretch* | Score |
|---|---|---|---|---|---|---|---|---|
| IREN | Mon Nov 30, 09:30 | 5m (1m starts Dec 3) | $14.65 | +13.0% | +23.9% | +0.0% | +2.6% | 0.482 |
| SNDK | Thu Dec 3, 09:30 | 1m | $95.83 | +11.0% | +30.2% | +4.9% | +0.6% | 0.437 |

*Intraday regular-session VWAP to the fire minute. Both fired at
the opening minute — the strength state was already in place at
the open, not created intraday. Score components at fire:
IREN c_vwap +0.95, c_ext 0.00, c_trend -0.33, c_res +0.80,
c_vol +1.00. SNDK c_vwap +1.00, c_ext +0.35, c_trend -0.33,
c_res +0.17, c_vol +1.00. Trend stack was only 1/3 both times
(price above 9EMA, below longer EMAs) — stretched bounce into
resistance, exactly the alignment pattern.

Dec 7-11 intraday scan (1m, 4,582 IREN / 4,801 SNDK bars):
IREN no minute met both legs; closest Mon Dec 7 04:18 premarket
$14.67 (+13.1% dist, ret5 -1.5%, still 6.5pp short on ret5).
SNDK condition was still true premarket Mon Dec 7 (04:00-04:22,
~$100) but that is the same Dec 3 episode, no new fire; it
cleared that morning and never re-triggered.

## Day by day (close basis)

IREN (trigger $14.27): Dec 7 $13.27 dist +2.3% ret5 -10.9% ext9
-10.5% score -0.38 NO. Dec 8 $13.35 +2.9% -15.4% -8.2% -0.34 NO.
Dec 9 $14.29 +10.2% -12.1% -1.4% +0.04 NO (ret5 blocks).
Dec 10 $13.74 +5.9% -15.7% -4.2% -0.10 NO.
Dec 11 $12.06 -7.0% -16.7% -13.1% -0.57 NO.

SNDK (trigger $94.97): Dec 7 $90.83 dist +5.2% ret5 +1.1% ext9
-3.1% score -0.01 NO. Dec 8 $89.60 +3.8% -4.5% -3.5% -0.07 NO.
Dec 9 $93.42 +8.2% +3.7% +0.5% +0.29 NO (closest day).
Dec 10 $85.43 -1.1% -15.5% -6.6% -0.29 NO.
Dec 11 $85.59 -0.9% -16.5% -5.2% -0.20 NO.

## Contract the selector chose at fire (sleeve 50%, score >= 0.20)

Both: 180d expiry, strike -30%, sleeve 50%.
Runner-up both: 180d, strike -20%, sleeve 50%.

Listed-contract mapping (nearest monthly expiry, standard strike
grid; chain not verified, no quote source):
- IREN: sell May 21, 2027 $10.00 put (172 DTE; raw -30% strike
  $10.25, raw 180d date May 29). Modeled mid $2.73 at listed
  strike/expiry ($2.96 raw). Entry delta ~0.19.
- SNDK: sell May 21, 2027 $67.50 put (169 DTE; raw strike
  $67.08, raw 180d date Jun 1). Modeled mid $16.74 listed
  ($17.27 raw). Entry delta ~0.19.

## P&L through Fri Dec 11 close vs holding (modeled mid)

| Name | Hold from fire | Converted 50% | Difference |
|---|---|---|---|
| IREN ($14.65 -> $12.06) | -17.7% | -10.4% | +7.3pp of position |
| SNDK ($95.83 -> $85.59) | -10.7% | -6.2% | +4.5pp of position |

Week segment only (Dec 4 close -> Dec 11): IREN hold -16.7% vs
converted -9.9%; SNDK hold -16.5% vs converted -9.9%. Put marks
at Dec 11 (entry IV held): IREN $3.40, SNDK $18.86 — still
mostly time value, strikes far below price, no assignment risk
realized. Premium collected cushioned roughly half the sleeve's
drop; the unconverted half took the full move.

## How decisions would have changed vs the system then

Then: SNDK trim zone $94.36-100.04 (15% trim into strength
Dec 3-4, then hold inside $80.85-86.15 zone all week); IREN
hold/wait, trim 15% only after the Dec 11 support break.
With the analyst live: 50% of each position converted at
strength (Nov 30 / Dec 3) instead of 15% trimmed or nothing,
premium banked, downside on that half capped at the strike.
Dec 11 IREN trim decision would then apply to a position already
half in cash+short put, not fully long into the break. No new
action would have fired Dec 7-11 itself.

Caveats: support tops held at Dec 10 PIT values for the whole
window; grades fed to selector are Dec 11 (drift input only);
premium/mark modeled, not chain quotes; IREN fire minute is
5-minute granularity.

## Full-system replay extension (2026-12-13, Tests #112-#114)
Hypothetical layers evaluated on the same episodes (none passed
bars, none live; put conversion is the live rule). Daily-close
triggers; marks use IV leverage path, so put-only reads
-11.7% IREN / -7.0% SNDK vs -10.4/-6.2 entry-IV-held above.
Call gate passed both fires (room IREN 2.1%, SNDK 8.3%, vol
rich): sell May 21 2027 $17.50 call x42 IREN (raw $17.58,
modeled prem $4.78) / $115 call x3 SNDK (prem $28.30) on the
unconverted half.
Decisions: IREN Dec 2 close $16.26 (+11%) would fire uncover
ENTRY10, buying the call back before the crash. SNDK Dec 9
close $93.42 reclaiming EMA9 would fire #112 RECONVERT before
Dec 10-11 drop. Deep-dip (#114) armed only Dec 11 IREN /
Dec 10 SNDK, no reclaim by Dec 11, no action — avoided both
whipsaws.
P&L to Dec 11 close vs hold / put-only:
IREN hold -17.7%, put-only -11.7%, put+deep -11.7% (no fire),
call-only gated -13.7%, both gated -7.7%, both+uncover -15.1%.
SNDK hold -10.7%, put-only -7.0%, put+EMA9(#112) -9.7%
(Dec 9 whipsaw), put+deep -7.0% (no fire), call-only -8.2%,
both gated -4.5%, both+uncover -4.5% (no fire).
Both-gated cushioned most in this drawdown, but #113 showed
it adds only +0.11pp DD across 39 episodes and caps rally
when ungated; one episode does not overturn the test.
Detail: run_full_system.py, full-system-results.json.
