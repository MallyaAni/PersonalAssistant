# Test #41 — the completed grading system: sentiment analyst implemented from the repo, Muse as the release reader

**Directive (Ani, 2026-11-09, confirmed three times):** Buddy generates the grades itself using the repo's exact implementation, with ONE difference — Muse is the release-reader model instead of the local DeepSeek. The repo-grade-export request is superseded. Pre-registered in `experiment-register.md` before any release was scored. Paper only: the running H3 paper trade was not touched; nothing live was rewired.

## Verdict in one paragraph

The model substitution **validates on the registered anchor**: under the configuration that produced Ani's record (REC — no value analyst, no veto), the completed system grades IREN **A at the January 2026 reset (2026-01-09)** and A on **all 20 January sessions**, driven by exactly the mechanism her commit describes — a bullish release (sentiment stance +1, score 0.81) over neutral tape. Under the *current* 5-analyst rule the same reset grades **C**, because the post-record additions (the value analyst, stance −1 that month, and the veto her own commit added *because of* this case) cap it regardless of the tone layer — that reading tests the veto/value additions, not the reader. My tone layer's own predictive strength is **weaker than the repo's stated DeepSeek figure** (rank IC 0.008, t 1.29, vs stated 0.039, t 3.0 — positive sign, not significant). In the sleeve, both completed variants **pass the standing gate** but **trail the no-sentiment control** (C5-EQ +218.6% vs control +271.0%, price-only); the entire C5-EQ gap is MU entry timing (Dec 10 vs Oct 14) — with MU banned from candidacy in both, C5-EQ (+252.5%) edges the control (+247.3%). **Recommendation: do not adopt the completed grades into the live snapshot or the paper trade on this evidence.** The desk is now fully implemented and reproducible here; whether it ever trades is Ani's call (decision section below).

## 1. Port fidelity

- **Rubric provenance: VERBATIM.** The reader prompt is the repo's own `prompts/trading/release_tone.md` (`release_tone/3`), extracted programmatically into `tone_layer/RUBRIC.md` and used unchanged as every scorer's instructions. Nothing was reconstructed. The one flag, registered in advance: the prompt, the JSON schema, the functional tests and `desk/plainly.py` all specify **continuous** scores (guidance/demand/pricing/capex in [−1, 1], supply_constrained in [0, 1]); the `sentiment.py` docstring and shorthand descriptions say −1/0/1. The verbatim prompt governed.
- **Reader calibration: PASS.** The repo's three pinned behaviour cases were scored through the same pipeline before the universe build: raised outlook → guidance 0.9, demand 0.9, capex 0.8, supply_constrained 0.9 (assertions: all > thresholds ✓); cut outlook → guidance −0.9, demand −0.8, capex −0.7 (✓); facts-only → guidance exactly 0, demand 0 (✓).
- **Machinery:** events, reaction dates and release text from the vendored repo `market/edgar.py`; features from the vendored `market/language.py` `tone_features` (verbatim, legacy path); the analyst exactly as `desk/sentiment.py` (SCORED legs tone_guidance, tone_demand, tone_guidance_change, tone_pricing; `has_tone` gate — no scored release, no view, never a neutral fill); rank_blend from the vendored `backend/market/baselines.py` (the module sentiment.py actually imports — byte-equivalent logic to the harness copy); stance/conviction via the repo `opinions.py` machinery (top/bottom 30%, persistence 3, sharpness 2.0); grading via `desk/grading.py` `grade_stances` logic incl. `analyst_weights` scaling and the bearish-core veto. Reader input truncated at 24,000 chars exactly as `release_tone.py` (truncation flag recorded per release).
- **Control checks (hard stops): ALL PASS.** The generalized grade function with sentiment absent reproduces the H2 grade panel exactly and conviction to 1e-9; the no-sentiment sleeve in the same script reproduces costed +270.3% (Sharpe 1.60, maxDD −21.1%), price-only +271.0% (G1 +44.7 / G2 +81.7 / G3 +40.7), the identical closed-trade list (`trades_grading_H2.csv`) and the open MU position.
- **Declared divergences** (registered in advance): cross-section = our 54-name universe (repo book ~90) — percentile ranks computed within our book, the standing replication convention; `tone_expiry` HARD (live in the repo only since 2026-10-01) NOT applied — the record-era desk carried tone with no expiry; the other four analysts are the validated replications, unchanged. **Reader freeze:** rubric + reader model were frozen before scoring (per the #42 safeguard); the layer is one consistent reader throughout.

## 2. Coverage — the tone layer

929 releases scored (Muse subagent readers, one release at a time, point-in-time: a release's scores use only its own text), 52 of 54 names. `has_tone` covers 86.5% of window name-sessions; sentiment stances split bull 25.4% / neutral 49.3% / bear 25.3%.

- Most names: 18–22 releases (quarterly cadence back to early 2022).
- Short by history: CRWV 6 (IPO 2025), SNDK 7, IREN 8, NBIS 8 (6-K funnel: 55 candidates → 8 results releases), CLS 8.
- **QQQ and SCHD: zero, structurally.** Both are ETFs with no CIK in the SEC's `company_tickers.json` — the repo's own lookup finds no issuer, so the repo desk has no tone for them either.
- **XOM: 2 releases.** The SEC mapping now points XOM at the 2025 holding-company CIK (2115436, "ExxonMobil Holdings Corp"); the pre-2025 filings sit under the old CIK. The repo's lookup inherits the same blind spot.
- **Structural zeros (has_tone = 1, scores 0 — the reader read the filing and found no outlook):** ARM (13 6-Ks that are cover notices pointing to a shareholder letter), EOG (20 exhibits that are data supplements without prose), COST (19 releases with no outlook section). COHR has 4 pointer-notice quarters scored 0, which resets its carried tone to flat for those quarters — exactly what the repo's reader would produce from the same exhibits.
- Non-release texts filed under item 2.02 were scored anyway, as the repo reader scores whatever the filing carries: IREN's May 2026 call transcript and July 2026 contract announcement, a WULF production update, an STX settlement notice, a CAT director announcement, a GOOGL blog-post filing, and similar. Each is flagged in its ticker's scoring record.
- Grade impact: adding sentiment changes **628 of 2,808 reset grades (22.4%)** — 479 upgrades, 149 downgrades. A/A+ name-resets rise from 253 (control, all A — A+ is impossible without the release-bullish channel) to **420 under C5-EQ** (187 A + 233 A+).

## 3. (a) Anchor check — IREN, January 2026

Reset 2026-01-09 (the grid's only January reset). Stances at the reset: fundamental 0, technical 0, **sentiment +1** (score 0.811), value **−1**, rotation 0. The tone in force is IREN's 2025-11-06 release (reaction 2025-11-07): guidance 0.9, demand 0.9, pricing 0.0, capex 0.8 — "Outlook is for AI Cloud ARR to reach $3.4 billion by the end of 2026, driven by the $9.7 billion Microsoft contract and expansion to 140,000 GPUs."

| System | Grade | Votes | Reading |
|---|---|---|---|
| REC (record configuration) | **A** | 1.0 | release-bullish + votes ≥ 1 → A |
| C5-EQ (current rule, equal weights) | C | 0.0 | sentiment +1 exactly offsets value −1 |
| C5-V3 (current rule, value ×3) | C | −1.38 | value dominates |
| CTRL (no sentiment) | C | −1.0 | the replication's known miss |

**Verdict per the registered rule: REC ≥ A → the model substitution is VALIDATED.** REC grades IREN A on all 20 January 2026 sessions. One honest qualification: REC produces **no A+ day** in January — with the other three analysts neutral, votes cap at 1.0, below the A+ bar of 2. Her commit's wording is "A and A+ grades"; the A half reproduces exactly, on the exact mechanism her commit names ("a bullish release and tape over bearish filings" — here bullish release over *bearish filings*: the value analyst's −1 is the filings leg). The A+ days in her record would have needed a second bullish analyst on those days, which our replication panels do not show for IREN that month (her ~90-name cross-section can shift percentile ranks at the margin; that is the one place the 54-name book could matter).

## 4. (b) Tone IC

Sentiment score panel vs beta-adjusted 20-session forward returns, per-session Spearman, sessions 2022-10-03 → last full forward window:

| | Mean IC | t-stat | Sessions | Names/session |
|---|---|---|---|---|
| **Muse (this layer)** | **0.008** | **1.29** | 1,009 | 46.6 |
| Repo-stated (DeepSeek) | 0.039 | 3.0 | — | — |

Positive sign, **not significant**, and roughly a fifth of the repo's stated figure. Readings, in order of how much I believe them: (i) my scores compress — pricing is 0 in the large majority of releases and guidance/demand cluster positive, so the blended cross-sectional dispersion the rank machinery feeds on is thinner than the score range suggests; (ii) the repo's figure was measured on its ~90-name book, where the same machinery has more cross-section to rank; (iii) a real possibility that remains open: DeepSeek's reads, tuned on this exact desk over time, carry information mine don't. The anchor shows the layer can produce the decisive stance where the record requires it; the IC says that, read-by-read, its ranking signal is weak. Both are reported; neither is spun.

## 5. (c) System comparison — flat H3 form, 2022-10-03 → 2026-11-06

Price-only (Ani's convention); costed alongside. Benchmarks: SPY +111.2% (Sharpe 1.24, maxDD −18.8%), QQQ +145.6%.

| Sleeve (80/20 blended) | Overall | Sharpe | maxDD | G1 | G2 | G3 | Gate |
|---|---|---|---|---|---|---|---|
| CTRL (no sentiment) | **+271.0%** | 1.60 | −21.1% | +44.7 | +81.7 | +40.7 | PASS |
| C5-EQ (completed, equal weights) | +218.6% | 1.48 | −21.1% | +45.5 | +63.6 | +32.6 | PASS |
| C5-V3 (completed, value ×3) | +253.1% | 1.55 | −21.1% | +51.4 | +74.9 | +33.3 | PASS |
| C5-EQ costed | +218.1% | 1.47 | −21.1% | +45.5 | +63.4 | +32.6 | PASS |
| C5-V3 costed | +252.6% | 1.55 | −21.1% | +51.4 | +74.7 | +33.2 | PASS |

- Both completed variants **pass the standing gate** (beat SPY and QQQ overall and in ≥2 of 3 sub-periods, drawdown and Sharpe legs fine) — and both **trail the control**: C5-EQ by 52.4pp, C5-V3 by 17.9pp. Passing the gate is not the bar that matters here; the control is.
- **Attribution:** every C5-EQ sleeve entry was an A+ (AVGO → ETN → NVDA → META → GE → MU) — the release-bullish channel is what picks. The deficit is one trade's timing: C5-EQ enters MU on 2025-12-10, two resets after the control's 2025-10-14 entry, missing the first leg of the run it still rides to +269%. With MU banned from candidacy in both systems (sleeve re-run, same method both sides): **C5-EQ +252.5% vs CTRL +247.3%** — ex-MU, the completed system is level-to-ahead. The sentiment layer did not damage the engine; it re-dealt the picks, and the re-deal happened to cost the one trade this window's H3 lives on. (Method note: this is a ban-and-rerun sensitivity, not the contribution-removal figure quoted for H3 in earlier tests; do not compare across methods.)
- C5-V3's path differs (AVGO held to Sep 2024, a GOOGL stint, MU Jul 2025 → Aug 2026, ends in SNDK) and lands between the two.
- Snapshot candidate (last reset, 2026-10-27) — C5-EQ A-list: CIFR, SNPS, META, MU, SNDK, AMAT, KLAC, CLS, CVX — vs the live replication's MU, SNDK, EOG, CVX, COP, META. File only; nothing is wired to it.

## 6. What Ani must decide

1. **Live adoption — the real question.** The completed system now exists, validated against her record at the anchor, and it *underperforms the replication it would replace* on the only full-window evidence available, with a tone IC well under the repo's stated figure. My recommendation: **do not feed completed grades into the live snapshot, and do not change the paper trade's engine for the Nov 24 reset.** The running paper trade keeps the definition it was approved under (its #42 safeguard says the same). If she wants the completed desk live anyway, that is her call to make explicitly — it is a judgement call about her own system, not something this test's numbers argue for.
2. **#42's gate.** #42 was registered to run "only after #41 validates" — the anchor validated, so by the letter of the registration #42 is unblocked. But #42's features include the tone layer's continuous scores, and leg (b) says those scores rank weakly here (IC 0.008). Whether to proceed as registered, or weigh the weak IC first, is her decision.
3. **`tone_expiry` HARD.** Any future live use must decide whether expiring stale tone (repo behaviour since 2026-10-01) applies; this build follows the record-era no-expiry rule.
4. **Reader operations.** Keeping the layer current means scoring each new earnings release as it files (a standing job, a few minutes per name per quarter) with the frozen rubric — any rubric or model change restarts the layer from zero (the #42 freeze rule). Worth deciding only if (1) ever becomes yes.

## Files

- `sentiment-implementation-2026-11-09.py` — build + validations (re-runnable; control checks are hard stops)
- `sentiment_implementation_results.json` — all numbers in this report
- `grades_completed_history.json` — 52 resets × 54 names, C5-EQ / C5-V3 / REC grades + C5-EQ actions + anchor detail
- `grades_completed_snapshot_candidate.json` — last-reset candidate snapshot (NOT wired anywhere)
- `tone_layer/` — `RUBRIC.md` (verbatim repo prompt), `SCORING_TASK.md`, `<TICKER>_releases.json` (harvested events + text), `<TICKER>.json` (929 scored records), `inputs/` (the exact 24k-char reader inputs)
- `build_tone_layer_harvest.py` — the EDGAR harvester (repo rules, resumable)
- `repo_port/` — vendored repo sources (market/edgar.py, market/language.py, market/baselines.py + desk references)
