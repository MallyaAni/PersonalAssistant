# Test #60 — Exit rule: grade-drop exit with a price floor vs standing price exits

**Data caveat (registered):** the Desk grades used here are the desk's "Recalculated grade" point-in-time replay under its current rules (history vintage asof 2026-11-04), NOT as-published-at-the-time grades. This test is evidence about the exit-rule DESIGN on recalculated inputs, one notch below true out-of-sample. Prices are local close_adj, price-only, no costs — the standing convention.

**Verdict: FAIL — no arm passes the registered bars.** Grade-aware exits improve the *typical* episode (win rate and median beat the price exits on the primary population) but give back far more in aggregate — they cut the right tail that the price exits harvest — and the pure grade-drop exit keeps its unstopped tail. The floored variants fix the tail (E2) or don't (E3), but neither recovers the aggregate. The standing price exits stay.

## Design (as pre-registered)

- **Populations:** primary = the 234 baseline (ungated) trendline entries from test #57; secondary (reported, not the verdict population) = the 23 Arm A gated entries. Entries, prices, and window (2022-10-03 → 2026-11-04) identical to #57 — only the exit rule varies.
- **Grade drop:** first panel session strictly after entry whose recorded Desk grade is B or C; exit at that session's close (first non-null close_adj at/after the drop session) — test #57's `grade_drop_version()` logic, reused verbatim.
- **Arms:** E0 = standing price exit (control). E1 = pure grade-drop exit, episodes with no drop marked at the final close and **included** in all stats (never dropped). E2 = first of (grade-drop, price exit). E3 = grade-drop exit with a hard floor at the first close ≥15% below entry.
- **Bars (per arm vs E0, primary population):** median > E0 **and** sum ≥ E0 **and** win rate ≥ E0 **and** tail leg (worst episode no more than 2pp worse than E0's worst; share of episodes worse than −15% no higher than E0's).

## Controls — all PASS

- E0 primary reproduces #57's baseline exactly: 234 closed, win 46.2%, median −0.53%, sum +445.6pp.
- E0 secondary reproduces #57's Arm A price exits: win 43.5%, median −2.07%, sum +92.4pp.
- E1 secondary under #57's closed-only convention reproduces #57's descriptive arm exactly: 21 closed, win 52.4%, median +2.10%, mean +10.65%, sum +223.7pp; the 2 unexited episodes are MU (marked −21.8%) and SNDK (marked −40.4%).

## Primary population — 234 baseline entries

| Arm | Closed / marked | Win | Median | Mean | Sum | Worst | < −15% share | Mean held |
|---|---|---|---|---|---|---|---|---|
| **E0 price exit (control)** | 234 / 0 | 46.2% | −0.53% | +1.90% | **+445.6pp** | −35.9% | 1.71% | 4.7 |
| E1 grade-drop only | 232 / 2 | 55.6% | +0.51% | +1.36% | +319.3pp | −40.4% | 1.71% | 3.3 |
| E2 first of both | 234 / 0 | 54.7% | +0.40% | +0.82% | +190.9pp | −35.9% | 0.43% | 1.2 |
| E3 grade-drop + −15% floor | 234 / 0 | 55.1% | +0.47% | +0.60% | +139.6pp | −35.9% | 2.99% | 2.8 |

Bar legs vs E0:

| Arm | Median > E0 | Sum ≥ E0 | Win ≥ E0 | Tail leg | Verdict |
|---|---|---|---|---|---|
| E1 | ✓ (+0.51 vs −0.53) | ✗ (319.3 < 445.6) | ✓ (55.6 ≥ 46.2) | ✗ (worst −40.4% is 4.4pp beyond E0's −35.9%; < −15% share equal) | **FAIL** |
| E2 | ✓ (+0.40) | ✗ (190.9) | ✓ (54.7) | ✓ (worst identical; < −15% share lowest of all arms) | **FAIL** |
| E3 | ✓ (+0.47) | ✗ (139.6) | ✓ (55.1) | ✗ (< −15% share 2.99% > E0's 1.71%) | **FAIL** |

**Reading.** Every grade-aware arm wins the centre of the distribution and loses the total. E0's edge is its mean (+1.90% vs +0.60…+1.36%): the price exits let a handful of large winners run, and exiting on the first grade dip — or on whichever signal fires first — systematically cuts those episodes. E2 is the cleanest illustration: it perfectly fixes the tail (no episode worse than E0's worst; only 1 of 234 episodes below −15%) and still surrenders 255pp of aggregate to do it. E1 additionally fails the tail leg outright: the same two never-dropped episodes from #57 (SNDK marked −40.4%) sit in this population too. E3's floor caps single-episode losses at the −15% trigger in name only — gap-through closes push its sub-−15% share *above* E0's, and its sum is the worst of the four arms.

**One mechanical property, stated plainly:** the primary population is *ungated* — many of its entries occur while the Desk grade is already B or C, so the "grade falls below A" condition is frequently already true at entry and fires on the first post-entry session (E2's mean hold is 1.2 sessions). Part of what the primary population measures is therefore an early-exit effect. That is inherent to the registered design (the grade exit is defined mechanically, and the ungated 234 are the registered verdict population) — and the gated secondary population below, where the grade exit operates exactly as intended, does not rescue the arms either.

## Secondary population — 23 gated (Arm A) entries, reported only

Stats over all 23 episodes (marked opens included at their marks, per #60's convention):

| Arm | Closed / marked | Win | Median | Mean | Sum | Worst | < −15% share | Mean held |
|---|---|---|---|---|---|---|---|---|
| E0 price exit | 23 / 0 | 43.5% | −2.07% | +4.02% | +92.4pp | −13.6% | 0.0% | 4.7 |
| E1 grade-drop only | 21 / 2 | 47.8% | −0.27% | +7.02% | +161.6pp | −40.4% | 13.0% | 21.6 |
| E2 first of both | 23 / 0 | 43.5% | −2.07% | +2.54% | +58.4pp | −13.6% | 0.0% | 3.1 |
| E3 grade-drop + floor | 23 / 0 | 43.5% | −3.09% | −0.79% | −18.2pp | −24.7% | 26.1% | 17.0 |

On the gated entries, pure grade-drop (E1) still beats E0 on win, median, and sum *even with the two unexited episodes marked in* (+161.6pp vs +92.4pp) — that is the honest residue of #57's finding, and it comes with the −40.4% worst episode E0 never produces (13.0% of episodes below −15% vs E0's 0%). The floored variants do not dominate here: E2 matches E0's centre but sums less (+58.4pp — early grade-drop exits cut gated winners too), and E3 is outright poor (sum −18.2pp; the floor converts several slow grade-holds into locked losses). n = 23: descriptive, not a verdict — but nothing here contradicts the primary population's answer.

## Bottom line

The grade is a better *typical-episode* exit and a worse *portfolio* exit: it trades the right tail for a better middle, and only the first-of-both variant (E2) buys tail safety — at a 255pp aggregate cost on the primary population. Under the pre-registered bars, **no arm passes; the standing price exits remain the swing layer's exit rule.** This closes the grade-aware-exit question in its three registered forms; it does not touch #33 (which has no per-name exits) or any live rule.

## Files

- Script: `exit-rule-test-2026-11-11.py`
- Episode CSVs + results JSON: `files/exit-rule-test/` (`E0…E3_episodes.csv` primary, `E0…E3_secondary_episodes.csv`, `results.json`)
