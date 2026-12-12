# GitHub migration + version-control plan — stock system (2026-12-12)

Status: PLAN ONLY. Nothing pushed, deleted, or modified in the repo.

## Findings

### Local stock system
- `~/workspace/goals/daily-end-of-day-stock-analysis/` = 3.3 GB, 54,958 files.
  - `files/` 1.4 GB excl. venvs: 109 top-level .py, 118 top-level .md, ~639 .md / 2,324 .py total (incl. subdirs), test registrations/results, specs (risk-transfer, experiment register), grades/zones JSON, data/ 196 MB (EDGAR, prices, fundamentals), h3-paper-trading 178 MB.
  - Bulk is NOT source: venvs (torch/lightgbm .so, 420 MB single file), EDGAR JSON duplicated across paper-trading dirs, 8,678 XML, ranker/test datasets (15–45 MB each), logs, charts, __pycache__.
  - `hidden_files/` 373 MB: run logs, EOD drafts — and SENSITIVE: current-holdings.json (positions), executions-ledger.csv/md (trades), econfirm-watermark. Never commit.
- Dashboard: `~/workspace/ts-spaces/stock-dashboard/` 428 MB incl. node_modules + app.db (SQLite, contains live data — exclude db, commit client/server source + package.json/lock). space_data 37 MB = runtime data, exclude.
- Hooks: ~/hooks/definitions/ 10 stock alert JSONs. Crons: goal crons/ ~20 job definitions (daily/minutely/weekly). Commit copies as ops/ definitions (strip chat_id/device metadata).
- gh CLI present but NOT logged in. No GitHub auth on VM. Push needs Ani-approved auth (fine-grained PAT via Secure Vault, or gh auth login by Ani).

### GitHub repo MallyaAni/PersonalAssistant (public read)
- 181 refs: many codex/*, desk/* branches + refs/archive/* — heavy branch sprawl already.
- HEAD 779046f 2026-11-20 "grades export 2026-11-20". Shallow clone 237 MB, 3,830 files: backend/, frontend/, prompts/, skills/, docker, alembic, exports/ — a full PersonalAssistant app, NOT just stock system. backend/agents/trading/desk/ is the grade source per MEMORY.
- Replacing contents = deleting a working app codebase + history-bearing branches. Must tag/backup first; recommend archive branch `archive/pre-stock-system-2026-12-12` + keep codex/desk branches untouched initially.
- Branch protection: cannot verify without auth (public API unauthenticated check not done for protection rules — verify after auth).

### Deep Matter desk — Ani's own domain (corrected 2026-12-12)
- deep-matter.com is Ani's domain, not a third party. Verified public DNS 2026-12-12 (DoH): NS apollo/wanda.ns.cloudflare.com (Cloudflare DNS), apex+www proxied through Cloudflare (104.21.64.36 / 172.67.175.232), no MX. Serves a static SPA ("DeepMatter · Private intelligence", /assets/index-*.js, last-modified 2026-11-06) — consistent with Cloudflare Pages or static origin behind Cloudflare. desk.deep-matter.com = NXDOMAIN (subdomain free).
- Dashboard options:
  1. **desk.deep-matter.com on Cloudflare Pages (recommended)**: static export of dashboard from GitHub repo via Pages Git integration/Actions; Cloudflare Access (Zero Trust, free tier) in front — email one-time-PIN or Google login, only Ani. Holdings data never public. Custom domain = one DNS record in his Cloudflare zone.
  2. Path on apex (deep-matter.com/desk): merges with existing SPA deploy; messier, risks breaking current site. Not recommended.
  3. GitHub Pages + custom domain: works, but auth is weak (no native access control; obscurity only) — unacceptable for positions. Only if dashboard stripped of holdings.
  4. Self-host origin + Cloudflare Tunnel: full live server, more ops burden.
- Live data architecture: static shell + JSON snapshots. VM jobs (grades 16:10, EOD, price writer) publish sanitized JSON (grades, zones, prices, decisions; holdings only behind Access) to Pages/R2/KV on schedule; dashboard fetches JSON, refreshes client-side. True tick-live prices need an API (Worker + KV/R2, or tunnel to VM) — phase 2; snapshot cadence (1–5 min during market) likely enough since closes decide.
- Deploy flow: repo main → Cloudflare Pages build (dashboard/) → desk.deep-matter.com; data publish separate from code deploy so EOD commits don't rebuild site.
- Access/decisions needed from Ani: Cloudflare account access (vault login or API token scoped to zone+Pages), subdomain confirm (desk.), auth method (Access email PIN vs Google), holdings on dashboard yes/no (recommend yes, Access-gated), data refresh cadence.

## Recommended repo structure (stock system only)
```
README.md            # what this is, live rules summary, how to run
AGENTS.md            # agent operating rules for this repo
desk/                # live engine: grades, zones, rotation #72, risk transfer, pre-delivery check
dashboard/           # ts-spaces source (client/server, no node_modules, no app.db)
tests/               # experiment register + test-*/ registrations, code, results (md+json small)
specs/               # risk-transfer-spec, doctrine docs
ops/                 # cron + hook definitions (sanitized)
data/README.md       # data provenance + fetch scripts; NO bulk data in git
scripts/             # fetch/rebuild data, secret scan, commit helpers
.gitignore
```
Data policy: commit code + registrations + results + small derived JSON (grades snapshot, zones). Exclude: venvs, node_modules, EDGAR/prices bulk (fetch scripts + checksums instead), datasets >5 MB (Git LFS only if Ani approves), logs, charts (or LFS), app.db.
Private NEVER: current-holdings.json, executions ledger, eConfirms, account numbers, API keys (ThetaData), .env, chat/device ids, MEMORY/personal files. Repo visibility: currently readable publicly — recommend PRIVATE before any push; even code reveals strategy.

## Version-control workflow (simplest robust)
- Source of truth: clone of repo at ~/workspace/stock-system/ ; goal dir becomes working/output area, sync script copies desk/dashboard/tests/ops into clone. (Avoid git-init inside goal dir: 3.3 GB + runtime writes = constant dirty tree.)
- Branches: `main` = live system only. `test/NNN-name` per experiment, merged to main only on adoption. `ops/*` for cron/hook tweaks. Archive old branches under refs/archive (already pattern) after backup tag.
- Commits: conventional-ish prefixes: `live:` rule change (Ani-approved), `test-NNN:` experiment, `data:` snapshot, `ops:`, `docs:`, `fix:`. One logical change per commit.
- Tags: `live-YYYY-MM-DD-<change>` on every live-rule adoption (e.g. Rule B, #101 adoption) — rollback = checkout tag.
- Automation: nightly improvement + EOD jobs append results, then commit script: stage allowlisted paths only, secret scan (gitleaks-style grep for keys/tokens/account patterns + denylist filenames), commit `data: EOD snapshot YYYY-MM-DD`, push. Fail closed: scan hit = no commit, alert Ani.
- Pre-commit hook: secret scan + large-file block (>5 MB) + denylist (holdings/ledger/.env/*.db).
- Rollback: `git revert` for bad commit; tag checkout for live-rule rollback; dashboard redeploy from tag. Never force-push main.
- Auth: fine-grained PAT scoped to this repo only, stored Secure Vault, used transiently by commit script; or Ani runs gh auth login once.

## Migration steps (after Ani approval)
1. Make repo private (Ani, GitHub settings) — decision.
2. Backup: tag `backup/pre-replacement-2026-12-12` + archive branch of current main; export branch list.
3. Auth setup (PAT/gh login).
4. Build stock-system tree locally, secret-scan, size check (<100 MB target).
5. Replace main contents in ONE commit on top of history (no force-push; history preserved, revertible) — or orphan branch if Ani wants clean history (decision).
6. Verify: fresh clone, run pre-delivery check + grades snapshot read, dashboard builds.
7. Wire nightly/EOD commit script; first automated commit watched.
8. Deep-matter: Cloudflare Pages project for desk.deep-matter.com + Access policy + data-publish job (after Ani decisions below).

## Decisions for Ani
1. Repo private? (recommended yes, before push)
2. Replace main preserving history vs clean orphan history?
3. Delete old codex/desk branches or archive-keep?
4. Auth method: PAT via vault vs gh login?
5. Data in git: small derived only (recommended) vs LFS bulk?
6. Deep-matter (his domain): subdomain desk. ok? Cloudflare access via vault/token? Access auth email-PIN vs Google? Holdings shown behind Access? Refresh cadence?
