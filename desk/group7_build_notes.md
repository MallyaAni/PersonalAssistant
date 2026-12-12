# Group 7 (positioning) — build notes

Built 2026-11-09 by `group7_harvest.py` (re-runnable, resumable; every fetched
document cached under `group7_cache/`). Universe: the 54 tickers registered for
test #42. Nothing in either deliverable is substituted, forward-filled, or
look-ahead: short interest is keyed to its publication date, Form 4 rows to
their EDGAR filing date.

## Deliverable A — `group7_short_interest.csv` — COMPLETE

Columns: `ticker, settlement_date, publication_date, short_shares`.
**6,011 rows; all 54 tickers; settlements 2021-12-15 → 2026-10-15.**

### Source — what was tried, in order

1. **FINRA published short-interest files — SUCCEEDED and used.**
   `https://cdn.finra.org/equity/otcmarket/biweekly/shrt{YYYYMMDD}.csv`
   First probes with `.zip` filenames (`shrt20261015.zip`, `FNSQsh20261015.zip`)
   returned HTTP 403 (the CDN answers non-existent keys with 403, not 404).
   The correct pattern is the pipe-delimited `.csv` above — one consolidated
   file per settlement date covering NYSE + Nasdaq + OTC (columns include
   `symbolCode`, `currentShortPositionQuantity`, `settlementDate`). No auth.
   Settlement calendar derived as FINRA Rule 4560 dates: the 15th and the last
   business day of each month, each walked back over weekends and NYSE
   holidays (e.g. Jan 2024 mid-month settlement is 2024-01-12 because Jan 15
   was MLK Day). Every fetched file's internal `settlementDate` matched the
   requested date.
2. Nasdaq Trader `dynamic/shortinterest/` paths — probed
   `https://www.nasdaqtrader.com/dynamic/shortinterest/shrt202610.txt`:
   302 → 404 page. Nasdaq's own product page states the full Short Interest
   Report is secure-FTP / paid; not usable as a free bulk source. Not needed —
   the FINRA file is the consolidated successor to the exchange reports.
3. NYSE data products — not pursued: the FINRA file (source 1, first in the
   registered order) already consolidates NYSE-listed names.
4. Nasdaq per-ticker API `api.nasdaq.com/api/quote/<T>/short-interest` —
   probed for AAPL: connection timed out / no usable response from this VM,
   and the endpoint only carries recent months, so it could not have supplied
   2022–2026 history on its own. Not used.

### Publication-lag rule (point-in-time discipline)

The FINRA files carry **no publication date**. Per the registered fallback:
**`publication_date = settlement_date + 9 calendar days`** for every row.
(Observed dissemination lag is ~8–12 calendar days — e.g. the 2026-10-15
settlement was announced 2026-10-26 — so +9 is if anything slightly
optimistic for the latest settlements; a feature builder wanting a harder
guarantee should use +12. Rows must not be used before `publication_date`.)

### Coverage

117 of 118 settlement dates in Dec 2021 – Oct 2026 were retrieved.
**Missing: 2026-10-30 only** — the CDN returns 403 because the file was not
yet published as of 2026-11-09 (publication scheduled ~2026-11-10). Re-running
`python3 group7_harvest.py si` after that date fills it in.

Per ticker (settlements / first settlement):

| Ticker | n | First | Ticker | n | First |
|---|---|---|---|---|---|
| AAPL | 117 | 2021-12-15 | LIN | 117 | 2021-12-15 |
| AMAT | 117 | 2021-12-15 | LLY | 117 | 2021-12-15 |
| AMD | 117 | 2021-12-15 | LRCX | 117 | 2021-12-15 |
| ANET | 117 | 2021-12-15 | META | 108 | 2021-12-15 |
| APLD | 117 | 2021-12-15 | MSFT | 117 | 2021-12-15 |
| ARM | 75 | 2023-09-15 | MU | 117 | 2021-12-15 |
| ASML | 117 | 2021-12-15 | NBIS | 52 | 2024-08-30 |
| AVGO | 117 | 2021-12-15 | NEE | 117 | 2021-12-15 |
| CAT | 117 | 2021-12-15 | NVDA | 117 | 2021-12-15 |
| CDNS | 117 | 2021-12-15 | ORCL | 117 | 2021-12-15 |
| CIFR | 117 | 2021-12-15 | PG | 117 | 2021-12-15 |
| CLS | 117 | 2021-12-15 | PLTR | 117 | 2021-12-15 |
| COHR | 113 | 2021-12-15 | QQQ | 117 | 2021-12-15 |
| COP | 117 | 2021-12-15 | SCHD | 117 | 2021-12-15 |
| CORZ | 89 | 2022-01-31 | SLB | 117 | 2021-12-15 |
| COST | 117 | 2021-12-15 | SNDK | 40 | 2025-02-28 |
| CRDO | 114 | 2022-01-31 | SNPS | 117 | 2021-12-15 |
| CRWV | 38 | 2025-03-31 | STX | 117 | 2021-12-15 |
| CVX | 117 | 2021-12-15 | TSM | 117 | 2021-12-15 |
| EOG | 117 | 2021-12-15 | UNH | 117 | 2021-12-15 |
| ETN | 117 | 2021-12-15 | WDC | 117 | 2021-12-15 |
| GE | 117 | 2021-12-15 | WMT | 117 | 2021-12-15 |
| GOOGL | 117 | 2021-12-15 | WULF | 117 | 2021-12-15 |
| HD | 117 | 2021-12-15 | XLE | 117 | 2021-12-15 |
| IREN | 117 | 2021-12-15 | XOM | 117 | 2021-12-15 |
| JNJ | 117 | 2021-12-15 | JPM | 117 | 2021-12-15 |
| KLAC | 117 | 2021-12-15 | KO | 117 | 2021-12-15 |

Short histories are listing/symbol history, not harvest failures: ARM IPO
Sep 2023; CRWV IPO Mar 2025; SNDK listed Feb 2025 (Western Digital spin-off);
NBIS appears under that symbol only from the 2024-08-30 settlement (the name
previously traded — then was suspended — as YNDX; YNDX history was **not**
merged in); CORZ lost settlements around its Dec 2022 Chapter 11 and Jan 2024
relisting; META (108) and COHR (113) are short the settlements published
under their pre-rename symbols (FB until Jun 2022; II-VI → COHR Sep 2022) —
old-symbol rows were not merged. ETFs QQQ / SCHD / XLE **are** present in the
FINRA file (117 each), contrary to the pre-harvest expectation.

## Deliverable B — `group7_form4_txns.csv` — PARTIAL (stopped on request)

Columns: `ticker, filed_date, transaction_date, insider, is_officer,
is_director, code, shares, price, value`.
**5,243 P/S transactions extracted (5,127 S, 116 P) from 1,416 Form 4 filings,
with zero parse failures and zero fetch failures among fetched filings.**

**Status:** the harvest was stopped at the parent agent's request on
2026-11-09 ~22:20 ET so the #42 pipeline could proceed. It is complete for
7 tickers, 91% through CRWV, and the remaining 46 tickers were not yet
attempted. **To complete it:** re-run `python3 group7_harvest.py form4` —
it resumes from `group7_cache/` (all 1,416 XMLs and submissions feeds are
cached) and overwrites this CSV with the full set. Until then, treat Form 4
features as available **only for the 8 tickers below**; every other name has
no rows, which means "not harvested", never "no insider trading".

### Method

- Source: SEC EDGAR. Filings listed via
  `https://data.sec.gov/submissions/CIK##########.json` including all
  `filings.files` pagination blocks; ownership XML fetched from
  `https://www.sec.gov/Archives/edgar/data/<cik>/<accession-nodashes>/<primaryDocument>`
  (the `xslF345X06/` render prefix, when present in `primaryDocument`, was
  stripped to reach the raw XML).
- Window: `filed_date` 2022-01-01 → 2026-11-09. `filed_date` is the
  submissions feed's filing date — when the data became public.
- Only form exactly `4` (amendments `4/A` excluded to avoid double-counting
  the original filing). Only `nonDerivativeTransaction` entries with
  transaction code **P** or **S**; A/G/M/X and all derivative transactions
  ignored. `value` is computed as `shares × price` (Form 4 XML reports
  shares and price/share, no total). Insider role from
  `reportingOwnerRelationship` (`isOfficer` / `isDirector`; officer title is
  in the cached XML but not an output column).
- EDGAR fair access respected: 0.15 s pacing (≤8 req/s), User-Agent
  `AniOS research REDACTED@example.com` (same style as
  `build_tone_layer_harvest.py`).

### CIK sourcing — two documented deviations from the registered recipe

1. **QQQ / SCHD / XLE:** absent from `data/edgar/` **and** absent from
   `https://www.sec.gov/files/company_tickers.json` (verified 2026-11-09 —
   that file lists operating companies only, no ETF trusts). Their trust
   CIKs were taken from SEC's companion file
   `https://www.sec.gov/files/company_tickers_mf.json` and verified by name
   against `data.sec.gov` submissions: QQQ **1067839** (INVESCO QQQ TRUST,
   SERIES 1), SCHD **1454889** (SCHWAB STRATEGIC TRUST), XLE **1064641**
   (SELECT SECTOR SPDR TRUST). All other tickers use exactly the CIK in
   `data/edgar/<TICKER>.json`.
2. **XOM:** `data/edgar/XOM.json` gives CIK **2115436** "ExxonMobil Holdings
   Corp" — a holding-company registrant whose submissions feed starts
   2026-07-01 and contains no Form 4 history. The 2022–2026 XOM insider
   filings sit under predecessor Exxon Mobil Corp CIK **34088**. The script
   harvests **both** CIKs for XOM so the name is not silently emptied
   (XOM was not reached before the stop, so no XOM rows are in this CSV yet).

### Coverage achieved

| Ticker | Form 4 filings in window | Filings fetched | P/S txns |
|---|---|---|---|
| IREN | 18 | 18 | 3 |
| QQQ | 0 | 0 | 0 |
| WULF | 322 | 322 | 48 |
| CIFR | 236 | 236 | 154 |
| CORZ | 158 | 158 | 99 |
| APLD | 192 | 192 | 114 |
| NBIS | 50 | 50 | 126 |
| CRWV | 485 | 440 (partial) | 4,699 |
| **Total** | **1,461** | **1,416** | **5,243** |

Notes on the attempted names: QQQ's zero is genuine (an index trust files no
Form 4). CRWV dominates the transaction count because its post-IPO (Mar 2025)
insider sales are reported as many small price lots per filing (~10.7 P/S
rows per filing). IREN's 18 filings yield only 3 P/S rows — most of its
Form 4 activity is grant/award codes (A/M), which are excluded by design.

**Not yet attempted (46):** MSFT, AAPL, ANET, SNPS, CDNS, GOOGL, META, TSM,
ETN, COHR, AMD, AVGO, NVDA, MU, STX, WDC, SNDK, LRCX, ASML, PLTR, ORCL, AMAT,
KLAC, CRDO, CLS, SCHD, KO, PG, JNJ, NEE, HD, WMT, GE, COST, LIN, LLY, JPM,
UNH, SLB, COP, EOG, CVX, XOM, CAT, XLE, ARM.
Expect several foreign private issuers in this list (e.g. TSM, ASML, ARM,
LIN) to legitimately file few or no Form 4s even when the harvest completes
(Section 16 exemption) — that will be distinguishable from "not attempted"
only after the completion re-run.

## Files

- `group7_short_interest.csv` — Deliverable A (complete).
- `group7_form4_txns.csv` — Deliverable B (partial, see above).
- `group7_harvest.py` — the re-runnable, cache-resumable harvest script
  (`python3 group7_harvest.py si|form4|all`).
- `group7_cache/` — FINRA settlement files (gz), EDGAR submissions feeds,
  Form 4 XMLs, SEC ticker files, and run stats
  (`harvest_stats.json`, `partial_stats.json`, `form4_run.log`).
