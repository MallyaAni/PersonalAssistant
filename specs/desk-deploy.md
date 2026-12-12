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
