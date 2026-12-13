# Test #102 — delta risk analyst (ThetaData free path, Ani approved 2026-12-12)

Spec: `../test-102-delta-risk-analyst-registration.md` (frozen). Requirements from Ani:
accurate live data going forward + accurate backtest pricing (real bid/ask fills, no synthetic verdict).

## Verified free-tier terms (ThetaData docs, checked 2026-12-12)
- Options FREE: EOD granularity only, first access 2023-06-01, **1-day delay**, 30 req/min.
  Only historical endpoint = EOD report (generated 17:15 ET, last NBBO). No real-time endpoints,
  no streaming, no bulk, no open interest, **no IV/Greeks** (we invert bid/ask ourselves: greeks.py).
- Docs conflict: text says "1 year of free historical EOD" vs table 2023-06-01 (~3.5y). Plan on
  verifying actual depth on first pull; quote (bid/ask) fields may not exist before 2023-12-01.
- **"Live" on free = none.** Cheapest accurate-live upgrade: Options **Value $40/mo**
  (real-time quotes, 1-min bars, from 2020; still no Greeks — we compute). Standard $80/mo adds
  tick + IV/1st-order Greeks + bulk. Not purchased; Ani's call when live analyst is proposed.
- Terminal: Theta Terminal must run locally (Java 17+, 21 recommended; VM currently has **no Java** —
  install openjdk-21 first). Docs: free data can log in with username/password `default`/`default`
  without an account; a free account (thetadata.net, email+password, no card per homepage) is the
  durable route. Credentials via Secure Vault -> materialised creds file, never in code/chat.

## Feasibility gate (computed 2026-12-12, events.py)
Grade downgrades A/A+->B/C: from 2023-06-01 **129 events / 27 names (PASS >=100/>=15)**;
from 2023-12-01 (bid/ask era) 111/25 PASS; from 2024-06-01 93/25 FAIL.
Caveat: IV-percentile needs 252 sessions of ATM IV seeded from EOD chains before first eligible
event — if seeding only counts bid/ask-era data, eligible events shrink toward the 93 figure and
the gate is marginal. #72 risk-off flips not yet counted (daily regime series not exported;
conservative). Resolve seeding rule at first data pull; if gate fails, escalate ($80 Standard)
per spec rather than run underpowered.

## Built
- `greeks.py` + `test_greeks.py` — BS price/Greeks, IV inversion from bid/ask; validated vs Hull
  textbook values, put-call parity, round-trips incl. IREN-like high-vol. Run: `python3 test_greeks.py`
- `events.py` — trigger extraction + gate; writes `events.json`.
- `ingest.py` — Terminal REST client skeleton: per-contract EOD, disk cache, 25 req/min throttle,
  fill-at-bid + $0.65/contract model.

## Run steps once access exists
1. Install Java 21 on VM; download Theta Terminal (https://download-stable.thetadata.us/ per docs).
2. Ani creates free account at thetadata.net (email + password; no card) OR authorises default/default
   trial first. Password goes to Secure Vault only; materialise creds file for `--creds-file`.
3. Start terminal; smoke-test IREN + SNDK one month: verify bid/ask fields, actual history depth,
   list-endpoint access on free tier.
4. Pull event-window chains + ATM IV seed series (cached, throttled); count liquidity exclusions.
5. Re-run gate on eligible events; then implement arms A-D per frozen spec. No live rule changes.

## Update 2026-12-12 (account created, auth blocked)
Free account ani96bob@gmail.com created and verified; API key in Secure Vault as
custom.thetadata, but connector registered with website hosts, so auth 401s.
Reconnect with nexus-api.thetadata.us + mdds-01.thetadata.us requested; Ani
re-enters key, then run smoke.py, then pilot.py. Helper:
~/workspace/custom-connectors/custom.thetadata/bin/thetadata_client.py

## Update 2026-12-12 (reconnect attempt, still 401)
After disconnect/reconnect, auth POST to nexus-api.thetadata.us/identity/terminal/auth_user
still HTTP 401 (empty body) for body+bearer and body-only; dummy key also 401.
Payload verified byte-equivalent to official thetadata lib (apiKey JSON, TD-TERMINAL-KEY header).
Surrogate entry placement=bearer_header. Two indistinguishable causes: (1) Sentinel swaps
surrogate only in Authorization header, leaving hsurr: literal in JSON apiKey body which
ThetaData rejects; (2) stored key value wrong/rotated. Smoke/pilot not run; no data pulled.

## Update 2026-12-12 (transient key, smoke+pilot RUN)
Ani approved transient raw-key use (env only, deleted after pull). grpcio could not
reach local forwarder in VM; manual_grpc.py speaks gRPC over HTTP/2 via CONNECT
tunnel (h2 lib). Auth OK free tier (0/0/0). Smoke: IREN+SNDK expirations listed;
EOD chains with real bid/ask at 2023-06-15 (18 rows), 2023-12-15, 2024-06-14,
2025-06-16 SNDK, 2025-12-10 both. SNDK 2024-06-14 no data (pre-spin).
Pilot: 11 events run, 5 excluded (SNDK pre-spin). Mean ret60/maxDD: A +40.8/-31.3,
B +13.9/-13.3, C +40.8/-31.3 (=A: cash-secured put infeasible on 15-share proceeds,
never traded - spec flaw to fix before full run), D +44.7/-35.3, Hold +48.0/-35.8.
Mechanics only, NOT verdict. Cache: 279 files, 266k chain rows, 0 crossed quotes.

## Update 2026-12-12 (A12 + pilot v2, cache only, no key)
A12 registered pre-full-run: 1,000-share normalisation all arms, Arm C puts
cash-secured vs total position value (margin), volume>0 fill policy
(no OI field on free EOD) + zero-volume sensitivity.
Pilot v2 (11 events, mechanics only): PRIMARY vol>0 — A +40.8/-31.3,
B +40.5/-25.4 (prem $13,282, no-trade 4/11), C +41.6/-32.9 (prem $5,431,
traded 5/11, no-trade 6), D +46.4/-33.7 (choices A9/B2/C0, 34 switches),
Hold +48.0/-35.8. SENSITIVITY zero-vol ok — B +36.8/-24.1, C +44.0/-33.3
(assigned 3), D +45.9/-34.2. A/Hold identical to v1 (scale invariance check).
A6: greeks pass, 0 crossed quotes exec chains, premium-ledger diff 0,
fill hand-check IREN 2024-07-02 C10 bid 4.10 vol 1 match, 0 BS marks
(all marks cached chain/hist quotes).
Full pull ready: full_pull.py (estimate default; --pull with
THETADATA_API_KEY env). Daily-252 seed union = 13,098 chain sessions +
<=258 contract hists = 13,356 req, ~8.9h at 25/min, resumable.
15/27 names have <252 seed sessions before first event (free data starts
2023-06-01) — early events get short IV history, counted in gate re-run.

## Full run outcome 2026-12-12
A13 hybrid seed; range-request pull (229 req phase1, 0 fail; 956 contracts
phase2). Split-adjusted prices vs raw strikes handled via parity-implied
spot. Gate PASS 117/26. D +15.30%/-16.97%/Calmar0.90 vs A +14.12%/-15.60%/
0.90; D-A +1.18pp NWt2.24 bootCI[+0.42,+2.10]. Bars 1,3 FAIL.
VERDICT FAIL — no live adoption. Ablations non-binding; spread came from
dynamic restore/recut churn (385 switches), not instrument selection.

## Follow-up 2026-12-12 evening (Ani directed, exploratory post-hoc)
Timing/churn decomposition + covered-call upside gate. Cache only, exact
reproduction of A/B/C/D (max ret diff 0.0). Report: followup_report.md;
code followup.py / followup_analysis.py / followup_b.py.
D-no-restore: +14.29%/-15.83% (vs A +0.17pp t0.73, DD -0.22pp) — churn was
both D's edge and its DD breach. C static DD -0.99pp vs A concentrated in
deep/late troughs (delta 928->968 at trough, assigned 24). C zone-gated
(<=2% above PIT support, 30 traded): +14.38%/-15.73%/Cal0.914, +0.26pp
t3.13, DD -0.13pp — exploratory lead, needs fresh registration.
B-gated (room<=5%): hold variant +13.80%/-16.32%, cash variant
+12.49%/-14.92% — improves B, beats neither A nor Hold. FAIL stands.
