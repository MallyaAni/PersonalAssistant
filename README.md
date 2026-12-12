# Stock System
Private trading research/decision system. Closes decide; zones with provenance; grades; #72 rotation; risk transfer; delta risk analyst (Test #102).
## Layout
- desk/ live engine code + docs
- dashboard/ dashboard source (no db/node_modules) — deploy target desk.deep-matter.com (Cloudflare Pages + Access)
- tests/ experiment registrations, code, results
- specs/ doctrine/specs
- ops/ cron + hook definitions (sanitized)
- data/ provenance only; bulk data fetched, never committed
- scripts/ secret scan + helpers
## Rules
main = live only. test/NNN-* branches per experiment, merge on adoption. Tag live-YYYY-MM-DD-<change> on live-rule changes. Never commit holdings, executions, keys, .env, *.db. Secret scan fail-closed before commit/push.
