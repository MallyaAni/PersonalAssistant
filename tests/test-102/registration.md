# Test #102 — Delta-based risk analyst: trim via options vs trim to cash (pre-registration)

**Status: BLOCKED 2026-12-12 — default/default login rejected (see Outcome). Addenda A1-A11 registered pre-results. Not run. No live rule changed. Awaiting Ani: free account signup (email+password -> Secure Vault / API key) or paid tier.**
Registered 2026-12-12 at Ani's direction in chat: build a delta-based risk analyst as a
**backtest** (explicitly not a forward paper track) that will drive live trim decisions —
when the system calls a trim, choose among selling shares to cash, selling covered calls,
or selling shares + selling puts, so delta is dialled down instead of switched off.

## Question (one test, one question)

At a system trim trigger, does an analyst that picks the trim *instrument* by IV
percentile and price-vs-zone beat the dumb baseline — sell the 15% step to cash — on
risk-adjusted outcome, without giving back the drawdown protection the trim exists for?

## Feasibility: historical options data (researched 2026-12-12, vendor pages/comparisons)

Nothing options-related is configured in this workspace today (grep of files/ +
hidden_files/: no Polygon/Massive, Tradier, ThetaData, ORATS, Cboe or Alpaca config;
Alpaca was never set up). Ani has no live options chain feed; Schwab access is
read-positions-only by his rule. Options for historical EOD chains:

| Path | Cost | History | What you get | Verdict |
|---|---|---|---|---|
| **ThetaData Free** | $0 (account signup) | EOD from 2023-06-01, 1-day delay, ~20–30 req/min, 1 concurrent | EOD option quotes (bid/ask) via local Theta Terminal (Java) REST; **no Greeks/IV** — we compute IV + Greeks ourselves by Black-Scholes inversion of the real quotes | **Recommended first.** Real bid/ask = honest fills; ~3.5 years / ~880 sessions covers the grade panel's recent regime. Needs Ani to create the free account (credential via Secure Vault). |
| ThetaData Standard | $80/mo ($64/mo annual) | From 2016-01-01 | Tick NBBO, IV + 1st-order Greeks included | Best paid value: one month, bulk-download the universe, cancel. Use if free-tier fields/rate limits prove insufficient, or to extend sample pre-2023. |
| ORATS EOD archive | $599 one-time | Daily since 2007, ~6,000 symbols | Smoothed-surface Greeks/IV every strike, snapshot 14 min before close | Gold standard, overkill for one test; API floor $199/mo, no trial. |
| Massive (ex-Polygon) Basic/Starter | $0 / $29/mo | 2 years | Trade aggregates; Greeks/IV in **live snapshot only**, no historical Greeks, quotes only on $199 Advanced | Rejected as primary: no historical bid/ask → fills would be flattered. |
| Cboe DataShop EOD Summary | ~$240/symbol-year w/ Greeks (cart-priced) | From 2012 | Exchange NBBO + optional Greeks | Authoritative but universe-scale cost is prohibitive. |
| Tradier / Alpaca / yfinance | — | Current chain only | Live/delayed snapshot Greeks | No history; unusable for a backtest. (Useful later for the live analyst's inputs.) |
| Synthetic Black-Scholes | $0 | Full price history (2022–) | Model prices from realised vol × assumed IV/RV ratio | Sanity/robustness only — see below. Never the verdict. |

**What synthetic pricing can and cannot prove.** It can prove payoff *geometry*:
conditional on a vol assumption, how delta-equivalent exposure, premium capture and
assignment frequency behave across the three instruments. It cannot prove the analyst
works, because the analyst's core input — IV percentile, i.e. whether premium is rich —
would be an assumption fed into the model, not a market fact (circular). It also misses
the IV smile/skew (puts systematically richer than ATM), earnings IV crush, real
bid/ask spreads and liquidity in names like IREN, and early-assignment behaviour.
A synthetic PASS would be a statement about Black-Scholes, not about Ani's positions.

**Recommendation:** Path 1 (ThetaData free EOD, real quotes, our own Greeks). Validate
chain completeness on IREN + SNDK for a sample month before committing; if fields or
rate limits fail, escalate to one month of Standard ($80) — Ani's call either way.

## Design (frozen)

**Unit of analysis:** paired trim events, not a compounding portfolio (isolates the
instrument-choice question from entry/selection). Each event starts from a normalised
100-share position in the trigger name at the trigger close; all arms are marked daily
for 60 sessions. Portfolio-level compounding is a follow-up registration only if this
passes.

**Trigger set (point-in-time, from data already in the workspace):** a name in the
56-name universe whose published daily grade downgrades from A/A+ to B/C (grade panel,
1,051 sessions), plus #72 risk-off flip days for basket names held under #72. Zone-break
triggers are **excluded** from this registration: historical zones are not stored
point-in-time, and rebuilding them risks hindsight; if the analyst passes, a follow-up
registration adds zone-break triggers with a frozen PIT zone builder. Execution is the
session **after** the trigger close (close-based doctrine; no same-close fills).

**Trim size:** the live 15% step = cut delta exposure by 15 share-equivalents per 100.

**Arms (all start identical; only the trim instrument differs):**
- **A — Cash (dumb baseline):** sell 15 shares at next-session open, hold cash.
- **B — Always covered calls:** sell calls sized to the delta target — contracts =
  round(15 / (100 × call delta)) — 30–45 DTE monthly expiry, strike nearest 0.30 delta.
  Coverage capped at 100% of shares; any delta shortfall is sold to cash and recorded.
  (Note the arithmetic this exposes: a 0.30-delta call on only the 15 trimmed shares
  cuts just 4.5 equivalents — delta-targeting means writing calls against ~50 shares.)
- **C — Always sell-shares + sell-puts:** sell 15 shares; sell puts restoring **half**
  the cut delta (7.5 equivalents), 30–45 DTE, strike = highest listed strike at or below
  the nearest support-zone top if a zone is stored for that date, else nearest 0.30-delta
  strike. Cash-secured check: strike × contracts × 100 ≤ sale proceeds + premium +
  starting cash sleeve; if it fails, scale contracts down and record.
- **D — Analyst choice (the candidate):** at execution, using only data available that
  morning: IV percentile = rank of ATM IV vs trailing 252 sessions. IV pct ≥ 50 and
  price in upper half of / above the nearest zone (or ≥ 0.5 ATR above 20-session mean
  if no zone) → Arm B. IV pct ≥ 50 and price within 0.5 ATR above support (or ≤ 0.5 ATR
  below 20-session mean) → Arm C. IV pct < 50 → Arm A (premium too cheap to sell).
  Earnings inside the option's life → Arm A (no selling into a print). B and C are
  ablations: they attribute D's result to selection vs instrument.
- **Hold (reference only):** no trim. Not a candidate; bounds the upside-missed /
  drawdown-taken tradeoff.

**Option lifecycle (frozen):** hold to expiry; no rolls, no profit-taking closes in v1
(one question). Assignment at expiry if ITM; early assignment modelled only when
extrinsic value < $0.05 and ITM by > 5% (checked daily). Assigned puts re-establish
shares at strike; called shares leave at strike; proceeds to cash. No re-entry rule
inside the 60-session window (re-entry is the grade/zone system's job, tested elsewhere).

**Fills and costs:** real-chain path — sell options at bid, mark at mid, assignment at
intrinsic; $0.65/contract; stock legs 7.5 bps (house convention). Synthetic robustness
path — Black-Scholes mid ± half-spread proxy max($0.05, 3% of premium), IV = RV20 × 1.1
(sensitivities 0.9 / 1.3), reported separately and never pooled with real-chain results.

**Universe / period:** 56-name universe names with listed options and a grade-panel
history; period = data path's coverage intersected with the panel (free path:
2023-06-01 → latest complete session). Events with no listed 30–45 DTE chain, or
bid = 0 on the chosen contract, are excluded and counted (liquidity exclusion rate is
itself a reported result — if IREN-class names can't be filled, the live analyst can't
use them either).

**Feasibility gate before any simulation:** count trigger events in-window. Require
≥ 100 events across ≥ 15 names; if the free window is too thin, stop and escalate the
data decision (Standard $80 extends to 2016) rather than running an underpowered test.

## Metrics

Per arm, pooled over events (equal-weighted, per-event normalised): 60-session total
return; max drawdown of the event-marked path; Calmar; paired spread vs Arm A with
Newey–West t and bootstrap CI; sub-period splits (3 equal event-count thirds);
delta-exposure profile (mean share-equivalents held, days 0–60 — D must sit between
A and Hold, proving delta was dialled, not switched off); premium collected per event;
assignment frequency (puts assigned / calls assigned); upside capture vs Hold on events
where the name rose ≥ 10% in-window; downside avoided vs Hold where it fell ≥ 10%.

## Pass bar (frozen)

Arm D earns a live proposal only if **all** hold: (1) Calmar > Arm A and total return
> Arm A; (2) paired D−A spread NW t ≥ 2 or bootstrap 95% CI excludes 0; (3) maxDD no
worse than Arm A by more than 1pp; (4) beats Arm A in ≥ 2 of 3 sub-periods;
(5) robustness: IV-pct threshold 40 and 60, and delta target 0.25 / 0.35, do not flip
the sign of the D−A spread; (6) without-top-event sensitivity: removing the single best
event does not flip the sign. Anything less = FAIL, formulation rejected, live trim
stays sell-to-cash (or risk-transfer per Rule B). A PASS still needs Ani's adoption
decision and a follow-up registration for live inputs (live chain source, alert wording)
before it drives a real trim.

**Prior (pre-registered):** NEUTRAL-to-sceptical. Premium selling after a downgrade
means selling vol into names whose realised vol is usually rising; the IV-percentile
gate is the whole bet. The delta arithmetic (Arm B needs ~3× the share coverage a
naive "calls on the trimmed shares" intuition suggests) is a finding either way.

## Failure modes / honesty constraints

- IV percentile needs 252 sessions of ATM IV per name before the first eligible event —
  on the free path that pushes first events to ~mid-2024 unless IV history is seeded
  from the same EOD chains (it is: compute ATM IV for every session from 2023-06-01;
  events before 252 sessions of IV exist are excluded and counted).
- EOD quotes are a close snapshot; live execution would be intraday at the open after
  the trigger — fills will differ. Bid-side selling is the conservative correction.
- Survivorship: universe is today's 56 names; names that left the universe are absent.
  Stated, not fixable on the free path.
- Tax, margin interest and IRA-vs-taxable placement (IRE/ASTS puts sit in IRAs) are out
  of scope; a live version must respect account constraints (no naked puts in IRAs —
  Arm C is cash-secured by construction).
- Leveraged ETFs excluded, consistent with risk-transfer rules.

## The one decision needed from Ani

Approve the data path: **(i)** free ThetaData account (signup + credential in Secure
Vault; $0; EOD from Jun 2023; we compute Greeks), **(ii)** ThetaData Standard one month
($80; from 2016; Greeks included), **(iii)** ORATS archive ($599 once; from 2007), or
**(iv)** synthetic-only (not recommended — cannot prove the IV gate). Nothing is signed
up for or purchased until he picks.

## Addendum 2026-12-12 (Ani, before any data pull or results seen)

**A1. Expiry choice is a first-class dimension, rule fixed ex ante.** Primary rule
(replaces "30–45 DTE monthly" wording): at execution, choose the listed expiration
with DTE in **[21, 45]** closest to **35 DTE**; ties -> later expiry. Weekly vs
monthly is not distinguished — nearest-to-35 within band wins, whatever its type.
If no expiry in band, event is a liquidity exclusion (counted). Registered robustness
variants (reported, never selected on): short band **[7, 14]** nearest 10 DTE;
long band **[45, 60]** nearest 52 DTE. Sign of D−A must not flip across bands to
claim robustness (extends pass-bar item 5). Theta/gamma tradeoff, stated in advance:
shorter expiry = faster theta decay (more premium per day) but higher gamma and
assignment risk near the strike, and delta drifts faster off target; longer expiry =
slower theta, delta nearer target for longer, more vega exposure to IV moves.

**A2. Dynamic delta switching (Arm D is dynamic; B/C stay static controls).**
Arm D holds a delta **state** with hysteresis:
- **Trimmed state** (entry state): target = 85 share-equivalents per 100 (the 15 cut).
- **Restored state**: target = 100 share-equivalents (full delta back on).
- **Restore trigger** (close-based, checked daily, executed next session): grade back
  to A/A+ **or** close ≥ 0.5 ATR above the 20-session mean after having been below it
  at entry (zone-reclaim proxy; no PIT zones, same constraint as trigger set).
  Action: buy back short calls at ask / close short puts at ask / rebuy sold shares —
  whichever restores delta to ~100, in that order.
- **Re-cut trigger**: grade downgrades again to B/C **or** close ≤ 0.5 ATR below the
  20-session mean. Action: re-apply the analyst choice (IV pct + position vs mean)
  to cut back to 85.
- **Hysteresis / churn control:** minimum 5 sessions between switches; **max 4
  switches** per 60-session event window; a switch only executes if current
  delta-equivalents are ≥5 from the new target (band, not point).
- **Costs:** every switch leg pays real spread (buy at ask, sell at bid) + $0.65/
  contract; stock legs 7.5 bps. Switch count and switch cost per event are reported
  metrics. Dynamic D must beat static B and C, not only A, to claim switching value.
- Arms B and C remain exactly as registered (static, hold to expiry) as controls.

**A3. Execution timing forced by EOD-only data (implementation note, pre-results).**
Free ThetaData is an EOD snapshot; local price files have no Open column. Execution
session = T+1 (session after trigger close); stock legs fill at T+1 close, option
legs at T+1 EOD bid (sell) / ask (buy). Marks daily at close/mid for 60 sessions
from execution. This replaces "next-session open" for Arm A so all arms share one
fill clock. Stated limitation: live intraday fills will differ; bid/ask-side fills
are the conservative correction.

**A4. VIX layer (Ani addendum 3, 2026-12-12, pre-results).** VIX is context/timing,
never a standalone trigger (standing doctrine); brake level ≥30. Inputs PIT only:
VIX close on trigger session T (data/vix_close.csv), its 5-session change, and
structure = close vs prior 5-session high/low. Regimes, evaluated at entry and at
each dynamic switch:
- **Crash/spiking:** VIX ≥ 30, or VIX ≥ 25 and 5-session change ≥ +20% (spiking
  structure). Rule: **no new short puts** (assignment-into-crash risk despite rich
  premium); analyst choice restricted to covered calls or cash; delta cut deepens
  to **25 share-equivalents** (target 75) for this entry/switch.
- **Elevated, rolling over:** VIX in [20, 30) and close below its 5-session high
  (reversal structure). Premium-selling sweet spot: IV-pct gate threshold lowers
  50 -> **40** for puts/calls.
- **Low/complacent:** VIX < 15. Premium cheap: IV-pct gate threshold raises
  50 -> **65**; below that, shares/cash preferred over selling options.
- Otherwise (15–20, or elevated but making new highs below 25): base rules.
**Control:** Arm D-noVIX = identical dynamic analyst with A4 disabled. The VIX layer
claims value only if D beats D-noVIX on the paired spread; both reported. Regime
occupancy across events is a reported result (if crash regime has <10 events, its
sub-result is labelled underpowered, not pooled silently).

**A5. Greeks beyond delta (Ani addendum 4, 2026-12-12, pre-results).** Each Greek
has a decision role; computed by our BS inversion of real bid/ask (greeks.py).
- **Gamma — instability/assignment guard + expiry input.** At entry, reject a
  candidate contract whose |gamma| > 0.05 per $1 (delta would move >5 equivalents
  per $1 underlying move on a 1-contract-per-100-shares basis scaled to position);
  prefer the next strike out / longer expiry in band. During holding, if spot
  within 2% of strike **and** DTE ≤ 7 **and** extrinsic < $0.10: close/roll trigger
  (buy back at ask) instead of riding pin/assignment risk. Reported: gamma-guard
  firings per event.
- **Theta — efficiency selection.** Among strikes within ±0.05 delta of target,
  choose max theta per unit |delta| (decay income per unit exposure kept). Theta
  never overrides the delta target or gamma cap. Reported: premium/day collected.
- **Vega — event/regime guard.** Short vega into earnings inside option life is
  already excluded (Arm A). Additionally: in A4 crash regime, no new short-vega
  position with vega > $0.10 per vol point per contract (scaled) — reinforces the
  no-new-puts rule for calls too. IV-crush benefit is measured, not assumed:
  report P&L decomposition delta vs theta vs vega per arm (BS attribution on marks).
- **Rho:** negligible at ≤60 DTE; computed in greeks.py, no decision role, stated.
- **Vanna/charm:** explicitly **excluded** in v1 — EOD-only quotes make second-order
  estimates too noisy to gate decisions honestly; revisit only with intraday data.
**Control:** Arm D-noGreeks = dynamic analyst with A5 guards/selection disabled
(strike = nearest 0.30 delta, no gamma cap/close trigger). A5 claims value only if
D beats D-noGreeks paired. Ablation ladder reported: A, B, C, D-noVIX, D-noGreeks, D.

**A6. Validation protocol (Ani directive 2026-12-12: no mistakes; evidence, not claims).**
Any failed check blocks the verdict until fixed or disclosed in the report.
1. Greeks/IV: textbook + parity + round-trip (test_greeks.py) **plus chain-level
   sanity** on every pulled chain: call price non-increasing in strike, put
   non-decreasing; bid ≤ ask; mid within arbitrage bounds (call: max(S−K,0) ≤ mid
   ≤ S; put: max(K−S,0) ≤ mid ≤ K); zero/stale quotes (bid=0, or unchanged mid
   5+ sessions with zero volume if volume present) filtered **with counts**.
2. Point-in-time audit: every input timestamped ≤ decision close T; execution T+1;
   IV percentile trailing 252 only; beta trailing only; earnings dates as known
   ex ante approximated by actual dates (stated approximation).
3. Fill audit: ≥5 sample trades hand-checked against raw chain rows (bid fill,
   $0.65/contract, stock 7.5 bps); assignment/expiry settlement verified on samples.
4. Control reproduction: Arm A reconciled independently from share prices alone
   (85 shares + cash sleeve) to the cent.
5. Accounting identity: daily cash + shares×close + options×mid ties to P&L ledger;
   max abs residual reported, must be < $0.01/event-day.
6. Sensitivity: spreads ×1.5 wider (sell at bid−0.25×spread), fees ×2, delta
   0.25/0.35, DTE bands (A1), IV-pct 40/60.
7. Failure reporting: data gaps, dropped/liquidity-excluded events, survivorship
   (today's universe), regime occupancy — all with counts.

**A7. Quant additions (Buddy's design calls, Ani directive 2026-12-12, pre-results).**
- **Skew use:** put-arm strike selection records 25-delta put IV minus ATM IV (skew);
  analyst prefers puts only if skew ≥ 0 (puts not cheap vs ATM); else calls/cash.
  Control: D-noSkew. Rationale: selling underpriced downside insurance is the
  classic premium-selling leak.
- **Liquidity filter:** candidate contract requires bid > 0, spread ≤ 25% of mid
  (or ≤ $0.10 absolute), else next strike / exclusion counted. Applies all arms.
- **Roll rule:** only the A5 gamma close trigger may close early; no profit rolls
  in v1 (one question). Expired/assigned positions do not auto-reopen; re-entry
  only via A2 restore/re-cut switches.
- **Capital efficiency:** report cash tied up per arm (cash-secured put collateral,
  covered-call share lock) and return on capital at risk alongside per-event return;
  margin modelling excluded (cash-secured by construction, IRA-safe).
- **Tax-lot note:** assignment/call-away creates taxable events in taxable accounts;
  out of scope for verdict, flagged for live proposal.
- Each addition ablated in the ladder where it binds; if it never binds, reported
  as non-binding rather than claimed.

**A8. Pilot first: SNDK + IREN (Ani directive 2026-12-12).** Neither name has a
grade-downgrade event in-window, so pilot triggers are mechanical: first session
of each quarter 2024Q1–2025Q4 (8 dates × 2 names = 16 pilot events), full mechanics
(all arms, expiry, dynamic delta, VIX, Greeks, beta) + A6 checklist. Pilot =
**mechanics validation only, NOT a statistical verdict**; pass bar unchanged.
Then expand to the 129-event universe for the registered verdict.

**A9. Beta (Ani addendum, 2026-12-12, pre-results).** Rolling **60-session beta vs
QQQ**, PIT (trailing closes ≤ T; matches risk-transfer correlation window).
Beta-adjusted delta = share-equivalents × beta, reported alongside raw delta for
every arm; portfolio beta before/after per arm reported. Analyst cut scaled:
cut_equivalents = 15 × clamp(beta, 0.7, 1.5) — high-beta name gets a deeper cut
for the same trim signal, capped to avoid absurd sizing. **Control:** D-noBeta
(flat 15 cut). Beta layer claims value only if D beats D-noBeta paired; beta
distribution across events reported (if most betas ≈1, layer is near-non-binding
and labelled so).

**A10. Beta demoted; total/idiosyncratic vol is the risk scaler (Ani correction
2026-12-12, supersedes A9 scaler, pre-results).** Beta is reported context only —
IREN-class names move far more than the index; idiosyncratic vol dominates and
beta is unstable with low explanatory power. Primary scaler: **total realized
vol** (20-session, annualised, PIT) with decomposition reported per name:
total var = beta²·var(QQQ) + idiosyncratic var; R² shown so beta's weakness is
visible. Delta cut scaled by total vol: cut = 15 × clamp(RV20 / 40%, 0.7, 1.8)
(40% = reference vol; high-vol name cut deeper for same signal). Beta-adjusted
exposure remains a secondary diagnostic only. Control: D-noVolScale (flat 15).

**A11. Zones central (Ani addendum 2026-12-12, pre-results).** PIT zone
reconstruction per level-provenance rule: confirmed swing pivots (5-session
fractal) on daily closes using only data ≤ T, clustered into zones (width =
0.5×ATR14), touch episodes counted; nearest support below / resistance above
spot. Feasibility: implement builder once, apply to all event names (price
history exists); if builder fails validation on SNDK/IREN pilot vs stored zones,
fall back to pilot-only zones + stated expansion path. Roles:
- **Strike placement:** call strike = first listed strike ≥ resistance-zone low
  (within delta 0.15–0.45, else nearest 0.30-delta); put strike = first listed
  strike ≤ support-zone high (same delta bounds).
- **Delta target by zone position:** price in/above resistance zone -> cut
  ×1.25 (write calls); price in support zone -> restore bias / sell puts, cut
  ×0.75; mid-structure -> base cut. Multipliers clamp with A10 vol scaler.
- **Dynamic switches:** close back above support-zone high after break =
  restore trigger; close below support-zone low = re-cut trigger (replaces/
  augments A2 mean-based triggers; grade trigger unchanged).
- **Control:** D-noZone (A2 mean-based, 0.30-delta strikes). Zone layer claims
  value only if D beats D-noZone paired.


## Outcome 2026-12-12 (default-login attempt, Ani-approved, no signup)
- Java: apt stalled; Temurin JRE 21.0.13.1 tarball in ~/workspace/thetadata/ (durable).
- Theta Terminal v1.8.7 from official https://download-stable.thetadata.us/
  (sha256 1bc36e0420ff4103ecb61dcbcf25e56436e11484dd66a0aa4c7307e7ef803ccc),
  stored ~/workspace/thetadata/ThetaTerminal.jar.
- VM egress is HTTP-proxy-only: direct raw TCP to nj-*.thetadata.us:12000/20000
  dies on fake DNS (198.18.x.x). Built ~/workspace/thetadata/proxy_forwarder.py
  (CONNECT tunnel verified 200; manual TLS 1.3 handshake to nj-a:12000 through
  tunnel succeeds).
- Terminal with default/default: MDDS+FPSS 'Unable to connect', SSLException
  Unsupported/unrecognized SSL message, involuntary disconnect on every host.
- Official Python library (thetadata, ~/workspace/thetadata/venv):
  ThetaClient(email='default',password='default') -> AuthenticationError;
  api_key='default' -> AuthenticationError. Auth server reachable via HTTPS;
  credentials rejected. Conclusion: default/default no longer grants free data
  (docs still claim it does); free access now requires a registered account.
- No account created, nothing purchased, no live rule changed, no results seen.
  Addenda A1-A11 remain pre-registered. Next step is Ani's: create free account
  at thetadata.net, hand over via Secure Vault (password or td1_ API key), then
  smoke test IREN+SNDK -> pilot (A8) -> 129-event verdict.
- Restart recipe: cd ~/workspace/thetadata && python3 proxy_forwarder.py &
  ./jdk-21.0.13.1+2-jre/bin/java -jar ThetaTerminal.jar <user> <pass>
  (config_0.properties hosts pointed at 127.0.0.1 forwarders; original backed up
  as config_0.properties.orig). Python-lib route needs no terminal:
  env -u no_proxy -u NO_PROXY ./venv/bin/python (proxy env otherwise breaks it).

## Outcome 2026-12-12 (free account created; auth blocked on connector hosts)
- Free account created (ani96bob@gmail.com, verified by Ani); API key stored via
  Secure Vault as custom.thetadata. Ani authorized pilot.
- Auth attempt: surrogate -> POST nexus-api.thetadata.us/identity/terminal/auth_user
  returned HTTP 401 (twice). Root cause found: connector was registered with
  api_hosts www.thetadata.net/thetadata.net (website), so Sentinel never swaps the
  surrogate on the real API host. Placement bearer_header; ThetaData reads key from
  JSON apiKey field (official thetadata lib client.py).
- Fix: credentials.request_api_access reconnect=true with api_hosts
  [nexus-api.thetadata.us, mdds-01.thetadata.us]; Ani must re-enter API key on the
  capture page. No purchase, no live rule change, no results seen.
- Built ready to run: custom connector doc + helper
  (~/workspace/custom-connectors/custom.thetadata/bin/thetadata_client.py:
  surrogate auth -> token in memory -> official-lib gRPC via local CONNECT
  forwarder with ssl_target_name_override), test-102/smoke.py (subscriptions,
  expirations, IREN/SNDK chain fields, depth probes 2023-06/2023-12/2024-06),
  test-102/pilot.py (arms A/B/C/D-dynamic/Hold, A1-A5/A7/A10, A11-lite zones,
  cached chains, 25 req/min). All compile; greeks tests pass.
- Pilot caveats found pre-run: SNDK price history starts 2025-02-13 (spin-off),
  so 2024 pilot quarters have no SNDK events (exclusions counted); SNDK IV seed
  cannot reach 252 sessions in pilot window (weekly grid, min 20 points, else
  D falls to cash); normalised 100-share Arm B coverage cap = 1 contract, delta
  shortfall recorded. Local price files end 2026-11-06 (pilot window unaffected).
- Next: Ani re-enters key -> smoke -> pilot + A6 checklist -> gate re-run ->
  129-event verdict run.

## Addendum A12 (2026-12-12, pre-full-run-results; pilot v1 mechanics exposed flaw)
Pilot v1 (mechanics only, no verdict) showed Arm C never traded: normalised
100-share position, trim 15 shares, proceeds cannot cash-secure even 1 put
contract (100-share obligation). Same granularity flaw capped Arm B at
1 covered call regardless of delta target. Fix, registered before any
full-run results:
- **Normalisation (all arms identical):** 1,000 shares. Trim = 150 shares
  (15%). Delta cut target scales x10: cut_eq = 150 x clamp(RV20/40%,0.7,1.8)
  (A10), crash cut 250. D restore/recut thresholds scale x10 (950/900,
  restore to 1,000, recut to 850). Returns/maxDD are scale-free; premium
  and fees scale with contracts.
- **Arm B:** calls n = round(cut_eq/(100|delta_call|)), capped at coverage
  shares/100 = 10 contracts; shortfall recorded.
- **Arm C:** sell 150 shares + short puts n = round((cut_eq/2)/(100|delta_put|)).
  Cash-secure check is against TOTAL position value (1,000 x spot at exec),
  not trim proceeds: require strike x 100 x n <= 1,000 x spot (margin
  against whole position; retained 850 shares + cash collateralise).
  Reduce n until satisfied; n=0 counted as no-trade. Required collateral
  vs cash+premium recorded per event. D-choice-C identical rule.
- **Zero-volume fill policy:** a contract is fillable only if EOD volume > 0
  (free EOD has no open-interest field; volume is the only activity field —
  OI>0 alternative unavailable on this tier, noted). No fillable contract =
  no-trade, counted, arm falls back to Arm A behaviour for that leg.
  Sensitivity arm: identical run allowing zero-volume fills (pilot v1
  policy). Primary verdict uses volume>0; sensitivity reported alongside.
- Pilot v2 re-runs from cache only (no key): fills from cached exec-date
  chains; daily marks from cached contract history where present, else
  nearest cached chain quote for that contract <=7 days old, else BS mark
  (counted). Full run pulls contract histories, so mark fallback is
  pilot-only.

## Addendum A13 (2026-12-12, pre-full-run-results; Ani approved hybrid seed)
Daily-252 IV seed = 13,098 chain sessions (~8.9h at 25/min free throttle).
Hybrid seed replaces it, registered before any full-run results:
- Per event, IV-percentile reference set = ATM IV sampled **weekly (every 5th
  session) over the 252 sessions before execution (~52 points) PLUS daily ATM
  IV for the last 60 sessions** before execution. Union across events per name
  is pulled once (cached chains); exec-date chain always pulled.
- IV percentile = rank of exec ATM IV vs that hybrid reference set (points
  strictly before exec date). Minimum 20 reference points else iv_pct=null
  and D falls back to Arm A choice (counted).
- Rationale: percentile is a rank statistic; weekly sampling of the older
  year + daily recent quarter preserves rank accuracy where regime matters,
  at ~1/4 the requests. Stated approximation vs frozen daily-252; sensitivity:
  report iv_pct correlation hybrid-vs-weekly-only on pilot names if computable.
- Events whose reference window starts before 2023-06-01 (free-data start)
  use available points only; count reported in gate re-run. Feasibility gate
  (>=100 events, >=15 names) re-run on events with exec chain + >=20 seed pts
  + 60-session forward window in price data.

## Outcome 2026-12-12 (full run, A1-A13)
Pull: range requests (one per name-quarter) — 8,137 planned seed/exec chain
sessions, 229 requests phase 1 (0 failures) + 956 picked contracts phase 2.
Split adjustment: price files split-adjusted vs unadjusted strikes
(ANET/KLAC/LRCX/NVDA/AVGO pre-split); parity-implied spot + scaled contracts.
Gate PASS: 117 events / 26 names (12 excluded: 60-session forward window
beyond price data). Mean 60-session return / maxDD / Calmar:
A cash +14.12% / -15.60% / 0.90; Hold +16.62% / -17.96% / 0.93;
B covered calls +10.83% / -14.42% / 0.75 (called 48/117);
C sell+puts +14.84% / -16.59% / 0.89 (assigned 24);
D analyst +15.30% / -16.97% / 0.90 (choices A89/B13/C15, 385 switches).
D-A +1.18pp, NW t 2.24, bootstrap CI [+0.42,+2.10]pp; sub-periods
+1.77/+1.05/+0.73pp; without-top +0.98pp; robustness sign holds
(IV40/60, delta25/35, DTE bands, zero-vol all positive).
Bars: 1 FAIL (Calmar 0.90 not > A 0.90), 2 PASS, 3 FAIL (maxDD 1.37pp
worse than A, limit 1pp), 4 PASS, 5 PASS, 6 PASS.
**VERDICT: FAIL** as registered. D beats cash on return with significance
but gives back drawdown protection — the exact failure the bar guards.
Ablations ~identical to D (VIX/Greeks/zone/volscale/skew non-binding:
crash regime 1 event, D mostly chose A then dynamic restore/recut churn
385 switches drove the spread, not instrument selection). C alone
+0.73pp NWt 3.15. No live rule change; trim stays sell-to-cash/risk-transfer.
A6: greeks pass; 0 crossed quotes exec chains; 5/5 fill hand-checks exact;
Arm A reconciliation 0/117 mismatches; premium ledger diff 0; BS marks
B28/C24/D0; iv_pct null 4 (seed min 0 ETN 2023-06-02, median 98);
earnings-in-life 47; key env-only, grep 0 hits in files.

## Follow-up outcome 2026-12-12 evening (Ani directed; EXPLORATORY, post-hoc)
Decomposition in test-102/followup_report.md. D's DD breach ~83% churn
(D-no-restore DD diff -0.22pp vs D -1.37pp) but churn also carried the
edge (+0.17pp t0.73 without it). Static C genuinely trades DD for premium
in deep/late falls (-0.99pp DD, worst-10 = 67%). C zone-gated exploratory:
+0.26pp t3.13, DD -0.13pp, Calmar 0.914 — candidate for fresh
pre-registration only. B-gated exploratory improves B (+2.97pp hold /
+1.66pp cash variant) but beats neither A nor Hold; B losses concentrated
in called-away/upside events (-10.26pp) yet PIT upside cap not reliably
observable. VERDICT unchanged: FAIL, no live adoption.
