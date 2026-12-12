# Zone Touch-Count Audit & Builder Fix — 2026-12-07

**Trigger:** Ani challenged the live file's IREN support at $13.56 — "1 touch,
last touch 2022-03-07" — while raw history shows price trading at that level
repeatedly, most recently a $13.53 low on 2026-11-30. He was right.

**Scope / safety:** the live `files/zones_trendlines.json` was NOT modified
(md5 `0efdb816e383eec68aac0f1baf7154ce` before and after this work) and no
live trigger was touched. The builder
(`files/h3-paper-trading/build_zones_trendlines.py`) WAS fixed (Task 3), and
a candidate rebuild was produced at `files/zones_trendlines_candidate.json`
via the builder's new `ZONES_TRENDLINES_OUT` override. ⚠️ **Note for the
go-live decision: because the builder itself is fixed, the next scheduled
grades-snapshot run (today 16:10 ET) will regenerate the live zones file
with the new counting unless the builder change is reverted first.** The
candidate file is what that run will produce (same data, as_of 2026-12-04).

**Audit method (uniform, stated once):** bars = yfinance full daily history,
unadjusted (the same Yahoo source the builder uses), truncated to each
ticker's `as_of` in the live file (2026-12-04). A touch = one **episode**:
a run of bars whose daily low (supports) or high (resistances) enters the
zone band widened by **0.25 × ATR(14)** on each side (the ATR stored in the
live file); runs separated by **≥ 10 consecutive sessions** entirely outside
the widened band count as new episodes. Inside zones were recounted on daily
closes resident in the widened band. `last_touch` recount = the last in-band
bar of the most recent episode. A zone is flagged when |recount − file| ≥ 2,
or the file's `last_touch` is > 1 year older than the actual last episode.

---

## (a) The builder defects, in plain terms

The old builder never counted visits to a level. It counted **fractal swing
pivots whose extreme happened to land in the cluster** — a much rarer event.
Four specific defects, all verified on IREN's full history (1,267 bars):

1. **Pivot-only counting misses trending pass-throughs.** A fractal swing
   low needs a bar whose low is the minimum of an 11-bar window. When price
   grinds *through* a level in a persistent decline, every new low is lower
   than the last, so no pivot forms in the band. IREN traded lows inside
   13.10–14.00 on 26+ bars across Dec 2021–Apr 2022 and produced exactly
   **one** fractal low in the band (13.56, 2022-03-07). The Jun–Jul 2024 and
   Dec 2024 visits produced **zero** in-band pivots — those declines
   bottomed lower (11.21), so the shelf was a pass-through, invisible to
   the counter. Across IREN's whole 11.00–15.50 region there are only 7
   fractal swing lows in five years.
2. **Pivot-only counting misses dips on a recovery slope.** The 2026-11-30
   low of 13.53 is not a fractal low and can never be one: it printed five
   sessions *after* the 11.34 bottom (2026-11-25), on the way back up, with
   lower lows inside its own ±5-bar window. A pullback into a shelf during
   a bounce — exactly the kind of touch a trader cares about — is
   structurally uncountable by this method.
3. **Seed-anchored, first-match clustering fragments shelves.** A point
   joins the first cluster whose *seed* (its first member, never updated)
   is within 0.5 × ATR — not the nearest cluster, and not the cluster's
   current edge. IREN's 13.56 low missed the existing 12.50-seeded cluster
   by **3.5 cents** (|13.56 − 12.50| = 1.06 vs width 1.025) and seeded its
   own one-member cluster. One economic shelf, 12.50–13.56, is stored as
   two zones: [12.50–12.97] ×3 and [13.56] ×1. (This defect is **documented,
   not fixed** — see Limitations. The recount makes each fragment honest;
   it does not merge them.)
4. **Zero-width point zones.** A single-member cluster emits lo == hi
   (13.56, 21.54, and **802 of the live file's 1,887 zones**). Consumers
   doing distance/width math (the ATR context gate, the dashboard) see a
   knife-edge line where the construction itself treats ±0.5 × ATR as
   "the same level". A related side effect: a point zone just on the far
   side of the close vanishes from the file entirely (ASTS's 27.58 swing
   low, IREN's 14.72 swing low — both dropped, neither support nor inside).

`last_touch` inherited all of this: it was the max date among the few pivot
members, so it froze at 2022-03-07 for a level price visited a week ago.

**The fix (builder, 2026-12-07):** band placement is unchanged (same fractal
pivots, same 0.5 × ATR seed clustering, same nearest-3 selection — closes
still judge breaks, per doctrine). What changed is what gets *counted*:
after clustering, every zone's touches are recounted as **episodes over the
full daily bars** (band widened 0.25 × ATR, ≥ 10 sessions away = new
episode; `last_touch` = last in-band bar of the latest episode), for all
three timeframes — a weekly/monthly zone is a price band, and the daily
bars are the finest record of visits to it. Single-extreme zones are
widened to the extreme ± 0.25 × ATR (half the cluster width) instead of
emitting a point. The builder also gained a `ZONES_TRENDLINES_OUT` env
override so candidates can be built without touching the live file.

---

## (b) Audit results — the file's counts are wrong at scale

**1,887 zones checked across all 123 tickers; 1,411 (75%) flagged.**
Recounts ran higher than the file on 1,325 flagged zones and *lower* on 78
(pivot pile-ups inside one long residence — e.g. WULF's inside zone, 45
pivots = 21 episodes — episode counting cuts both ways, which is the point:
it measures visits, not pivots). 441 flagged zones also had a `last_touch`
more than a year stale. On the daily timeframe alone: 534 of ~740 zones
flagged, 148 with a > 1-year-stale `last_touch`.

### Held names — every flagged zone (daily first)

| Ticker | TF | Side | Band | File × | Recount × | File last | Actual last episode |
|---|---|---|---|---|---|---|---|
| IREN | daily | support | 13.56–13.56 | 1 | **7** | 2022-03-07 | **2026-12-04** |
| IREN | daily | support | 12.50–12.97 | 3 | **10** | 2022-03-21 | **2026-11-27** |
| IREN | daily | support | 11.21–11.34 | 2 | **7** | 2026-11-25 | 2026-11-25 |
| IREN | daily | resistance | 14.95–16.09 | 6 | 8 | 2024-12-06 | 2026-12-04 |
| IREN | daily | resistance | 21.54–21.54 | 1 | 4 | 2025-07-21 | 2026-11-11 |
| IREN | weekly | support | 6.03–8.55 | 2 | 10 | 2024-08-09 | 2025-06-05 |
| IREN | weekly | resistance | 15.75–17.97 | 3 | 6 | 2024-12-06 | 2026-12-04 |
| IREN | weekly | resistance | 49.37–49.37 | 1 | 7 | 2026-09-25 | 2026-09-23 |
| IREN | weekly | resistance | 63.59–63.59 | 1 | 3 | 2026-01-30 | 2026-06-15 |
| IREN | weekly | support | 1.02–5.12 | 7 | 5 | 2025-04-11 | 2025-04-22 |
| IREN | monthly | inside | 9.69–15.92 | 2 | 7 | 2024-12-31 | 2026-12-04 |
| IREN | monthly | support | 1.02–5.12 | 3 | 5 | 2025-04-30 | 2025-04-22 |
| ORCL | daily | inside | 97.29–99.87 | 4 | 6 | 2026-11-25 | 2026-12-04 |
| ORCL | daily | inside | 96.08–98.95 | 4 | 6 | 2023-04-18 | 2026-12-04 |
| ORCL | daily | resistance | 106.34–106.92 | 2 | 7 | 2023-12-29 | 2026-12-02 |
| ORCL | daily | resistance | 111.06–111.06 | 1 | 6 | 2023-10-10 | 2026-12-03 |
| ORCL | daily | resistance | 116.18–117.79 | 3 | 8 | 2024-02-08 | 2026-11-23 |
| ORCL | daily | support | 84.73–88.05 | 9 | **5** | 2023-03-02 | 2023-03-30 |
| ORCL | weekly | resistance | 106.34–106.34 | 1 | 6 | 2021-12-10 | 2026-11-27 |
| ORCL | weekly | resistance | 117.67–117.67 | 1 | 6 | 2023-11-24 | 2026-11-23 |
| ORCL | weekly | resistance | 127.42–132.77 | 3 | 8 | 2024-03-22 | 2026-11-13 |
| ORCL | weekly | inside | 84.52–98.95 | 4 | 9 | 2023-02-03 | 2026-12-04 |
| ORCL | weekly | support | 45.92–55.14 | 7 | 9 | 2020-10-30 | 2020-11-24 |
| ORCL | weekly | support | 59.74–63.76 | 3 | 5 | 2022-09-30 | 2022-10-14 |
| ORCL | weekly | support | 70.23–84.73 | 4 | 6 | 2023-03-17 | 2023-03-20 |
| ORCL | monthly | resistance | 106.34–127.54 | 2 | 5 | 2023-06-30 | 2026-12-03 |
| ORCL | monthly | resistance | 198.31–198.31 | 1 | 4 | 2024-12-31 | 2026-05-22 |
| ORCL | monthly | resistance | 250.25–250.25 | 1 | 3 | 2026-06-30 | 2026-06-02 |
| ORCL | monthly | support | 24.72–42.57 | 8 | 13 | 2020-03-31 | 2020-03-23 |
| ORCL | monthly | support | 60.78–60.78 | 1 | 5 | 2022-09-30 | 2022-10-13 |
| ORCL | monthly | support | 0.04–21.24 | 19 | 6 | 2010-07-30 | 2010-09-03 |
| ASTS | daily | support | 27.58–27.58 | 1 | **6** | 2026-11-06 | **2026-12-04** |
| ASTS | daily | support | 20.20–21.90 | 6 | 9 | 2025-04-21 | 2026-11-25 |
| ASTS | daily | resistance | 29.05–29.05 | 1 | 8 | 2025-05-13 | 2026-11-19 |
| ASTS | daily | resistance | 29.44–31.22 | 5 | 8 | 2025-03-25 | 2026-12-04 |
| ASTS | daily | resistance | 33.55–33.55 | 1 | 3 | 2025-02-18 | 2026-11-06 |
| ASTS | weekly | resistance | 31.22–31.22 | 1 | 6 | 2024-11-15 | 2026-12-03 |
| ASTS | weekly | resistance | 35.49–39.08 | 2 | 5 | 2025-03-07 | 2026-11-12 |
| ASTS | weekly | resistance | 60.95–60.95 | 1 | 5 | 2025-07-25 | 2026-10-08 |
| ASTS | weekly | support | 5.90–9.99 | 7 | 10 | 2022-06-17 | 2024-07-03 |
| ASTS | weekly | support | 17.50–21.68 | 4 | 7 | 2025-04-11 | 2025-04-30 |
| ASTS | weekly | support | 1.97–4.84 | 7 | 5 | 2024-04-05 | 2024-05-28 |
| ASTS | monthly | inside | 14.27–39.08 | 3 | 6 | 2024-08-30 | 2026-12-04 |
| AVAV | daily | support | 101.31–101.31 | 1 | **14** | 2021-04-20 | **2026-12-03** |
| AVAV | daily | support | 96.00–100.40 | 5 | 15 | 2026-11-06 | 2026-12-02 |
| AVAV | daily | support | 87.92–93.94 | 11 | 14 | 2023-09-05 | 2026-11-30 |
| AVAV | daily | resistance | 109.22–109.22 | 1 | 10 | 2023-04-13 | 2026-12-03 |
| AVAV | daily | resistance | 111.15–115.95 | 8 | 9 | 2023-05-23 | 2026-12-04 |
| AVAV | daily | resistance | 121.32–124.33 | 3 | 9 | 2023-10-25 | 2026-11-13 |
| AVAV | daily | inside | 102.25–107.75 | 4 | 12 | 2025-04-07 | 2026-12-04 |
| AVAV | daily | inside | 103.28–106.54 | 6 | 13 | 2023-06-30 | 2026-12-04 |
| AVAV | weekly | support | 91.30–102.25 | 4 | 17 | 2025-04-11 | 2026-12-04 |
| AVAV | weekly | support | 74.91–88.24 | 4 | 15 | 2023-05-26 | 2026-11-25 |
| AVAV | weekly | support | 72.53–72.53 | 1 | 11 | 2022-05-13 | 2022-05-12 |
| AVAV | weekly | resistance | 106.32–112.39 | 3 | 12 | 2023-05-26 | 2026-12-04 |
| AVAV | weekly | resistance | 114.11–124.33 | 4 | 11 | 2023-09-08 | 2026-11-16 |
| AVAV | weekly | resistance | 143.72–143.99 | 2 | 7 | 2023-12-08 | 2026-10-06 |
| AVAV | monthly | resistance | 114.11–143.72 | 3 | 9 | 2022-04-29 | 2026-11-16 |
| AVAV | monthly | resistance | 236.60–236.60 | 1 | 5 | 2024-11-29 | 2026-03-06 |
| AVAV | monthly | support | 102.25–102.25 | 1 | 12 | 2025-04-30 | 2026-12-04 |
| AVAV | monthly | support | 16.98–52.03 | 13 | 7 | 2022-01-31 | 2022-01-28 |
| QQQ | daily | support | 580.74–594.76 | 6 | 4 | 2026-03-09 | 2026-04-07 |
| QQQ | daily | resistance | 734.58–737.62 | 2 | 4 | 2026-08-17 | 2026-10-15 |
| QQQ | weekly | support | 499.70–499.70 | 1 | 5 | 2025-01-17 | 2025-05-12 |
| QQQ | weekly | support | 580.74–580.74 | 1 | 4 | 2025-11-21 | 2026-04-07 |
| QQQ | monthly | support | 254.26–254.26 | 1 | 3 | 2022-10-31 | 2022-11-04 |
| QQQ | monthly | support | 402.39–402.39 | 1 | 4 | 2025-04-30 | 2025-04-07 |

### Largest daily-zone discrepancies, universe-wide (excl. VIX context entry)

| Ticker | Side | Band | File × | Recount × | File last | Actual last |
|---|---|---|---|---|---|---|
| HPQ | support | 30.26–30.26 | 1 | 22 | 2022-07-14 | 2026-12-02 |
| WULF | resistance | 11.19–11.19 | 1 | 22 | 2017-02-02 | 2026-11-20 |
| FSLR | resistance | 153.30–154.98 | 4 | 24 | 2024-01-31 | 2026-12-04 |
| FSLR | support | 139.90–145.50 | 9 | 27 | 2024-02-23 | 2026-11-30 |
| SLB | support | 43.82–44.08 | 2 | 20 | 2023-03-24 | 2026-03-16 |
| SWKS | resistance | 88.52–88.77 | 2 | 20 | 2019-07-31 | 2026-12-01 |
| QCOM | support | 157.38–158.85 | 2 | 19 | 2025-11-20 | 2026-11-25 |
| NEE | support | 84.71–84.71 | 1 | 17 | 2022-09-01 | 2026-12-01 |
| WULF | support | 9.15–9.35 | 6 | 29 | 2021-03-29 | 2026-11-25 |
| WULF | inside | 9.85–11.14 | 45 | 21 | 2025-08-18 | 2026-12-04 |
| WULF | support | 8.36–9.07 | 53 | 32 | 2026-11-25 | 2026-11-25 |
| SLB | support | 44.59–45.75 | 8 | 24 | 2026-11-24 | 2026-11-25 |
| FSLR | support | 145.77–148.56 | 5 | 21 | 2025-06-03 | 2026-12-04 |
| SLB | resistance | 50.94–51.69 | 5 | 21 | 2026-11-13 | 2026-11-17 |
| HPQ | inside | 30.60–31.95 | 6 | 23 | 2026-09-29 | 2026-12-04 |

The pattern is not name-specific: point zones stamped "1 touch" routinely
recount to 5–20 episodes (HPQ 30.26: ×22; NEE 84.71: ×17; AVAV 101.31: ×14),
and `last_touch` values are often years stale on levels price visited
within the last few sessions.

---

## (c) Candidate vs live — `zones_trendlines_candidate.json`

Built with the fixed builder, all 123 tickers, zero failures, same data
window (stocks as_of 2026-12-04, closes identical to live — the comparison
is method-only). One exception: the VIX context entry's candidate `as_of`
is 2026-12-07 because Yahoo serves a current-day ^VIX bar; VIX is
context-only and its counts swing widely under either method over decades
of history, so it is excluded from the material-changes summary.

**Universe-wide:** of 1,968 candidate zones matched to live zones,
**1,653 (84%) change touch count** (1,529 up, 124 down), **1,670 change
`last_touch`** (427 by more than a year), and **point zones go from 802 to
zero**. Cross-check: on bands identical in both files, the candidate's
recount reproduces the independent audit's recount exactly (IREN
[12.50–12.97] 10 = 10; [11.21–11.34] 7 = 7; [14.95–16.09] 8 = 8; ORCL
[84.73–88.05] 5 = 5; ASTS [20.20–21.90] 9 = 9; AVAV [96.00–100.40] 15 = 15;
QQQ [580.74–594.76] 4 = 4) — the builder fix and the audit are the same
method, not two opinions.

### Held names — daily zones

**IREN** (close 14.48 both):
| | Live | Candidate |
|---|---|---|
| Support 1 | 13.56–13.56 ×1, last 2022-03-07 | **13.05–14.07 ×8, last 2026-12-04** |
| Support 2 | 12.50–12.97 ×3, last 2022-03-21 | 12.50–12.97 ×10, last 2026-11-27 |
| Support 3 | 11.21–11.34 ×2, last 2026-11-25 | 11.21–11.34 ×7, last 2026-11-25 |
| Resistance 1 | 14.95–16.09 ×6, last 2024-12-06 | 14.95–16.09 ×8, last 2026-12-04 |
| Resistance 2 | 17.97–18.54 ×3, last 2025-07-03 | 17.97–18.54 ×3, last 2025-08-13 |
| Resistance 3 | 21.54–21.54 ×1, last 2025-07-21 | 21.03–22.05 ×4, last 2026-11-11 |
| Inside | — | **14.21–15.23 ×7** (the 14.72 swing-low cluster, widened, now correctly shows price sitting in it) |

**ORCL** (close 97.52 both): the operative inside zone [97.29–99.87] goes
×4 → **×8**, last 2026-11-25 → **2026-12-04** (price is in it now — the
"tested-not-broken" read gets stronger, correctly). Overhead [106.34–106.92]
×2 → ×7 (last 2023-12-29 → 2026-12-02); the 111.06 point becomes
[109.18–112.94] ×7. Deep support [84.73–88.05] goes ×9 → **×5** — one of
the down-revisions: 9 pivots were 5 visits.

**ASTS** (close 27.94 both): the live file's nearest "support" is the 27.58
point (×1). In the candidate that swing low widens to **[26.83–28.33] ×7 and
classifies as an inside zone** — price at 27.94 is sitting in the shelf
under it, not above a proven support line. The nearest true supports become
[22.07–24.48] ×5 and [20.20–21.90] ×9 (last 2026-11-25). Overhead [29.05]
point → [28.30–29.80] ×8, last 2025-05-13 → 2026-12-04. This is the most
decision-relevant held-name change after IREN: the live file flatters
ASTS's downside cushion.

**AVAV** (close 104.06 both): nearest support [101.31] point ×1, last
2021-04-20 → **[99.56–103.06] ×15, last 2026-12-04**; [96.00–100.40] ×5 →
×15; inside zones ×4/×6 → ×13/×15 with current dates. AVAV's levels were
among the stalest in the file.

**QQQ** (close 654.41 both): nearest support point [647.05] ×1 →
[641.74–652.36] ×2, last 2026-11-05 → 2026-12-04; [580.74–594.76] ×6 → ×4
(down-revision); resistance counts move ±1–2. QQQ's zones were comparatively
honest — index bars form cleaner pivots.

### Top material changes beyond the held names

Beyond the audit table in (b): widened point zones surface several
previously-invisible inside zones on traded names (IREN above; ASTS above),
and the largest raw swings sit on degenerate ultra-wide ancient bands —
e.g. MU weekly support [0.34–65.86] goes ×125 pivots → ×8 episodes, CLS
weekly [2.58–31.50] ×81 → ×5. Those bands span most of the ticker's
history; "125 touches" never meant 125 visits, and the episode number is
the honest one, but nobody should trade off a 65-point-wide band either
way. GEN monthly support [22.74] ×1 → [21.60–23.88] ×48 and HPQ monthly
[18.16] ×1 (last **2008**) → [16.87–19.45] ×36 show the same point-zone
failure at monthly scale.

### Limitations (stated, not hidden)

1. **Clustering is still seed-anchored and first-match** (defect 3 above).
   IREN's shelf remains two zones — [13.05–14.07] and [12.50–12.97] — whose
   widened counting bands overlap, so their episode counts share visits
   (any low in 12.54–13.48 counts toward both). Merging them is a
   band-placement change with a much larger blast radius; it was left out
   of this fix deliberately and is the natural next step if Ani wants it.
2. **Inside-zone test field differs slightly between audit and builder:**
   the audit counted closes resident in the band; the builder counts the
   origin side's extreme (lows for support-derived, highs for
   resistance-derived zones). Counts differ by ±2 on some inside zones
   (ORCL [97.29–99.87]: audit 6, candidate 8). Support/resistance counts —
   the decision inputs — are identical between the two.
3. Episode counts on ultra-wide bands are small by construction (one long
   residence = one episode). That is the definition working as intended;
   treat such bands' quality by their width, not their count.

---

## (d) Recommendation: GO LIVE with the candidate method

The live counts are not approximately right — they are wrong in the
direction that matters. The ATR context gate Ani mandated on 2026-12-06
labels zones "fragile" at 1 touch and "established" at 3+, and the live
file stamps genuinely established shelves as fragile (IREN's $13.56 shelf:
file ×1 "fragile" → actual ×7–8 episodes, visited last week and again on
Friday) while stamping pivot pile-ups as established (ORCL [84.73–88.05]
×9 → ×5; WULF inside ×45 → ×21). Every trim/WAIT framing that quotes a
touch count is currently reading corrupted inputs, and `last_touch` — the
field that says whether a level is current — is years stale on 441 zones.

The candidate fixes exactly the counting and the zero-width points, keeps
band placement, pivots, trendlines and the close-judges-breaks doctrine
untouched, and its recounts reproduce the independent audit's recounts
band-for-band. The main visible consequences are honest ones: IREN's
support shelf reads as the established, recently-tested shelf it is;
ASTS's "support at 27.58" is exposed as a shelf price is sitting inside,
with real support lower; several zones get *downgraded* (ORCL deep
support, QQQ 580.74–594.76), so this is not a one-way ratchet toward
comfort.

**Practical note:** the builder is already fixed, so absent a revert, the
16:10 ET grades run today regenerates the live file with this method and
the candidate becomes moot. If a manual review window is wanted first, the
revert is small and fully specified by section (a): restore pivot-member
counting in `cluster()`/`build_zones()` and drop the episode recount and
point widening (no pre-fix copy of the builder was archived — the fix was
applied in place, as tasked). Copying `zones_trendlines_candidate.json`
over the live file after review converges to the same content on the same
data. My call: let it go live at 16:10; the current file's numbers are the
ones that can't be trusted.

*Artifacts: fixed builder `files/h3-paper-trading/build_zones_trendlines.py`;
candidate `files/zones_trendlines_candidate.json`; live file untouched
(md5 `0efdb816e383eec68aac0f1baf7154ce`). Audit scripts: /tmp/zone_audit.py,
/tmp/iren_diag.py, /tmp/zone_diff.py; full flagged-zone data:
/tmp/zone_audit_results.json (1,411 rows).*
