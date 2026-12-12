# Repo-parity patch — local-patch route (2026-11-11)

**Verdict: DO NOT SHIP.** The six known divergence mechanisms between the live
grading harness and Ani's repo desk (`MallyaAni/PersonalAssistant`, clone HEAD
`ed4c16bd`) were patched faithfully in an isolated candidate path and
re-measured against every repo-committed grade record that exists. The patch
does **not** improve parity on the repo's primary evidence basis, does **not**
fix the ORCL September 2026 episode Ani flagged, and its signals make
materially **less** money than the current live grades on the live (C5-V3)
basis. The remaining gap is an input/universe gap — the repo grades a 94-name
book cross-sectionally from the anios MarketStore with a different tone
vintage — not a formula gap that a local patch can close. Nothing was shipped:
live grades, dashboard data, snapshot crons and all paper tracks are byte-for-
byte untouched by this work (hash table in §10; two files changed today were
changed by the main chat's own live snapshot refresh, not by this task — see
§10).

Run on Buddy's lead authority after Ani re-raised the issue 2026-11-11
("plus orcl historical signals also dont look right", "i dont think you
checked every ticker") and set the acceptance standard for the charts
("i want the charts to be 100% accurate to the daily grading and live strategy
like those were given in the past to visually verify"). This record follows the
blocked-fix record `files/repo-parity-fix-2026-11-11.md`; where that record
said a faithful local replication could not be built, this one built the
closest local candidate and measured it — the measurement confirms the earlier
conclusion.

## 1. What was done, and the controls

Two isolated processes (the vendored repo-port `backend` package and the repo
clone's `backend` package cannot coexist in one interpreter):

- **Process A** (`hidden_files/repo_parity_patch/build_a.py`) ran the **live
  path exactly** — `h3_paper_update.build_panels` +
  `completed_grades.completed_from_panels` — through the 2026-11-10 close:
  panel of 1,219 sessions (2022-01-03 – 2026-11-10), anchor offset 188,
  `stance_check=True`, `ctrl_match=True`. Live C5-V3 last-session distribution
  C36 / B14 / A2 / A+2.
- **Process B** (`build_b.py`) rebuilt the candidate in the clone world. Before
  any patch mechanism was switched on, the clone-world harness **reproduced
  the live grades cell-for-cell** (EQ and V3 identical on all 65,826
  name-sessions), reproduced the live sentiment stances exactly, matched
  `grade_actions_daily.json` on **55,674 / 55,674 cells (0 mismatches)**, and
  reproduced the shipped `grade_markers_daily.json` exactly. The patch was
  then applied on top of that verified control, one combined candidate (all
  six mechanisms), in a snapshot-specific path only. The shared H3 benchmark
  engine (`h3_paper_update.build_panels`) and every paper-track file were
  never modified.

Patched vs live, the candidate changes **13,182 of 65,826 EQ cells (20.0%)**
and **15,344 of 65,826 V3 cells (23.3%)** — the mechanisms are real and they
bite. Patched V3 last-session distribution: C35 / B15 / A2 / A+2.

## 2. Repo evidence inventory

Every repo-committed grade record in the clone was enumerated:

| Evidence | Content | Strength |
|---|---|---|
| `docs/research/strategy-initial-publication-2026-10-20.json` | Full-book grade_signals, 94 names, session 2026-10-19 | Primary |
| `docs/research/strategy-observed-initial-publication-2026-10-20.json` | Identical grade_signals | Corroboration |
| `docs/research/strategy-observed-book-proof-2026-10-20.json` | Identical grade_signals | Corroboration |
| `NEXT_SESSION.md` (clone docs) | ORCL episode: "original graded-equal-weight/5 history has Sep15,2026 A+ BUY target 9.0909%, then Sep18 B SELL target0" (ORCL earnings reaction_date 2026-09-11); 2026 narratives for SNDK / MU / CRWV; IREN January-2026 veto narrative | Primary for those names |
| `grade-led-delivery-proof-2026-10-13.json` | Delivery proof artefact, no additional per-name grade history beyond the above | — |
| `desk.json`, `grade_parity.json` | **Do not exist in the clone** | — |
| 2026-05-31 IREN desk-history study | Excluded: ambiguous provenance, possibly synthetic | Excluded |

The three snapshot files carry **identical** grade_signals, so the
2026-10-19 book is one evidence point corroborated three times. Overlap with
our 54-name live universe: **32 names**. The repo book has 94 names; 22 of our
54 live names are not in the repo book at all, and the repo ranks
cross-sectionally over its full book — percentile ranks computed over 54 names
cannot reproduce ranks computed over 94.

## 3. Per-ticker match table — 2026-10-19 snapshot (32 overlapping names)

Repo grade vs live and patched, on both bases (EQ = equal-weight, the basis of
the repo's committed history; V3 = C5-V3 value-weighted, the live basis):

| Ticker | Repo | Live EQ | Live V3 | Patched EQ | Patched V3 |
|---|---|---|---|---|---|
| AAPL | C | C | C | C | C |
| AMAT | C | A | B | A | B |
| AMD | C | B | C | B | C |
| ANET | C | C | C | C | C |
| APLD | C | C | B | C | B |
| ARM | C | C | C | C | C |
| ASML | C | C | C | C | C |
| AVGO | C | C | C | B | B |
| CDNS | C | C | C | A | B |
| CIFR | C | C | C | C | C |
| COHR | A | A+ | A+ | A+ | A+ |
| CORZ | B | C | C | C | B |
| CRDO | C | C | C | C | C |
| CRWV | C | B | B | B | B |
| ETN | C | A+ | A+ | A+ | A+ |
| GOOGL | C | C | C | C | C |
| IREN | C | C | C | C | C |
| KLAC | C | C | C | C | C |
| LRCX | C | A | B | A | B |
| META | C | B | B | B | B |
| MSFT | C | C | C | C | C |
| MU | A | A+ | A+ | A+ | A+ |
| NBIS | C | C | C | C | C |
| NVDA | B | B | C | A | B |
| ORCL | B | C | B | C | B |
| PLTR | B | B | C | B | C |
| SNDK | A+ | A+ | A | A+ | A+ |
| SNPS | A | A | B | A | B |
| STX | B | A+ | A | A+ | A |
| TSM | A | C | C | B | B |
| WDC | C | A+ | A+ | A | B |
| WULF | C | C | C | C | C |

**Match rates (of 32):**

| Basis | Live | Patched | Δ |
|---|---|---|---|
| EQ (repo's committed basis) | **19/32 (59.4%)** | **16/32 (50.0%)** | **−3, worse** |
| V3 (live basis) | 16/32 (50.0%) | 17/32 (53.1%) | +1 |

The patch makes the primary basis **worse**: it breaks NVDA on EQ (B→A vs repo
B), CDNS (C→A vs repo C) and AVGO (C→B vs repo C), and only partially closes
TSM (C→B vs repo A). On V3 it nets a single name (SNDK A→A+; CORZ C→B is an EQ
-only fix, on V3 CORZ was already B). A 32-name, single-session sample is
small, but the direction on the basis the repo actually committed is negative,
and there is no other full-book evidence point to outweigh it.

## 4. The ORCL episode — NOT fixed

Repo record (NEXT_SESSION.md): ORCL graded **A+ on 2026-09-15 → B on
2026-09-18**, equal-weight basis. Every local variant, before and after the
patch:

| Date | Repo (EQ) | Live EQ | Live V3 | Patched EQ | Patched V3 |
|---|---|---|---|---|---|
| 2026-09-15 | A+ | C | B | C | B |
| 2026-09-18 | B | C | B | C | B |

Diagnosis: on 2026-09-15 the live analyst stances for ORCL are F 0, T −1,
V +1, R 0, S −1. The sentiment stance flipped bearish that session on its
percentile rank even though the raw tone score stayed positive (0.403), and
the technical score was bearish (~0.31–0.42). A repo A+ requires a bullish
sentiment stance and ≥2 net bullish votes; that combination is **unattainable
from the local inputs on that date**. NEXT_SESSION.md itself notes the repo's
stored tone scores for this period are "September-2026 re-reads" — a different
tone vintage from our DeepSeek layer. Ani's headline case is a tone-vintage
and universe artefact, not a formula bug the patch can reach.

## 5. Repo narrative checks (2026)

| Narrative (repo) | Live EQ | Live V3 | Patched EQ | Patched V3 |
|---|---|---|---|---|
| SNDK "A+ every session" in 2026 (200 sessions through 2026-10-19) | ✓ 200/200 | ✗ 193/200 | ✓ 200/200 | ✓ 200/200 |
| MU "A+ 107 sessions" | all four variants reach a cumulative 107 A+ sessions on 2026-06-05; totals 181/200 through 2026-10-19 — consistent, non-discriminating | | | |
| CRWV "C all year" (C sessions of 200 through 2026-10-19) | ✗ 28 | ✗ 20 | ✗ 30 | ✗ 0 |
| IREN Jan 2026 veto case (repo: the veto removes a January A-grade episode; max grade over the 20 Jan sessions) | A ✗ | B ✓ | A ✗ (18 of 20 sessions grade A — the patch *creates* the episode the veto exists to remove) | B ✓ |

No variant reproduces CRWV's narrative. Patched EQ fails the IREN veto
narrative outright.

## 6. The six mechanisms, as patched

1. **Tone expiry (HARD).** Clone `tone_expiry.on_load`: readings older than
   1.5× cadence are zeroed; live since 2026-10-01 in the repo. The live
   `completed_grades.py` never applied it. Applied to the clone-language tone
   chain: **898 of 55,087 tone cells expired**.
2. **Book sides.** Repo `universe.book_sides` moves exactly 9 names vs the
   live harness: AAPL, ANET, GOOGL, META, ETN, COHR, CRDO software→ai; PLTR,
   ORCL ai→software. (CLS keeps the live "software" — the repo assigns it no
   side.)
3. **Value analyst.** Repo `levels_pit.versions_levels` on the local EDGAR
   payloads (51 of 54 tickers have usable versions; non-strict clock, filed ≤
   session): revenue = latest quarter × 4.0 (live uses a TTM sum); market cap
   = split-adjusted shares × unadjusted close; TSM treated as non-USD
   reporting (monetary levels NaN) with shares ÷ 5.0 ADR ratio. The repo
   cheapness formula itself is identical in form to the harness's — only the
   levels change.
4. **Rotation carry.** Repo zeroes the rotation stance on regime-gated rows;
   the live harness carried it. **595 of 1,219 rows zeroed** in the candidate.
5. **Technicals.** Repo NaN-skipping, count-gated EMA on **adjusted** close
   for E21/E50; repo weekly EMA on Mon–Fri session-week buckets for W21;
   repo `band_position` on adjusted close; RANGE60 from adjusted high/low
   windows. (Sign-trend formulas verified identical to the repo's
   `level_features`; momentum unchanged.)
6. **Fundamentals.** Clone `fundamental_features.features()` with the
   `opine_corrected` formula (legs: revenue YoY, revenue QoQ, gross margin,
   revenue acceleration; percentile ranks; ≥2 finite legs required).

**Splits** (needed by mechanism 3; the local price cache stores split-adjusted
closes throughout, so splits cannot be detected from prices — they were
detected from steps in the filed share-count series, day = first post-split
filing's basis date):

Applied (clean ratio ≥1.9, within 2% of {2,3,4,5,10,20}):

| Ticker | Ratio | Date |
|---|---|---|
| ANET | 4.0 | 2022-02-15 |
| ANET | 4.0 | 2025-02-19 |
| GOOGL | 20 | 2022-07-27 |
| AVGO | 10 | 2024-09-11 |
| NVDA | 10 | 2024-08-28 |
| LRCX | 10 | 2024-10-28 |
| KLAC | 10 | 2026-08-06 |
| WMT | 3 | 2024-03-15 |

(ANET verified real: two 4:1 splits; the filed share chain 76.8M → 307.8M →
1,261.1M is consistent.)

Excluded after inspecting the runs — capital-structure/tag artefacts, not
splits: WULF 52.807× (2022-05-16, 2.0M stub count) and 1.451× (2023-03-31,
dilution); CORZ 9.166× (2022-03-30, post-restructuring base) and 1.452×
(2024-08-07, issuance); CRWV 1.952× (2025-08-13, second share class entering
filings).

**Documented but not patched** (named divergences left out of the candidate,
so the record is honest about what "patched" means): the repo's rotation
spread uses beta-residual baskets and its ai_trend is a trailing sum of the
residual basket plus benchmark, where the harness uses raw basket log-return
differences; repo participation gating is approximated. Weights scaling was
checked before this task and is **not** a divergence; it was not touched. The
`opine_current` variant of the fundamentals path was not run as a sensitivity
— a limitation of this record.

## 7. Gate A — chart accuracy (Ani's 100% standard)

### 7a. Current live dashboard vs the daily-grading source files — PASS, 100%

Method: every ticker's chart payload was pulled from the dashboard itself
(`gettickerdetail` for all 54 tickers, plus `getdashboard`), and reconciled
programmatically against `grade_actions_daily.json`,
`grade_markers_daily.json`, and the `daily_grades` block, by
`hidden_files/repo_parity_patch/reconcile.py` (results:
`hidden_files/repo_parity_patch/reconcile.json`).

- **Markers: 54/54 tickers pass.** The charts carry **564 markers** in total —
  529 history markers (Buy/Sell at A-streak transitions, from
  `grade_actions_daily.json`) and 35 sleeve markers (from
  `grade_markers_daily.json`) — and the expected side counts are identical
  (529 + 35). Every marker matches on date, type, grade letter, price
  (adjusted close) and conviction; every pct-before/after on sleeve markers
  matches. No missing markers, no extra markers, on any of the 54 tickers.
- **Grade letters:** 552 of 564 markers carry a `gradeLabel` equal to their
  grade; **0 carry a wrong letter**. The 12 with no label are all sleeve
  *entries* placed mid-streak on sessions where the grade letter did not
  change that session (verified per marker against the actions file) — the
  letter is drawn only at a letter change, which is Ani's standing chart rule.
  The `grade` field itself is present and correct on all 564.
- **Current grades: 54/54.** The dashboard's `dailyGrades` agree with the
  last row of `grade_actions_daily.json` (2026-11-10 close) on grade, prior
  grade and action for all 54 names, convictions to rounding (max |Δ|
  0.0005).
- **One named vintage observation (not a chart defect):** `grades.json`'s
  `daily_grades` block was refreshed by the live snapshot pipeline at
  13:15:49 ET today (its `grades_as_of` is 2026-11-11, intraday) — after the
  07:40 ET run that produced the actions file and the dashboard grades. Against
  that newer vintage, grade letters agree 53/54 (META: A+ intraday vs B at the
  Nov 10 close), prior grades 53/54 (IREN), and convictions differ on 49 names
  (max |Δ| 0.82, CRWV). The dashboard faithfully renders the files it is fed;
  the files themselves were at different vintages at pull time. If the
  surfaces must be vintage-locked, that is a pipeline scheduling change, not a
  rendering fix.
- **Live strategy surface: exact.** Dashboard `strategyTrack` vs
  `files/challenger-paper-trading/status.json`: all 12 compared fields match
  (regime INDEX, w 0, total value 10025.33569245795, peak, drawdown 0, cash 0,
  sessions since start 1, first session 2026-11-10, last processed
  2026-11-10, inception 2026-11-09, judgement 2027-05-03, data status ok).
  Dashboard `c5v3Track` vs `files/c5v3-paper-trading/status.json`: all 8
  compared fields match (cash 10000, total value 10000, started false, first
  reset 2026-11-24, judgement 2027-05-03, sessions 0, no open position, data
  status ok).

### 7b. What the patch would change on the charts (candidate, NOT rendered)

The candidate was never loaded into the dashboard, so there is no
candidate-side chart to reconcile — the computed diff stands as the candidate
Gate A evidence:

- Transition (history) markers, V3 basis: **542 live → 576 patched**; marker
  sets change for **41 of 54 tickers**:

| Ticker | Live | Patched | | Ticker | Live | Patched |
|---|---|---|---|---|---|---|
| IREN | 0 | 4 | | LRCX | 12 | 6 |
| WULF | 0 | 6 | | ASML | 18 | 18 |
| CIFR | 0 | 2 | | PLTR | 0 | 6 |
| CORZ | 4 | 2 | | ORCL | 16 | 30 |
| APLD | 0 | 26 | | AMAT | 8 | 18 |
| NBIS | 2 | 6 | | KLAC | 14 | 6 |
| CRWV | 14 | 14 | | CLS | 14 | 16 |
| AAPL | 0 | 8 | | KO | 24 | 22 |
| ANET | 30 | 4 | | PG | 4 | 4 |
| SNPS | 4 | 12 | | JNJ | 6 | 8 |
| CDNS | 0 | 6 | | NEE | 34 | 18 |
| GOOGL | 14 | 30 | | WMT | 14 | 14 |
| META | 18 | 16 | | GE | 24 | 22 |
| TSM | 30 | 26 | | LIN | 24 | 24 |
| ETN | 36 | 36 | | LLY | 20 | 16 |
| COHR | 30 | 26 | | UNH | 14 | 14 |
| AMD | 6 | 8 | | SLB | 6 | 12 |
| AVGO | 8 | 4 | | CAT | 10 | 8 |
| NVDA | 12 | 8 | | MU | 23 | 27 |
| STX | 23 | 19 | | WDC | 25 | 17 |
| SNDK | 1 | 7 | | | | |

  (Counts can be equal while the marker sets differ — e.g. ETN 36→36, CRWV
  14→14 — those names' markers move dates/grades. Full per-name marker lists,
  live and patched: `hidden_files/repo_parity_patch/gates.json`.)

- Sleeve markers change for **15 names** — under the patch the sleeve's held
  name changes identity in several eras (live sleeve count → patched):
  AVGO 8→0, CLS 2→0, COHR 0→8, ETN 0→5, GE 0→12, GOOGL 2→2 (different dates),
  KLAC 4→0, LLY 2→3, LRCX 0→2, MU 3→2, NVDA 6→0, ORCL 0→10, SNDK 3→1,
  STX 3→6, WDC 2→2 (different dates). The patched sleeve control reproduces
  its own shipped-equivalent exactly (control check in `gates.py`).

### 7c. Visual verification charts (PNG)

Full-history daily charts with grade markers, live vs patched, saved under
`files/` — ORCL and IREN in both versions, plus a patched chart for every
other ticker whose markers change (43 files):

`repo-parity-patch-2026-11-11-ORCL-live.png`, `…-ORCL-patched.png`,
`…-IREN-live.png`, `…-IREN-patched.png`, and `…-<TICKER>-patched.png` for
WULF, CIFR, CORZ, APLD, NBIS, CRWV, AAPL, ANET, SNPS, CDNS, GOOGL, META, TSM,
ETN, COHR, AMD, AVGO, NVDA, MU, STX, WDC, SNDK, LRCX, ASML, PLTR, AMAT, KLAC,
CLS, KO, PG, JNJ, NEE, WMT, GE, LIN, LLY, UNH, SLB, CAT.
(Full paths: `hidden_files/repo_parity_patch/pngs.json`.)

## 8. Gate B — per-signal money audit (price-only, no costs)

Convention (standing): an episode enters at the adjusted close of the first
A/A+ session of a streak and exits at the adjusted close of the first sub-A
session; from the 2022-10-03 anchor; open episodes are marked at the
2026-11-10 close and reported separately.

### Aggregates

| Variant | Episodes | Closed | Open | Mean (closed) | Median (closed) | Win rate | Sum (closed) | Mean (all, marked) |
|---|---|---|---|---|---|---|---|---|
| **Live V3** | 273 | 269 | 4 | **+7.84%** | −0.14% | 49.8% | **+21.10** | +13.96% |
| **Patched V3** | 290 | 286 | 4 | **+5.18%** | −0.15% | 49.7% | **+14.80** | +7.42% |
| Live EQ | 291 | 285 | 6 | +5.71% | −0.23% | 48.1% | +16.26 | +13.59% |
| Patched EQ | 316 | 309 | 7 | +6.19% | 0.00% | 49.8% | +19.12 | +8.23% |

(Sums are cumulative per-episode returns, e.g. +21.10 = +2,110% summed across
269 closed episodes.)

Read: the patched candidate is money-positive in aggregate, so the brief's
literal tripwire ("if the patched signals do not make money in aggregate") is
not triggered — but on the **live basis (V3)** the patch is materially worse
than what is already live: mean +5.18% vs +7.84%, sum +14.80 vs +21.10,
all-marked +7.42% vs +13.96%, on *more* episodes (290 vs 273). The damage is
concentrated where the patch rewrites the strongest live histories: MU live
+67.5% mean (12 closed) → patched −2.0% (14); NVDA +64.1% (6) → −3.2% (4);
AVGO +48.0% (4) → +0.2% (2); CLS +20.3% (7) → −3.8% (8). Patched EQ is
slightly better than live EQ on closed episodes (+6.19% vs +5.71%) but EQ is
not the live basis, its parity got worse (§3), and its all-marked mean is much
worse (+8.23% vs +13.59%). One patched outlier deserves naming: CORZ's entire
patched-V3 record is a single +201.2% episode; even carrying it, patched V3
trails live V3 by 6.30 of sum.

### ORCL — full trade lists

**Live V3 (8 episodes, all closed; mean +8.62%, sum +0.69):**

| Entry | Grade | Entry px | Exit | Grade | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|---|
| 2023-04-20 | A+ | 90.88 | 2023-08-03 | B | 110.17 | +21.22% | 72 |
| 2023-08-11 | A | 108.74 | 2023-09-14 | C | 109.31 | +0.53% | 23 |
| 2024-07-12 | A | 141.13 | 2024-08-08 | B | 125.72 | −10.92% | 19 |
| 2025-02-20 | A | 172.39 | 2025-02-27 | B | 161.38 | −6.39% | 5 |
| 2025-03-10 | A | 145.74 | 2025-03-13 | B | 144.63 | −0.76% | 3 |
| 2025-05-30 | A | 162.72 | 2025-06-12 | B | 196.46 | +20.74% | 9 |
| 2025-06-23 | A | 203.52 | 2025-09-12 | C | 287.82 | +41.42% | 57 |
| 2026-05-12 | A+ | 185.50 | 2026-06-15 | B | 191.26 | +3.11% | 23 |

**Patched V3 (15 episodes, all closed; mean +6.51%, sum +0.98):**

| Entry | Grade | Entry px | Exit | Grade | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|---|
| 2022-10-13 | A | 61.99 | 2022-10-17 | B | 63.72 | +2.79% | 2 |
| 2022-10-25 | A | 69.54 | 2022-12-12 | B | 77.28 | +11.13% | 33 |
| 2023-03-27 | A | 86.03 | 2023-03-30 | B | 86.38 | +0.41% | 3 |
| 2023-04-18 | A | 92.46 | 2023-09-14 | B | 109.31 | +18.23% | 103 |
| 2024-01-29 | A+ | 110.23 | 2024-02-09 | B | 113.03 | +2.54% | 9 |
| 2024-03-06 | A+ | 108.79 | 2024-03-25 | B | 122.17 | +12.30% | 13 |
| 2024-04-17 | A | 115.36 | 2024-04-25 | B | 111.69 | −3.19% | 6 |
| 2024-05-20 | A+ | 121.05 | 2024-06-03 | B | 115.96 | −4.21% | 9 |
| 2024-06-11 | A+ | 120.43 | 2024-08-13 | B | 130.89 | +8.69% | 43 |
| 2024-12-12 | A+ | 171.30 | 2025-01-10 | B | 151.33 | −11.66% | 18 |
| 2025-01-29 | A+ | 158.70 | 2025-03-19 | B | 149.32 | −5.91% | 34 |
| 2025-04-17 | A+ | 126.43 | 2025-04-30 | B | 138.33 | +9.41% | 8 |
| 2025-05-09 | A+ | 147.78 | 2025-06-11 | B | 173.38 | +17.32% | 22 |
| 2025-06-24 | A | 211.61 | 2025-09-15 | C | 297.63 | +40.65% | 57 |
| 2026-05-13 | A+ | 188.41 | 2026-05-20 | B | 186.82 | −0.84% | 5 |

Note: neither variant has any ORCL episode in September 2026 — the repo's
A+ Buy of 2026-09-15 does not exist in either (see §4).

**Live EQ (14 episodes, all closed; mean +9.86%):** 2022-10-03 A @59.67 →
2022-10-05 B @63.04 (+5.64%, 2); 2022-11-07 A @72.97 → 2022-11-18 B @75.81
(+3.90%, 9); 2023-03-14 A @80.70 → 2023-08-03 B @110.17 (+36.51%, 98);
2023-08-11 A+ @108.74 → 2023-09-14 C @109.31 (+0.53%, 23); 2024-01-30 A
@110.62 → 2024-02-08 C @113.06 (+2.21%, 7); 2024-03-12 A @123.59 →
2024-03-25 C @122.17 (−1.14%, 9); 2024-04-08 A @120.50 → 2024-04-11 C @119.81
(−0.57%, 3); 2024-04-17 A @115.36 → 2024-04-25 C @111.69 (−3.19%, 6);
2024-05-20 A @121.05 → 2024-06-03 C @115.96 (−4.21%, 9); 2024-06-11 A @120.43
→ 2024-08-22 C @134.61 (+11.78%, 50); 2024-12-12 A @171.30 → 2025-01-10 C
@151.33 (−11.66%, 18); 2025-01-27 A @155.03 → 2025-03-13 B @144.63 (−6.71%,
32); 2025-05-09 A @147.78 → 2025-09-12 C @287.82 (+94.76%, 86); 2026-05-12 A+
@185.50 → 2026-06-15 B @191.26 (+3.11%, 23).

**Patched EQ (14 episodes, all closed; mean +12.83%):** 2022-11-08 A @71.92 →
2022-11-18 B @75.81 (+5.41%, 8); 2022-12-07 A @74.91 → 2022-12-12 B @77.28
(+3.17%, 3); 2023-03-14 A @80.70 → 2023-04-05 B @90.56 (+12.22%, 16);
2023-04-18 A @92.46 → 2023-09-14 B @109.31 (+18.23%, 103); 2024-01-29 A
@110.23 → 2024-02-09 B @113.03 (+2.54%, 9); 2024-03-06 A @108.79 → 2024-03-25
B @122.17 (+12.30%, 13); 2024-04-17 A @115.36 → 2024-04-25 B @111.69 (−3.19%,
6); 2024-05-20 A @121.05 → 2024-06-03 B @115.96 (−4.21%, 9); 2024-06-11 A
@120.43 → 2024-08-13 B @130.89 (+8.69%, 43); 2024-12-12 A+ @171.30 →
2025-01-10 B @151.33 (−11.66%, 18); 2025-01-27 A @155.03 → 2025-03-19 B
@149.32 (−3.68%, 36); 2025-04-17 A+ @126.43 → 2025-04-30 B @138.33 (+9.41%,
8); 2025-05-09 A+ @147.78 → 2025-09-15 C @297.63 (+101.40%, 87); 2026-05-13 A
@188.41 → 2026-05-20 B @186.82 (−0.84%, 5).

### Per-name Gate B (V3, closed episodes: mean return)

| Ticker | Live n | Live mean | Patched n | Patched mean |
|---|---|---|---|---|
| AAPL | 0 | — | 4 | −1.1% |
| AMAT | 4 | +4.0% | 9 | +4.3% |
| AMD | 3 | +16.1% | 4 | −3.9% |
| ANET | 15 | −1.8% | 2 | −0.2% |
| APLD | 0 | — | 13 | +11.3% |
| ARM | 0 | — | 0 | — |
| ASML | 9 | −0.3% | 9 | +0.1% |
| AVGO | 4 | +48.0% | 2 | +0.2% |
| CAT | 5 | +0.4% | 4 | +0.5% |
| CDNS | 0 | — | 3 | −0.8% |
| CIFR | 0 | — | 1 | −16.0% |
| CLS | 7 | +20.3% | 8 | −3.8% |
| COHR | 15 | +2.3% | 13 | +2.9% |
| COP | 0 | — | 0 | — |
| CORZ | 2 | +3.2% | 1 | +201.2% |
| COST | 0 | — | 0 | — |
| CRDO | 0 | — | 0 | — |
| CRWV | 7 | −12.9% | 7 | −13.3% |
| CVX | 0 | — | 0 | — |
| EOG | 0 | — | 0 | — |
| ETN | 18 | +2.1% | 18 | +2.2% |
| GE | 12 | +8.0% | 11 | +16.0% |
| GOOGL | 7 | +0.5% | 15 | +1.0% |
| HD | 0 | — | 0 | — |
| IREN | 0 | — | 2 | −7.4% |
| JNJ | 3 | +4.2% | 4 | +2.7% |
| JPM | 0 | — | 0 | — |
| KLAC | 7 | +8.0% | 3 | −3.5% |
| KO | 12 | −0.2% | 11 | +0.2% |
| LIN | 12 | +1.0% | 12 | +1.1% |
| LLY | 10 | +2.4% | 8 | +2.1% |
| LRCX | 6 | +10.9% | 3 | +14.8% |
| META | 9 | +1.9% | 8 | +1.2% |
| MSFT | 0 | — | 0 | — |
| MU | 12 | +67.5% | 14 | −2.0% |
| NBIS | 1 | −3.4% | 3 | −1.2% |
| NEE | 17 | −2.2% | 9 | −2.0% |
| NVDA | 6 | +64.1% | 4 | −3.2% |
| ORCL | 8 | +8.6% | 15 | +6.5% |
| PG | 2 | +2.1% | 2 | +0.4% |
| PLTR | 0 | — | 3 | −2.8% |
| QQQ | 0 | — | 0 | — |
| SCHD | 0 | — | 0 | — |
| SLB | 3 | +5.5% | 6 | +4.8% |
| SNDK | 1* | — | 4 | +1.2% |
| SNPS | 2 | −2.0% | 6 | +5.0% |
| STX | 12 | +9.3% | 10 | +37.5% |
| TSM | 15 | +3.8% | 13 | +4.9% |
| UNH | 7 | −2.6% | 7 | −3.4% |
| WDC | 13 | +12.2% | 9 | +47.1% |
| WMT | 7 | +1.1% | 7 | +2.7% |
| WULF | 0 | — | 3 | +15.4% |
| XLE | 0 | — | 0 | — |
| XOM | 0 | — | 0 | — |

*SNDK's single live V3 episode is still open (marked, not closed), so it has
no closed mean. Full episode-level data: `hidden_files/repo_parity_patch/gates.json`.

## 9. Recommendation and honest limits

**DO NOT SHIP.** Four independent reasons, any one sufficient:

1. **Parity on the repo's own basis got worse** (EQ 19/32 → 16/32). The patch
   moves the live system *away* from the committed repo record it was meant to
   match.
2. **The ORCL episode is not fixed** — on any basis, before or after. The repo
   A+ of 2026-09-15 is unreachable from local inputs (sentiment stance −1 on a
   positive raw tone score; repo tone for that window is a different vintage).
3. **Gate B fails against the incumbent on the live basis.** Patched V3 makes
   money in aggregate (+5.18% mean) but materially less than live V3 (+7.84%),
   with the losses concentrated in the strongest live names (MU, NVDA, AVGO,
   CLS). Replacing the live grades with the candidate would degrade the
   signal Ani actually trades from.
4. **Patched EQ violates the repo's own IREN veto narrative** (creates an
   18-of-20-sessions A episode in January 2026), and no variant reproduces the
   CRWV narrative.

**What the patch can and cannot prove.** The six mechanisms are genuine
divergences from the repo code, and the candidate implements them faithfully
against a control that reproduces live grades cell-for-cell. What the
experiment shows is that the mechanisms are **not** the binding constraint on
parity. The binding constraints are inputs the local machine does not have:

- **Universe:** the repo ranks cross-sectionally over a 94-name book; locally
  we have 54 names (32 in the evidence overlap). Percentile ranks — which drive
  stances, vetoes and grades — are universe-relative, so exact parity is
  arithmetically impossible from a 54-name panel.
- **MarketStore:** the repo's point-in-time store lives on anios and is
  unreachable from this VM; the local substitutes are an EDGAR payload cache
  (no `accepted` timestamps) and a split-adjusted price cache (no
  corporate-actions store — splits had to be inferred from share-count steps).
- **Tone vintage:** the repo's stored tone for the contested window is
  September-2026 re-reads; ours is the DeepSeek layer as adopted. Different
  readings, different stances, different grades — ORCL Sep 2026 is exactly
  this.
- **Unpatched residuals:** the repo rotation basket is beta-residual based
  (candidate uses raw basket differences), participation gating is
  approximated, and the `opine_current` fundamentals variant was not run as a
  sensitivity.

The routes that could actually close the gap are the ones named in the blocked
record and unchanged by this work: (1) Ani exposes/copies the anios
MarketStore to this VM, or the repo desk exports nightly `desk.json` /
`grade_parity.json` records that can be diffed directly; or (2) Ani directs a
narrower, explicitly approximate target. Until one of those happens, the
honest statement is: **the live grades are a faithful implementation of the
repo's method on a smaller universe with a different tone vintage — not a
replica of the repo's book, and no local patch can make them one.** The live
system also passes Ani's chart-accuracy standard against its own outputs
today (§7a: 564/564 markers, 54/54 current grades, strategy surface exact).

## 10. Protected-artefact verification (md5, baseline → final)

Baselines were recorded before any patch work; finals recomputed at the end.

| Artefact | Baseline | Final | Status |
|---|---|---|---|
| `files/tone_layer/` aggregate (protected) | 662ba13299fafe3fc4b4188e5ed17450 | 662ba13299fafe3fc4b4188e5ed17450 | **Unchanged ✓** |
| H3 `ledger.csv` | 107fd68735a640dba347c2a0e35a254d | same | Unchanged ✓ |
| H3 `status.json` | 544acb96ffa2f445b21d4e330609d594 | same | Unchanged ✓ |
| Challenger (#35) `ledger.csv` | dad223c0c0f86829012fd1fad6640511 | same | Unchanged ✓ |
| Challenger (#35) `status.json` | 20bef8d799388f47eefb6c13d0f3e5ac | same | Unchanged ✓ |
| `grades_completed_history_deepseek.json` | 1a99fcce7d0f998a91389eb0ca642231 | same | Unchanged ✓ |
| `grade_actions_daily.json` | 166f630033ffebaf1ff916d5666421dd | same | Unchanged ✓ |
| `grade_markers_daily.json` | 80291d7e5418a7983295482dbc5033c5 | same | Unchanged ✓ |
| `completed_grades.py` | 4438b66a8919a75cccc669ee07814d12 | same | Unchanged ✓ |
| `h3_paper_update.py` (shared engine) | 8b8e9097937e6bd15ea0e3b0d382bea0 | same | Unchanged ✓ |
| `grades.json` | 4dea5bd25d0d6710371de828bcf8dfaa | 1ae95897e9b8b81425878ab726f98209 | Changed — **not by this work**: regenerated 13:15:49 ET by the live snapshot pipeline in the main chat (grades_as_of advanced to 2026-11-11); see §7a |
| `files/tone_layer_deepseek/` aggregate | 9a18f65ed62cb334f972fd392d349662 | 8bd4b2cfe863c8ffa3c4d77deebac92c | Changed — **not by this work**: the same 13:15 ET refresh ran its tone pickup, which wrote `tone_layer_deepseek/pickup_state.json` (mtime 13:15:40 ET, the only file in that tree touched today). This task's scripts only read the tone layers |

No tone file under the protected `tone_layer/` tree was touched today at all.
This task wrote only: this record, the 43 PNGs in §7c, and working files under
`hidden_files/repo_parity_patch/` (`build_a.py`, `build_b.py`, `evidence.py`,
`gates.py`, `reconcile.py`, `stage_a.npz`, `stage_b.npz`, `*_meta.json`,
`evidence.json`, `gates.json`, `pngs.json`, `reconcile.json`). The repo clone
(`hidden_files/repo-pa/`, HEAD ed4c16bd) was read-only throughout. No cron,
hook, dashboard action or live file was invoked in write mode; the dashboard
was only read (`gettickerdetail` / `getdashboard`).

## 11. Bottom line for Ani

- Your charts are accurate to the daily grading today — verified marker by
  marker, all 54 tickers, 564/564, and the strategy panel matches the #35
  track to the cent. The thing that is *not* identical is the grading itself
  vs your repo's book, and this test shows why: universe and tone vintage,
  not formulas.
- ORCL's September 2026 A+ in the repo comes from tone re-reads we don't
  have; locally ORCL was B (V3) / C (EQ) on both dates, patched or not.
- The patched candidate was rejected on evidence: worse repo parity on the
  repo's basis, and worse money on the live basis. Live grades stay as they
  are.
