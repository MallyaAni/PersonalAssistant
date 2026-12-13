# desk.deep-matter.com deploy
Static shell + sanitized grades/zones snapshot (no holdings) on Cloudflare Pages
project `desk-deep-matter`, custom domain desk.deep-matter.com, Cloudflare Access
self-hosted app, policy Allow only ani96bob@gmail.com (email PIN).
Phase 2: live dashboard + holdings behind Access, snapshot publish cadence.

Run (token transient env only, never committed/logged):
  python3 scripts/build-desk-site.py
  CLOUDFLARE_API_TOKEN=... python3 scripts/deploy-desk.py

2026-12-12 attempt: build OK (56 rows). Deploy blocked: credential-bearing
exec calls hit approval timeout; first run interrupted by service restart,
applied state unverified. Public check: desk-deep-matter.pages.dev 522,
desk.deep-matter.com no origin response. Re-run deploy after approval.

## Parity rule (Ani, Dec 12 2026)
Everything in the stock system must 100% match DeepMatter desk, including
the dashboard: one source of truth, same grades/zones/decisions/holdings/
catalysts/timestamps on desk, dashboard, alerts and notes. Desk is built
only from grades.json, zones_trendlines.json, current-holdings.json,
earnings_verified.json (same sources as dashboard), trader order
(action/holdings/changes/catalysts/board), as-of timestamps labelled.
scripts/parity-check.py compares desk snapshot.json field-by-field vs
sources; non-zero exit blocks desk publish, git sync and pre-delivery
(pre-delivery-check.py runs it).

## Live desk (Ani, Dec 12 2026 evening)
"everything should update live as per what we have here."
- desk-live/ Cloudflare Worker, route desk.deep-matter.com/api/live*,
  workers_dev=false (no ungated bypass), gated by same Access Ani-only app
  as the desk hostname. GET /api/live?tickers=A,B (max 80, validated)
  proxies Yahoo chart API server-side, 15s edge cache (normalized key),
  returns {generated_at, source, label, failed, quotes:{T:{price,
  prev_close, pct, quote_time, market_state}}}. Tickers ONLY — no holdings
  in worker; holdings stay in Access-gated snapshot.json.
- Desk page polls /api/live every 30s Mon-Fri 09:00-16:30 ET (one fetch on
  load anytime), updates LIVE price/%/distance-to-support-resistance and
  holdings LIVE value, banner labelled LIVE vs close-snapshot grades.
  Grades/zones/decisions never recomputed client/worker-side (parity).
- Snapshot publish cron desk-deep-matter-publish tightened 30m -> 5m
  market hours (grades/zones/holdings freshness; quotes need no publish).
- Parity checker extended: live banner/endpoint/30s poll/market-hours
  gate/decision LIVE cells present, worker 15s cache + Yahoo source +
  tickers-only + workers.dev disabled + route; snapshot parity unchanged.
- Deploy (parent, token transient env):
    python3 scripts/build-desk-site.py && python3 scripts/parity-check.py
    CLOUDFLARE_API_TOKEN=... python3 scripts/deploy-desk-live.py
    CLOUDFLARE_API_TOKEN=... python3 scripts/deploy-desk.py
  deploy-desk-live.py fails closed if Access Ani-only app/policy missing,
  verifies route + unauthenticated /api/live = 302 Access login.
- Local test: node desk-live/test-worker.mjs (mock Yahoo + mock cache).

## Shared dashboard clone (Ani, Dec 12 2026 evening)
Desk replaced entirely with the stock dashboard: ONE shared UI source
(`dashboard/shared/DashboardApp.tsx` + `shared/theme.css` + `shared/api.ts`
contract) rendered by both hosts. Artifact host
(`dashboard/client/src/App.tsx`) injects server-action adapter +
editable settings; desk host (`dashboard/desk/src/main.tsx`) injects
snapshot/live-worker adapter + read-only capability. Pure composition
(decision strips, status pill, action queue, catalyst timeline,
rotation, Today, strategy/desk-doc/grades/zones parsing) lives in
`dashboard/shared/compose/` and is imported by artifact server AND
desk builder/adapter — no duplicated rendering or data logic; the old
Python desk page is deleted (`scripts/build-desk-site.py` is a thin
wrapper invoking `dashboard/desk/build-snapshot.ts` + `build.mjs`).
Desk data: snapshot.json (schemaVersion 2) composed from the same
source files; live prices/history/intraday/live-session via desk-live
worker `/api/*` (tickers only, Access-gated, workers_dev=false).
Known desk-only gaps vs artifact DB: valuation/peer bars, buy
candidates, news catalysts, scenario sims, settings entry/note and
level editing (read-only) — sections render only when data exists,
never fabricated. Parity checker verifies dashboard payload fields,
bundle freshness hash vs shared source, shared-source wiring, and
worker endpoints; mismatch blocks publish.

## Canonical entry: deep-matter.com/#desk ONLY (Ani, Dec 12 2026 23:33 ET)
Ani uses only https://deep-matter.com/#desk. The root site is the older SPA
whose #desk hash view was a different desk — that was the bug. Now the
desk-live worker also routes deep-matter.com/ and injects a bootstrap into
the root HTML: at #desk it mounts the exact shared dashboard in place (URL
stays deep-matter.com/#desk), loading gated bundle/snapshot/live API from
deep-matter.com/desk/* (Access Ani-only app on /desk*). Unauthenticated
bounces through Access login at /desk and returns to /#desk. Snapshot is
served from Workers KV (binding SNAPSHOT_KV, namespace desk-snapshot,
published by deploy-desk-live.py / publish cron), never public. /desk and
desk.deep-matter.com/ are internal only, silently redirecting to /#desk.
Deploy: build + parity, then deploy-desk-live.py (creates/binds KV, deploys
worker routes apex /, /desk*, desk /api/*, puts snapshot, verifies root
bootstrap + gated 302s). Browser-verify deep-matter.com/#desk -> login ->
identical dashboard sections vs Stock Dashboard space.
