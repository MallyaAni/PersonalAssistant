# Test #113 — Covered-call side, symmetric to put conversion
# (registered 2026-12-13, before results; companion to #112)

Ani (voice, Dec 13): sell-call side must handle the same
situations as sell-puts. Same combined alignment state, full
term structure weekly-3yr, strikes +10..+40%, sleeve sizing,
selector simulation, and snapback/rally handling = an uncover
rule (buy back calls when upside confirms) mirroring the put
RECONVERT rule in #112.

Doctrine constraint (Ani, standing): never cover calls when
significant upside is expected — it cuts delta and caps the
recovery, which is the opposite of the account break-even
goal. So the call side is gated on upside expectation and must
prove it does not cap recovery, not merely that premium helps
in drawdowns.

## Arms (frozen; same episodes/horizon/costs/mid fills as #112)
Primary expiry 180d, sleeve 50% unless stated.
1. HOLD: shares.
2. PUT: put conversion 180d/-30% (#112 control, hold-to-expiry).
3. CALL10 / CALL20 / CALL30: covered call on 50% of shares,
   strike +10/+20/+30%, ungated, hold to expiry. At expiry ITM:
   called, then rebuy shares at spot (restore delta; cap cost
   realized). No-rebuy terminal wealth reported as sensitivity.
4. CALL_GATED: CALL20 only when upside gate passes at t0,
   else HOLD. Gate (historical proxies, labeled): room to
   resistance <= 10% (spike into resistance) AND iv_pct >= 50
   (premium rich). PIT grade/catalyst do not exist for these
   episodes; live gate additionally blocks grade A/A+ and
   catalyst <= 10d (upside expected / jump risk), stated in
   README, untested historically.
5. BOTH_GATED (collar-like): PUT conversion on 50% sleeve +
   CALL20 on remaining 50% shares when gate passes, else PUT.
6. Uncover variants on CALL_GATED (buy back call at modeled
   mid, once, then hold shares):
   - UNCOVER_BREAKOUT: close >= event resistance level.
   - UNCOVER_ENTRY10: close >= 110% of entry.
   - UNCOVER_ALIGN0: #111 alignment score <= 0 after session 5
     (mirror of #112 ALIGN0).
   - UNCOVER_EMA9: dip below EMA9 then reclaim (mirror of
     #112 EMA9; snapback confirmation).
Call IV: base IV path as #112 + upside skew add
{+10%:0.02,+20%:0.03,+30%:0.04,+40%:0.05} maturity-flattened
(modeled, labeled; no chain source). No early call assignment
(no dividend model), labeled.

## Metrics
As #112: mean/median ret, mean DD, paired diffs vs HOLD and
vs PUT, bootstrap CIs. Subsets (frozen): rally episodes
(max close >= +30% vs entry within 252), drawdown episodes
(min close <= -20%), snapback episodes as #112. Recovery cap
= ret diff vs HOLD on rally subset. MC as #112 (sigma
0.60/1.00, 6000 paths): same arms on simulated closes,
snapback + rally path subsets.
Selector diagnostic: call grid weekly-3yr x +10..+40% x
30/50% scored on MC conditioned on state (aligned-into-
resistance vs upside-expected grade A/large room); the
upside-expected state must rank far-strike/no-cover best —
if the selector would cap a recovery state, it does not ship.

## Bars (frozen)
1. CALL_GATED vs HOLD: mean DD improve >= 1pp, mean ret not
   worse by > 2pp, rally-subset ret give-up <= 5pp.
2. BOTH_GATED vs PUT: mean DD improve >= 1pp with ret not
   worse by > 2pp, else both/collar does not ship.
3. Best uncover arm vs CALL_GATED: rally-subset ret improve
   >= 2pp, overall DD not worse by > 1pp, beats ungated
   CALL20 on rally subset.
4. Selector diagnostic: upside-expected state best call is
   strike >= +30% or score below no-cover (score <= 0).
Integration only for pieces passing their bar: covered-call
recommendation in hook alert + state + dashboard/desk (parity),
uncover tracking mirroring RECONVERT, call selector module.
Anything failing is reported plainly and does not go live;
Ani's never-cap-upside doctrine is the default.

## Outcome (2026-12-13)
n=39, gate passed 18% of episodes. CALL_GATED vs HOLD: ret
+0.06pp, DD +0.45pp, rally give-up -0.19pp (gate protects
recovery) — bar 1 FAIL (DD < 1pp). BOTH_GATED vs PUT: DD
+0.11pp — bar 2 FAIL. Best uncover ENTRY10 rally gain vs
gated +0.25pp — bar 3 FAIL. Selector diagnostic ranked
3yr/+10% call best even upside-expected (rally diff -33pts)
— bar 4 FAIL; a call selector on this score would cap
recovery and does not ship. Ungated calls capped rally
episodes -35 to -41pp historical. MC (gate on by
construction): call DD +4.6/+7.6pp, rally give-up -4.1/-5.6pp;
uncover restored rally but surrendered most DD gain.
No call-side piece integrated live. Ani doctrine stands:
never cover when upside expected. Detail: test-113/summary.json.
