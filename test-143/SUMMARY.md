# Test #143 — Grade evidence split-corrected, memory removed, board-relative

> Checked independently on Dec 29, 2026: the numbers below are confirmed.
> The A+ result is one stock, APLD (82% of the total), and should not be
> read as "A+ separates". See `CLAUDE-CHECK.md`.

**Verdict: FAIL.** "Grade A or better" is not a proven reason to name a
rotation destination. Destinations stay Hold. No live change from this
result alone; adoption/rejection of any doctrine change is Ani's.

Protocol kept: registration committed alone (`7d7c7409`) before any
letter or return; grade letters committed (`ce0953b5`) before the
scoring script existed; one scoring run. Machinery validation inside
the scoring script reproduced Test #141 exactly (A+ n=150 +4.91%,
A n=219 +1.17%, B n=623 +2.14%, C n=1,753 +2.27% excess vs SPY)
before computing #143. One disclosed incident: the first run printed
the full verdict/primary/buckets, then crashed printing the vol split
(pandas index misalignment made trailing vol all-NaN). That leg only
was repaired and the script rerun; verdict, bar, primary and buckets
verified byte-identical to the first printed run.

## Setup

53 resets used (2022-10-03 → 2026-11-24; 2026-12-23 excluded, forward
window incomplete), 2,563 name-reset rows, 87 skipped pre-IPO prices.
Memory names MU/SNDK/STX/WDC removed from every leg. Grades regenerated
point-in-time with the live 2026-12-29 pipeline (split-corrected cap,
technical removed, per-ticker value, no-value-data cap B) — disclosed
basis difference vs #141's frozen letters; 1,222 of 2,916 letter cells
differ from #141. Returns 20-session close-to-close, board-relative
(minus same-reset mean of included names).

## Headline numbers

Primary (per-reset A/A+ minus B/C board-relative spread, net 0.10%
cost, 53 resets): **−0.05pp, t = −0.05**, median −0.72pp, positive in
45% of resets. Stress 0.25%: −0.20pp. Label-shuffle percentile: 53rd —
indistinguishable from random labels.

Buckets, board-relative mean (rows): A+ **+3.31pp** (107), A **−0.91pp**
(346), B −0.75pp (435), C +0.17pp (1,675), A/A+ pooled +0.09pp (453),
B/C −0.02pp (2,110). Not monotonic: A trails B and C. Only A+ separates,
same shape as #141 — now without memory names and with corrected caps.

Bar: (i) primary > 0, t ≥ 2 — FAIL. (ii) both halves positive — FAIL
(first +0.78pp, second −0.85pp). (iii) beats ±5-session shifts — FAIL
(−5: −0.77pp, +5: +0.15pp; primary loses to the +5 shift).
(iv) A/A+ beats board — PASS (+0.09pp, carried by A+).
(v) stress sign — FAIL.

Splits: QQQ-forward-up resets (35) +0.57pp, down (18) −1.25pp;
low-vol (27) −0.64pp, high-vol (26) +0.57pp. Sign flips across every
split — no stable edge. Vs QQQ baseline the bucket ordering is the same
(A+ ahead, A behind B/C; see results.json).

## What it does and doesn't show

- The A-vs-B/C boundary has no forward-return evidence outside memory,
  split-corrected, board-relative. Naming a destination because it is
  grade A is unproven; A names trailed the board.
- A+ still separates (+3.31pp board-relative, n=107 rows / 53 resets).
  An A+-only destination rule is a different formulation — it was not
  the registered primary and would need its own registration on unseen
  data before going live. Do not promote it from this run.
- Caveats: universe chosen in 2026 (survivorship; board-relative removes
  universe-vs-market, not name selection); tone scored with hindsight;
  grades designed with knowledge of this window; 20-session horizon only.

Files: `../test-143-registration.md`, `build_grade_letters.py`,
`grade-letters.json`, `run_test_143.py`, `results.json`, `rows.csv`
(row-level, for Claude recompute), `hashes.json`.
