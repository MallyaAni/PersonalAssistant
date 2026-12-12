# Test #46 — DeepSeek reader-swap re-run of test #41: the sentiment analyst with DeepSeek as the release reader

**Directive:** test #41 implemented the repo's sentiment analyst faithfully with ONE substitution — Muse as the release reader instead of Ani's local DeepSeek — and its registered follow-up was the reader-swap re-run: identical machinery, identical corpus, DeepSeek restored as the reader. Ani approved this VM joining her Tailscale network on 2026-11-10; the DeepSeek endpoint on her DGX Spark (vLLM, `deepseek-v4.1-flash-1017`, served over Tailscale Serve) was verified live from this VM the same day, unblocking the swap. **Pre-registered bar (agreed with Ani on 2026-11-09, before #41 ran; not moved): the swap is "worth it" iff DeepSeek's tone IC is near its repo-stated 0.039 AND statistically significant, and/or the DeepSeek-tone completed system beats the no-sentiment control CTRL (+271.0% price-only).** Paper only: nothing live was changed — no snapshot, paper trade, dashboard or cron was touched, and a PASS is a proposal to Ani, not an adoption.

## Verdict in one paragraph

**The swap PASSES the pre-registered bar — on both legs.** (1) DeepSeek's tone IC is **0.031 (t 5.37, 1,009 sessions)** — the same ballpark as the repo-stated 0.039 (the gap is ≈1.4 standard errors of the estimate) and decisively significant, where Muse's layer measured 0.009 (t 1.54, not significant) on the identical panel. The repo's stated figure, which #41 could not reproduce with a substitute reader, **replicates with the desk's own model**. (2) The completed system with DeepSeek tone **beats the no-sentiment control**: C5-EQ **+283.8%** and C5-V3 **+306.0%** price-only vs CTRL **+271.0%** — where the same variants with Muse's tone trailed it (+218.6% / +253.1%). The REC anchor validates again (IREN **A** at the 2026-01-09 reset, A on all 20 January sessions, sentiment score 0.814 vs Muse's 0.811 at the same reset). Control checks all pass exactly, so the comparison is clean: **the reader was the difference.** Per the registered terms this earns a proposal to Ani — adopt the DeepSeek-read tone layer (and with it the completed grades) — not an automatic change; what adoption would mean operationally is in the decision section.

## 1. Fidelity — what was identical, what the reader transport was

- **Corpus: identical.** The same 929 EDGAR EX-99.1 releases from #41's harvest (`tone_layer/<TICKER>_releases.json`), the same reader inputs (`tone_layer/inputs/`, release text truncated at 24,000 chars exactly as the repo reader truncates, truncation flag carried per release). Per-ticker record counts and accession sets match #41 exactly for all 51 harvested names; the completeness gate inside the analysis script passes on the DeepSeek layer (scored accessions == with-text harvest accessions, 929/929).
- **Reader contract: the repo's own.** Where #41's Muse readers worked from a task sheet built around the rubric, #46 calls the model the way the repo's reader does (`repo_port/reference/release_tone.py`): system message = the `release_tone/3` prompt body verbatim (`tone_layer/RUBRIC.md`, extracted from the repo prompt file in #41), user message = the release text alone, **temperature 0**, **max_tokens 300**, output constrained by the repo's own JSON schema (vLLM `json_schema` guided decoding, strict), values then clipped with the repo's `_clip`/`_opt` bounds verbatim. In transport terms #46 is *more* faithful to the repo's production reader than #41 was; the rubric text the model reads is byte-identical in both.
- **Scoring run:** 929 releases, concurrency ≤3 (her hardware), checkpointed release-by-release to `tone_layer_deepseek/checkpoint.jsonl`. **Zero failures, zero retries exhausted, zero schema fallbacks** — every release returned schema-valid JSON on the guided-decoding path.
- **Machinery: byte-identical logic.** The analysis script is #41's script with only the tone-frame directory, the reader label, and output filenames changed (67 diff lines, all in the header docstring and those substitutions). Vendored `tone_features`, the `desk/sentiment.py` analyst legs, `rank_blend`, `opinions.py` stance machinery, `grade_stances` variants (CTRL / C5-EQ / C5-V3 / REC), anchor check, tone-IC definition, sleeve machinery and corrected blended evaluation are unchanged.
- **Control checks (hard stops): ALL PASS, exactly as in #41.** Grade panel reproduces G2 exactly; conviction to 1e-9; costed CTRL +270.3%, price-only +271.0% (G1 +44.7 / G2 +81.7 / G3 +40.7); closed-trade list identical to `trades_grading_H2.csv`; open MU position reproduced. The no-sentiment side of the swap run is numerically the same object as #41's.
- **Reader calibration — the one #41 step not reproduced verbatim (declared, not silent).** #41 scored the repo's three pinned behaviour cases before the universe build. That test file (`backend/tests/functional/test_release_tone_behaviour.py`) was **not among the vendored sources** (the repo clone lived in /tmp and is gone; `repo_port/` carries `backend/market/*` and the desk reference modules only), so the formal pinned-case calibration could not be re-run for DeepSeek. Compensating checks, all passing: schema-valid output on 929/929 releases with no fallback; the anchor release read reproduces the record mechanism (below); extracted revenue matched Muse's extraction exactly on all 8 IREN releases; reader-vs-reader guidance correlation across the corpus is 0.87 (the readers agree on direction; DeepSeek reads with more amplitude — §2). This caveat is about the calibration *ceremony*, not about any number below: every figure in this report is computed from the full corpus by the verified machinery.
- **Standing divergences (same as #41, declared there):** cross-section = our 54-name universe (repo book ~90) — percentile ranks computed within our book; `tone_expiry` HARD not applied (record-era no-expiry rule); the other four analysts are the validated replications — sentiment is the only swapped input.

## 2. Coverage and reader character

929 releases scored, 51 of 54 names with ≥1 record (QQQ, SCHD, XLE have no harvest — ETFs with no CIK in the repo's lookup, same structural gap as #41 and as the repo desk itself). `has_tone` covers **86.5%** of window name-sessions — identical to #41, as it must be (same corpus, same alignment). Sentiment stance shares are near-identical (bull 25.7% / neutral 48.7% / bearish 25.6% vs Muse's 25.4 / 49.3 / 25.3).

The readers differ in *amplitude*, not direction. Across the 929 releases, DeepSeek's scores are systematically stronger and more dispersed than Muse's (guidance mean +0.42 vs +0.33, sd 0.45 vs 0.37; supply_constrained non-zero in 38.9% of releases vs Muse's 14.1%), and the two guidance series correlate at **0.87**. That is consistent with what the IC shows: the rank machinery feeds on cross-sectional dispersion, and DeepSeek's reads carry more of it — it commits where Muse hedged toward zero.

*Extraction note (no downstream effect):* the readers' extracted `revenue_usd_m` disagrees (>0.01) on 170 of 832 releases where both are non-null (GAAP vs segment/total readings). The extracted financials are carried on the tone record but do **not** enter `tone_features` or the sentiment analyst in this pipeline (verified in the vendored `language.py`: features are built from the five tone scores only), so this cannot move any figure below; it would matter only if the layer ever fed the fundamental analyst, which here is the replication panel.

## 3. (a) Anchor check — IREN, January 2026

Reset 2026-01-09. Stances at the reset: fundamental 0, technical 0, **sentiment +1 (score 0.814)**, value −1, rotation 0 — the same decomposition as #41 (Muse's score there: 0.811). The tone in force is IREN's 2025-11-06 release (reaction 2025-11-07), which DeepSeek reads at guidance 1.0, demand 1.0, pricing 0.0, capex 1.0 (Muse: 0.9 / 0.9 / 0.0 / 0.8).

| System | Grade | Votes | Reading |
|---|---|---|---|
| REC (record configuration) | **A** | 1.0 | release-bullish + votes ≥ 1 → A |
| C5-EQ (current rule, equal weights) | C | 0.0 | sentiment +1 exactly offsets value −1 |
| C5-V3 (current rule, value ×3) | C | −1.38 | value dominates |
| CTRL (no sentiment) | C | −1.0 | the replication's known miss |

**REC ≥ A → the anchor validates under DeepSeek as it did under Muse** — expected, since the anchor turns on one decisive read both readers make. REC grades IREN A on all 20 January 2026 sessions; **no A+ day** (votes cap at 1.0 with the other analysts neutral), the same qualification as #41: the A half of the record reproduces on the exact mechanism the commit names; the A+ half needs a second bullish analyst our panels don't show that month.

## 4. (b) Tone IC

Sentiment score panel vs beta-adjusted 20-session forward returns, per-session Spearman, sessions 2022-10-03 → last full forward window (identical definition and panel as #41):

| Reader | Mean IC | t-stat | Sessions | Names/session |
|---|---|---|---|---|
| **DeepSeek (this test)** | **0.031** | **5.37** | 1,009 | 46.6 |
| Muse (#41, saved results) | 0.009 | 1.54 | 1,009 | 46.6 |
| Repo-stated (DeepSeek, repo's book) | 0.039 | 3.0 | — | — |

DeepSeek's layer carries **3.3× Muse's IC and is significant at t 5.37**, where Muse's was indistinguishable from zero. Against the repo's stated 0.039: the point estimate is 79% of it, and the difference (≈0.008) is about 1.4 standard errors of this estimate (SE ≈ 0.0058) — i.e. **statistically indistinguishable from the stated figure on this book**, keeping in mind the stated figure was measured on the repo's ~90-name cross-section, so exact equality was never the expectation; the registered word was "near", and 0.031 vs 0.039 with this significance is near in any honest reading. #41's open hypothesis — "DeepSeek's reads, tuned on this exact desk over time, carry information mine don't" — is now the supported one: same texts, same rubric, same machinery; the only changed input is the reader, and the signal appears.

*Bookkeeping note:* #41's report prose and register row quote Muse's IC as 0.008 (t 1.29); #41's saved results JSON and rerun log — the artefacts this test diffed against — say 0.0094 (t 1.54). This report uses the saved-artefact figure. The discrepancy is in #41's prose, not its data, and is immaterial to every comparison here.

## 5. (c) System comparison — flat H3 form, 2022-10-03 → 2026-11-06

Price-only (Ani's convention); costed alongside. Benchmarks: SPY +111.2% (Sharpe 1.24, maxDD −18.8%), QQQ +145.6%.

| Sleeve (80/20 blended) | Overall | Sharpe | maxDD | G1 | G2 | G3 | Gate |
|---|---|---|---|---|---|---|---|
| CTRL (no sentiment) | +271.0% | 1.60 | −21.1% | +44.7 | +81.7 | +40.7 | PASS |
| **C5-EQ (DeepSeek tone)** | **+283.8%** | 1.58 | −20.4% | +44.9 | +70.7 | **+55.7** | PASS |
| **C5-V3 (DeepSeek tone)** | **+306.0%** | 1.63 | −22.2% | +51.4 | +73.1 | **+55.7** | PASS |
| C5-EQ costed | +283.0% | 1.58 | −20.4% | +44.8 | +70.5 | +55.6 | PASS |
| C5-V3 costed | +305.3% | 1.63 | −22.2% | +51.4 | +72.9 | +55.6 | PASS |
| *(memo: same variants, Muse tone — #41)* | *+218.6% / +253.1%* | *1.48 / 1.55* | *−21.1%* | | | | *PASS* |

- **Both DeepSeek-tone variants beat the control** — C5-EQ by +12.8pp, C5-V3 by +35.0pp — reversing #41, where both trailed. The reader swap is worth **+65pp (C5-EQ) / +53pp (C5-V3)** against the Muse-read layer on the identical system.
- **Where the gain sits:** G3 (the recent window, 2025-10-27 → 2026-11-06) — both variants +55.7% vs CTRL +40.7% and vs Muse-tone C5-EQ's +32.6%. The tone layer earns most in the recent regime; it gives some back in G2 (+70.7 / +73.1 vs CTRL +81.7), roughly holds G1.
- **Robustness (without-top-trade, same ban-and-rerun method both sides):** C5-V3 without its top trade (AVGO) is **+303.4%** — still well above CTRL's headline; its result is *not* one-trade-dependent (notably, DeepSeek's C5-V3 never holds MU, the trade #41's variants and the control both lean on). C5-EQ without its top (the open SNDK position) is +261.7% — below CTRL's headline +271.0% but above CTRL's own without-top +247.3%. C5-V3 is the stronger and sturdier of the two completed variants on this evidence; C5-EQ (the registered PRIMARY) clears the bar on its headline, which is what the bar specifies.
- **Paths:** DeepSeek C5-EQ: AVGO (+84.6%) → LLY (+7.2%) → ANET (+17.9%) → NVDA (+40.8%) → LLY (−14.8%) → KLAC (+13.7%) → WDC (+123.1%) → SNDK (open, entered 2025-11-11). The WDC ride is the trade Muse's layer missed (it sat in GE, then entered MU two resets late). C5-V3: AVGO held to Sep 2024 (+293.7%) → NVDA (−0.6%) → STX (−11.2%) → GOOGL (+8.5%) → KLAC (+13.7%) → WDC (+123.1%) → SNDK (open).
- **Grade mass:** sentiment under DeepSeek changes grades vs the other reader modestly (C5-EQ grades identical to #41's in 88.3% of 2,808 name-resets) but pushes more names over the A line: A/A+ name-resets under C5-EQ rise to **450** (258 A+) from Muse's 420 and the control's 253.
- Snapshot candidate (last reset, 2026-10-27) — DeepSeek C5-EQ A-list: SNPS, META, ETN, MU, STX, SNDK, AMAT, KLAC, CLS, COP. File only; nothing is wired to it.

## 6. Verdict against the pre-registered bar

The bar, fixed before #41 ran: **"worth it" iff (i) DeepSeek's tone IC is near the repo-stated 0.039 AND statistically significant, and/or (ii) the DeepSeek-tone completed system beats CTRL +271.0%.**

- **Leg (i): PASS.** IC 0.031 (vs stated 0.039; ≈1.4 SE apart — near), t 5.37 (significant; the repo's stated t was 3.0 on its own book).
- **Leg (ii): PASS.** C5-EQ +283.8% and C5-V3 +306.0%, both > CTRL +271.0% price-only (and costed: +283.0% / +305.3% vs +270.3%).

**VERDICT: PASS — the DeepSeek reader swap is worth it, on the criteria agreed in advance.** #41's conclusion ("do not adopt the completed grades on this evidence") was a statement about a *substitute reader's* layer, and it is superseded for the desk's own reader: with DeepSeek reading, the completed system beats the no-sentiment replication it would replace, its tone signal replicates the repo's stated strength, and its anchor behaviour matches Ani's record under the record configuration.

What this earns, per the registered terms, is a **proposal to Ani** — the natural form: score new releases with DeepSeek on the Spark as they file (the connection now exists and a full 929-release pass took about an hour at politeness-throttled concurrency; a quarterly per-name trickle is trivial by comparison), and consider feeding completed grades to the snapshot/paper-trade engine. **None of that is done by this test.** Open items that an adoption decision still has to settle, unchanged from #41: `tone_expiry` HARD (repo behaviour since 2026-10-01) is still NOT applied here; the H3 paper trade's registered safeguard keeps the Nov 24, 2026 reset on the no-sentiment engine regardless; and the endpoint model is a quantized local build (`deepseek-v4.1-flash-1017`, EXL3 2.75bpw) — whether it is the same build that produced the repo's stated 0.039 is not verifiable from here, though its measured behaviour (0.031, t 5.37) is consistent with that claim.

## 7. What Ani must decide

1. **Adoption.** Feed completed (DeepSeek-tone) grades into the live snapshot and/or the paper trade? This test's numbers now argue *for* it — the first time the completed system has beaten the control it would replace. If yes, the remaining design choices are the `tone_expiry` question and which variant is primary (registered primary is C5-EQ; C5-V3 is stronger and sturdier in this window — switching primaries on that basis alone would be variant-shopping on one window, and is flagged as such).
2. **Reader operations.** Keeping the layer current means scoring each new earnings release on the Spark as it files, rubric and model frozen (any change restarts the layer, per the #42 freeze rule). The Tailscale path built for this test makes that a small standing job — worth standing up only if (1) is yes.

## Files

- `score_tone_layer_deepseek.py` — the DeepSeek scorer (repo reader contract; checkpointed, resumable; concurrency ≤3)
- `tone_layer_deepseek/` — `<TICKER>.json` (929 scored records, #41 format), `checkpoint.jsonl` (the append-only scoring checkpoint), `failures.jsonl` (absent — zero failures)
- `deepseek_scoring_run.log` — scoring run log (929/929, 0 failures)
- `deepseek-reader-swap-2026-11-10.py` — #41's analysis script with tone-dir/label/output substitutions only (control checks are hard stops)
- `deepseek_swap_results.json` — all numbers in this report
- `grades_completed_history_deepseek.json` — 52 resets × 54 names, C5-EQ / C5-V3 / REC grades (DeepSeek tone) + anchor detail
- `grades_completed_snapshot_candidate_deepseek.json` — last-reset candidate snapshot (NOT wired anywhere)
- `deepseek_swap_run.log` — analysis run log
