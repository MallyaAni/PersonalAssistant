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
(pre-delivery-check.py runs it). Static limitation: live prices/charts
remain dashboard-only; desk shows labelled close-based snapshot.
