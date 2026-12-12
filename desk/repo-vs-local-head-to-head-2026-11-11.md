# Test #55 — Repo (Desk) grades vs local grades: head-to-head audit

Run 2026-11-11 (evening) on the Desk grade export Ani's Codex agent pushed to
`github.com/MallyaAni/PersonalAssistant` main, commit
`85167e9cd9f449643035c9c8506b69c0cd5bc563` ("grades export 2026-11-04").

## Verdict

**No winner under the pre-registered 3-part rule.** The repo grades beat the
local grades on **median episode** (+1.27% vs −0.14%) and **win rate**
(56.3% vs 49.7%) on the matched set, but **lose the aggregate**
(+1,784.3pp vs +1,880.5pp summed closed-episode return). The rule required
the repo to win all three legs to be declared the winner. It won two.

The pattern behind the split: the Desk's grades are the better *typical*
trade — more episodes finish positive and the median trade makes money,
where the local median trade loses. The local grades' aggregate edge is
carried by a handful of very long trend rides the local system happened to
sit through (MU above all), which the Desk's more frequent in-and-out
grading chopped up.

## Method

Identical machinery to test #52, applied unchanged to both grade sources:
buy at the first close of an A/A+ streak, sell at the first close below A,
open episodes marked at the last priced close and excluded from the closed
statistics. Both sources are priced on the **same local `close_adj` series**
(the series test #52 used); price-only, no trading costs (standing
convention). The headline comparison is computed on the **matched set**:
the 32 names present in both the repo book and the local universe, each
name restricted to the window where the repo export actually has grades
for it (repo span ∩ local window). The harness's built-in self-check —
re-running the machinery on the local grades and comparing against test
#52's published results — returned **PASS, identical**, on this run.

## Coverage

- Repo export: 94 history files, **231,870 grade rows** (matches the
  export's `manifest.json` exactly), 2015-01-02 → 2026-11-04, zero missing
  votes, zero bad cells, loader validation clean. Export vintage: history
  files `asof` 2026-11-04, desk policy `graded-equal-weight/5`.
- Audit window: 2022-10-03 → 2026-11-10 (the local series' span, 1,031
  sessions); repo grades end 2026-11-04, so matched per-name windows end
  there. Five matched names start later than the window: ARM 2023-09-14,
  CORZ 2024-01-24, NBIS 2024-10-21, SNDK 2025-02-13, CRWV 2025-03-28.
- Overlap: **32 of the 54 local names** are in the repo book and priced.
  The other 62 repo names have their signals counted (540 Buys / 531 Sells
  reconciled exactly inside the window) but no money statistics, because
  there is no local price series for them.
- Reconciliation: local file Buys 273 / Sells 269 = audited 273 / 269;
  repo (in-window) Buys 540 / Sells 531 = audited 540 / 531.

## Headline — matched set (32 names, matched per-name windows, closed episodes)

| Metric | Repo (Desk) | Local (C5-V3 daily) |
|---|---|---|
| Episodes (total / closed / open) | 172 / 167 / 5 | 175 / 169 / 6 |
| Win rate | **56.29%** | 49.70% |
| Median episode | **+1.27%** | −0.14% |
| Mean episode | +10.68% | +11.13% |
| Aggregate (sum of episode returns) | +1,784.3pp | **+1,880.5pp** |

Win rule (pre-registered): repo wins only if it beats local on median AND
win rate AND aggregate. Median ✓ repo, win rate ✓ repo, aggregate ✗ local
→ **repo does not win the audit**.

For context, the unmatched whole-book numbers (each source over its full
priced set) are in the harness report: local 269 closed, win 49.8%, median
−0.14% (exactly test #52); repo 167 closed, win 56.3%, median +1.27%. Both
sources trail buy-and-hold on every name with closed episodes — the same
structural finding as #52, now true of the Desk's grades too.

## Per-name callouts (matched windows)

| Name | Repo | Local | B&H (same window) |
|---|---|---|---|
| ORCL | 18 eps, win 66.7%, median +1.63%, compounded +72.06% | 8 eps, win 62.5%, median +1.82%, compounded +77.56% | +97.72% |
| CRWV | 7 eps, win 42.9%, median −13.81%, compounded −48.76% | 7 eps, win 14.3%, median −15.75%, compounded −62.59% | +21.82% |
| IREN | 2 eps, win 50.0%, compounded +32.54% | 0 episodes (never graded A) | +387.16% |
| MU | 11 eps (10 closed), win 30.0%, median −5.80%, compounded +6.74% | 12 eps (11 closed), win 27.3%, median −5.25%, compounded +593.57% | +1,329.67% |
| NVDA | 10 eps, win 60.0%, median +4.05%, compounded +274.79% | 6 eps, win 33.3%, median −3.89%, compounded +315.57% | +1,254.69% |

- **ORCL:** a wash. The Desk traded it far more often (18 vs 8 episodes)
  with a similar per-episode profile; local compounded slightly more on
  fewer trades. Both trail buy-and-hold. (The Desk's single famous
  Sep 2026 A+ round trip is inside these 18; it does not dominate them.)
- **CRWV:** the Desk's timing was *less bad*, not good — it traded CRWV
  7 times and compounded −48.8%. Local was worse (−62.6%, win rate 14.3%).
  Neither source avoided CRWV; the Desk lost less on it.
- **IREN:** the Desk graded IREN A for 78 sessions in-window and made
  2 closed trades, +32.5% compounded. Local grades never reached A
  (0 episodes) — the local system's IREN story is absence, the Desk's is
  two profitable-ish trades (1 of 2 won) that still trailed buy-and-hold
  by a wide margin.
- **MU:** the single biggest driver of the aggregate leg. Local sat
  through the great MU ride (compounded +593.6%); the Desk's grades
  chopped the same name into 11 episodes compounding +6.7%, median
  episode negative for both.
- **NVDA:** the Desk's per-episode quality was clearly better (win 60.0%,
  median +4.05% vs local 33.3% / −3.89%), but local's fewer, longer rides
  compounded slightly more (+315.6% vs +274.8%). Both are far behind
  buy-and-hold (+1,254.7%).

## Honesty caveats

- **(a) The repo history is a replay, not a record.** The exported
  `history/*.json` files are the Desk's point-in-time replay of each name
  under its *current* rules (the Desk itself labels them "Recalculated
  grade", not as-published-at-the-time); a rule change on her machine
  rewrites this history. The audited vintage is the 2026-11-04 export
  under policy `graded-equal-weight/5`. This is the cleanest
  machine-readable Desk series that exists — but it is not the grades as
  they were actually published on each historical date.
- **(b) Prices are local for both sides.** All money results use the
  local `close_adj` series, so results cover only the 32 overlapping
  names; the other 62 repo names contribute signal counts only.
- **(c) Local grades are the completed C5-V3 daily series** from test
  #50 (DeepSeek tone layer), the same series test #52 audited.

## Process disclosures (two deviations, both verified non-material)

1. **Harness bug fixed in place.** `head_to_head_audit.py` crashed on the
   real export (`TypeError` in `aggregate()`): `mean_exposure_pct`
   averaged over unpriced repo names whose exposure is null — a path the
   one-session smoke fragment never reached (it took the no-closed-episodes
   branch). Fix: one line, exclude null exposures from that mean. This
   statistic is not part of the win rule. After the fix, the built-in
   self-check against test #52's published results passes identically,
   which is the proof the fix did not change the audit machinery.
2. **Local window restored before running.** Tonight's 19:39 snapshot
   refresh had regenerated `grade_actions_daily.json` with one extra
   session (through 2026-11-11; 274 Buys), which made the self-check fail
   against #52's frozen window for reasons unrelated to the audit (one
   new session changes every buy-and-hold span). The audit therefore ran
   against a truncated copy
   (`incoming/local_actions_52window.json`, sessions ≤ 2026-11-10,
   counts recomputed: 273 Buys / 269 Sells), on which the self-check
   passes identically — i.e. the current file's history through Nov 10 is
   unchanged from what #52 used; only the extra session was new.

## Commands run

```
# clone: existing clone at hidden_files/repo-pa updated
git fetch origin && git checkout main && git pull --ff-only   # HEAD = 85167e9c

# export staged into the harness
cp -r <clone>/exports/grades incoming/grades-export           # 97 files

# panel build (loader default prices = local grade_actions_daily.json)
python3 load_repo_grades.py --source incoming/grades-export/history \
    --kind auto --out incoming/repo_panel
# -> incoming/repo_panel_panel.json / incoming/repo_panel_actions.json
#    94 names, 231,870 cells, 2015-01-02 -> 2026-11-04, validation clean

# machinery check on the restored #52 window
python3 head_to_head_audit.py --self-check \
    --local-actions incoming/local_actions_52window.json
# -> PASS — identical to chart_signal_backtest_results.json

# the audit
python3 head_to_head_audit.py --repo-panel incoming/repo_panel_panel.json \
    --local-actions incoming/local_actions_52window.json \
    --out-dir head-to-head-2026-11-11
```

Output dir: `files/repo-grade-ingestion/head-to-head-2026-11-11/`
(`head_to_head_report.md`, `local_results.json`, `repo_results.json`,
`local_trades.csv`, `repo_trades.csv`, `matched_headline.json`).
