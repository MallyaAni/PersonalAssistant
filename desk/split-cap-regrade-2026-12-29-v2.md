# Split-cap regrade record 2026-12-29 (v2) — validated-step exception

Ani 2026-12-29, on IREN value "no data": "we cant get that data?"
Correct — the data exists. The v1 stop rule (any >=1.8x share-count
step after split adjustment => value no-data) abstained on four
names whose steps are real corporate events and whose latest counts
validate against Yahoo quoted market cap. Accuracy repair; frozen
grade history untouched, v1 record stands as written.

## Fix

- `desk/share_basis.py:validate_step_series`: a step series is
  usable when latest adjusted shares x latest cap close is within
  15% of Yahoo quoted market cap. The point-in-time counts before
  the step were the true smaller cap, so the series is correct as
  filed. Cap mismatch or no quote => stays no-data (fail closed).
- When Yahoo quoted `sharesOutstanding` self-validates (shares x
  price within 15% of quoted cap) and is fresher than the latest
  EDGAR point, it is appended as a cover-equivalent point effective
  the fetch/last-close date with provenance — never backdated.
  CRWV's Yahoo share count does not self-validate (class mismatch,
  472.8M x price = 0.84x quoted cap), so its EDGAR weighted count
  stands and nothing is appended.
- `build_share_info` fetches the Yahoo quote (cookie+crumb) only
  for step names; fetch failure leaves no-data with the reason.
- Provenance string records step, validation ratio, quoted cap,
  and any Yahoo-count supersession, per name.

## Validation (2026-12-29 close)

| ticker | step | latest EDGAR count | cap ratio vs Yahoo quoted | current count used |
|---|---|---|---|---|
| IREN | 1.90x 2024-08-28->2024-11-26 | weighted 398,557,846 filed 2026-11-05 | 0.939x ($5.99B quoted) | 424,357,381 Yahoo sharesOutstanding, cap ~$5.99B at $14.12 |
| WULF | 50.82x 2021-11-15->2022-03-31 | cover 501,521,605 filed 2026-11-06 | 1.000x ($5.32B) | EDGAR cover |
| CORZ | 0.46x 2023-11-06->2024-03-13 | cover 322,236,200 filed 2026-11-05 | 1.000x ($3.67B) | EDGAR cover |
| CRWV | 1.98x 2025-05-15->2025-08-13 | weighted 559,000,000 filed 2026-11-12 | 0.993x ($31.79B) | EDGAR weighted |

IREN note: EDGAR cache's latest dei cover count is 357,378,674 as
of 2026-04-30 (filed 2026-05-08); the 424.36M current count is
Yahoo's quoted sharesOutstanding, validated above — not an EDGAR
cover count, and recorded as such.

## Regrade (same caches, latest close 2026-12-29, stance/CTRL pass)

Before = v1 stop rule; after = validated-step exception. Only the
four step names change grade/value; convictions reshuffle slightly
board-wide via cross-sectional value ranks.

| ticker | grade | conviction | value stance | value score |
|---|---|---|---|---|
| IREN | B -> B | 0.880 -> -0.505 | 0 (no data) -> 0 | no data -> -0.204 |
| WULF | C -> C | 0.102 -> -2.119 | 0 (no data) -> -1 | no data -> -1.016 |
| CORZ | B -> B | 0.554 -> 1.724 | 0 (no data) -> 0 | no data -> +0.204 |
| CRWV | A -> A+ | 1.536 -> 3.934 | 0 (no data) -> +1 | no data -> +1.098 |

CRWV returns to the A+ it held before v1; WULF's value -1 stance
(from before v1) is restored. IREN value is now a real score:
-0.204, stance 0, grade B unchanged.

## Tests

share_basis_test.py 13/13 (3 new: IREN validated step + Yahoo
count appended not backdated; cap mismatch / no quote stays
no-data; CRWV-shape Yahoo shares not appended).
