# Repo-parity fix — 2026-11-11 — BLOCKED, NOT SHIPPED

Ani's directive (2026-11-11 00:39 ET): "don't show me, i want it fixed" — live daily grades made to match the repo grading system, verified name by name, all 54 names, plus Gate A (rendered chart verification) and Gate B (per-signal audit on the FIXED grades; do not ship if fixed signals do not make money).

**Verdict: BLOCKED on a genuine input blocker only Ani can clear. Nothing was shipped. The previously live state is unchanged. No approximation was substituted and called "fixed" — the task instructions explicitly forbid that.**

## The blocker, precisely

A faithful repo reference cannot be built on this VM, because the repo desk's grading inputs live only in the MarketStore on Ani's machine **anios** at `/home/animallya96/deploy/anios/data/market`, and that store is unreachable from here:

- HTTPS `https://anios.tail5a235a.ts.net/` and `:8080` via the tailnet tunnel proxy: proxy returned "200 Connection Established", then timeout after 8s, 0 bytes (no Serve endpoint answering).
- SSH `animallya96@REDACTED-IP` (default key, BatchMode, short timeout): "Operation not permitted" — egress-blocked before authentication. No credential guessing, no repeated retries.
- No file/data service exists in the repo's `docker-compose.yml`.

Ani can clear this by either (a) exposing the anios MarketStore to this VM (e.g. a Tailscale Serve / file service for `/home/animallya96/deploy/anios/data/market`, or copying that directory to a location this VM can read), or (b) exporting the repo's nightly desk records (`<root>/desk/grade_parity.json` / per-asof `desk.json`) to a reachable location. Until one of those exists, zero-mismatch parity cannot be built or verified.

## Inputs that cannot be reconstructed locally (from hidden_files/repo-input-map.md, code-read)

1. **The expectations gap — the live desk's `LIVE_INPUTS`.** `desk.run` defaults to `inputs=(EXPECTATIONS_GAP,)` and the repo's own parity replay (`grade_parity.py` via `market_daily.desk_report`, fundamentals=CURRENT) keeps it ON on both sides. It trains a per-year LightGBM on the fly over a 531-name (MEMBER+FOCUS) panel plus `edgar_events`/`edgar_facts`/tone for that universe, requiring ≥500 published revenue-growth labels over ≥3 years. Local caches hold 54 tickers and no events. A local run can only produce the plain desk (`inputs=()`) or trigger `run()`'s silent fallback to it — explicitly not the live rule.
2. **`edgar_events` frames (all tickers).** No local file holds SEC submissions data: acceptance timestamps, `items` ("2.02"), form, or a complete accession index. `data/earnings_dates.json` has bare dates only; tone JSONs carry accession+reaction_date only for scored releases. This blocks the challenger's release windows + strict tone, the legacy fundamental path, and the `levels_pit` fallback.
3. **Bars for 63 of the 94 repo book names** (AAOI ACN ADBE ADI ADSK ALAB AMZN BE CEG CIEN CRM CRWD CSCO DDOG DELL FFIV FICO FN FSLR FTNT GEN GEV GLW GLXY HPE HUT IBM INTC INTU LITE MCHP MDB MOD MPWR MRVL MSI NET NOW NTAP NXPI OKLO ON PANW POWL PTC Q QCOM SIMO SMCI SMR SNOW SWKS TEAM TER TLN TRMB TXN TYL VRT VST WDAY ZS) — also missing from local EDGAR and tone caches. `build_panel` drops absent tickers silently, so any local panel is a ~31-name cross-section, not the 94-name book: percentile ranks, side medians, participation and rotation are all computed on the wrong universe. This alone makes exact grades for even the overlapping names unattainable locally, because every analyst's score is cross-sectional.
4. **Universe mismatch in the other direction:** 22 of our 54 live names (QQQ, KO, PG, JNJ, NEE, HD, WMT, GE, COST, LIN, LLY, JPM, UNH, SLB, COP, EOG, CVX, XOM, CAT, XLE, CLS, SCHD) have **no repo side / are not in the repo book at all** — the repo desk does not grade them. "Repo grades for all 54 names" does not exist as a repo output for those names.
5. **Split/action history for the book** — only 12 tickers locally (`data/hybrid_ohlc/`); NVDA 10:1 (2024), AVGO 10:1 (2024) etc. exist nowhere locally, so `levels_pit` split-adjusted shares → market cap → P/S are wrong across those boundaries.
6. **Pre-2022 price history** (local bars start 2022-01-03; repo runs from ~2015/16), **`Open` prices for 82 of 94 book names**, **version `accepted` timestamps / store vintages** (local company-facts payloads have no `accepted` field and are a single latest snapshot — availability degrades to filed+1 day, restatements pre-collapsed), and the repo's **`^TNX`** series as such (`data/dgs10.csv` is a FRED proxy, not Yahoo `^TNX`).

## Pre-fix divergence — measured against repo-committed ground truth

The only repo-committed full-book grade record is session **2026-10-19** (`docs/research/strategy-initial-publication-2026-10-20.json`, 94 names; hidden_files/repo-evidence-sweep.md). Against the live daily grades (`grade_actions_daily.json`) for the 32 overlapping names:

- **16 of 32 match, 16 mismatch (50%).**
- Mismatches (repo → live): AMAT C→B, APLD C→B, COHR A→A+, CORZ B→C, CRWV C→B, **ETN C→A+**, LRCX C→B, META C→B, MU A→A+, NVDA B→C, PLTR B→C, SNDK A+→A, SNPS A→B, STX B→A, **TSM A→C**, **WDC C→A+**.
- ORCL and IREN happen to match on that date (both B / C respectively).
- **ORCL Sep 2026 (Ani's flagged case):** repo graded-equal-weight/5 history has ORCL **A+ on 2026-09-15 → B on 2026-09-18** (`docs/NEXT_SESSION.md`, 2026-10-13 entry; corroborated by `grade-led-delivery-proof-2026-10-13.json`). Live grades are **B on both dates** — the A+ episode does not exist live. Mismatch confirmed on Ani's exact example.
- IREN Jan 2026: no letter grade is committed anywhere in the repo; only the stance narrative (bullish release + tape over bearish filings; the veto "removes the losing case"). No stronger IREN reference exists to verify against.

## Divergence mechanisms identified in the live pipeline (real, but not sufficient to fix without the missing inputs)

1. **Tone-expiry HARD not applied.** Repo live path applies it in `model.load_tone_features` (`tone_expiry.TONE_EXPIRY = HARD`, live since 2026-10-01): a reading older than 1.5× its cadence (own median gap if ≥4 releases, else book median) is zeroed with `has_tone=0`. `completed_grades.py` explicitly does NOT apply it (recorded deviation from tests #41/#46). `language.tone_features` itself is pure carry-forward — expiry lives only in the loader.
2. **Sides differ for 9 names + CLS.** Repo `book_sides`: AAPL, ANET, GOOGL, META, ETN, COHR, CRDO are **AI** (live harness: software); PLTR and **ORCL are software** (live harness: AI); CLS has no repo side (live harness: software). Side drives value peer groups, rotation sign, and the AI/SW basket composition for every name — a first-order mechanism for ORCL.
3. **Value revenue definition.** Repo `point_in_time_levels`: revenue = latest quarter × 4. Live harness uses TTM revenue sum. Repo also: market cap = shares × `panel.close`; TSM is NON_USD_REPORTING with ADR ratio 5.0; shares are split-adjusted. Live SH_OUT is raw filed counts.
4. **Rotation stance carry across gated sessions.** Repo `grading.grade()` zeroes rotation stances on fully-NaN (gated) sessions after persistence; the live `build_panels` opinion path lets `persist` carry the previous stance through gated rows.
5. **Technical price basis.** Repo level features use `panel.adj_close` for EMA/weekly EMA/band/range, with Mon–Fri week buckets (`session_weeks`) and a manual NaN-skipping EMA. Live harness uses unadjusted CLOSE for E21/E50/W21/BAND, adjusted highs/lows for RANGE60, pandas `W-FRI` resampling and `ewm(adjust=False)`.
6. **Fundamental path.** Repo parity path is `opine_current` (source fundamentals-features/6, period-checked, stance resets); research default is `opine_corrected` (/7). Live `build_quarters` parses company-facts with its own tag choices and derivation rules.
7. **Weights — checked, NOT a divergence.** `completed_grades.analyst_weights` applies the repo scaling verbatim (weights scaled to the equal-weight total 4.5; effective value ≈2.077). The main agent's initial unscaled-weights hypothesis does not hold.
8. **Baselines — checked, identical** (`percentile_rank`, `average_rank`, `rank_blend`, `trailing_sum`, `residual_momentum`); benchmark SPY matches.

Fixing items 1–6 in the live replication would still not yield repo parity, because the cross-section (item 3 of the blocker list), the expectations gap, and the events/store inputs would still differ. Patching them and labelling the result "repo grades" would be exactly the approximation the task forbids.

## Gates

- **Gate (a) full daily parity:** CANNOT RUN — no faithful repo reference exists locally (see blocker). Pre-fix divergence vs repo-committed ground truth is quantified above (16/32 on 2026-10-19; ORCL Sep 15 A+ vs live B).
- **Gate (b) control gates:** not re-run for a ship, because nothing shipped; the live snapshot's existing gates were left exactly as they were.
- **Gate (c) IREN sanity:** cannot be verified against a repo reference for the same reason; the repo commits no IREN Jan 2026 letter grade (narrative only).
- **Gate A (rendered charts):** NOT RUN — it is defined on the fixed grades, which do not exist. Running it on the unfixed grades would not satisfy the gate.
- **Gate B (signals make money, on fixed grades):** NOT RUN for the same reason. No fixed grade series exists to audit; computing it on an approximate series and calling it the fixed-grade audit would misrepresent the evidence. Per the gate's own terms, the correct action on failure to produce passing fixed grades is: do not ship, keep the previously live state, report the blocker with numbers. The numbers available are the parity numbers above.

## Protected artefacts — verified unchanged

No live file was edited in this work (research + this record only). Hashes at completion:

| Artefact | md5 |
|---|---|
| h3-paper-trading/ledger.csv | 107fd68735a640dba347c2a0e35a254d |
| h3-paper-trading/status.json | 544acb96ffa2f445b21d4e330609d594 |
| grades_completed_history_deepseek.json | 1a99fcce7d0f998a91389eb0ca642231 |
| h3-paper-trading/grade_actions_history.json | 79d1f41bfb56dd398439a955cdc2a761 |
| h3-paper-trading/grade_markers.json | 01b499281443483592da233e0b862468 |
| tone_layer/ aggregate | 662ba13299fafe3fc4b4188e5ed17450 (matches the registered value) |

Snapshot builder, `build_daily_actions.py`, AM/PM snapshot crons, dashboard: all untouched. Paper tracks (H3, C5-V3, #35, #45) remain on their registered bases.

## What unblocks this

One of: (1) Ani exposes/copies the anios MarketStore (`/home/animallya96/deploy/anios/data/market`) to this VM; or (2) Ani exports the repo's nightly `desk/grade_parity.json` + `desk.json` records to a reachable place (that gives letter-grade ground truth for verification, though rebuilding the full reference still needs the store); or (3) Ani directs a narrower definition of "match the repo" that is achievable locally (e.g. patch mechanisms 1–6 above in a snapshot-specific panel path and verify only against the repo-committed snapshots that exist: 2026-10-19 full book + ORCL Sep 15/18 2026) — that is a different, explicitly approximate target and needs her go-ahead, because it cannot honestly be called zero-mismatch repo parity.

Supporting evidence: `hidden_files/repo-input-map.md` (541 lines, every grading-path input mapped to local sources), `hidden_files/repo-evidence-sweep.md` (all repo-committed grade evidence), repo clone at `hidden_files/repo-pa/` (HEAD ed4c16bd).
