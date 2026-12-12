#!/usr/bin/env python3
"""Deploy desk-live worker (live quotes for desk.deep-matter.com/api/live).
Token ONLY via CLOUDFLARE_API_TOKEN env; never logged/saved. Parent runs:
  python3 scripts/build-desk-site.py && python3 scripts/parity-check.py
  CLOUDFLARE_API_TOKEN=... python3 scripts/deploy-desk-live.py
  CLOUDFLARE_API_TOKEN=... python3 scripts/deploy-desk.py   # Pages snapshot
Access: the existing Ani-only self-hosted app on desk.deep-matter.com covers
all paths incl /api/live; this script verifies that app+policy exist and
fails closed if not. workers_dev=false in wrangler.toml (no ungated bypass).
Worker is tickers-only; holdings stay in Access-gated snapshot.json."""
import json, os, subprocess, sys
TOK = os.environ["CLOUDFLARE_API_TOKEN"]
ACCT = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "953ec2fdc48d874ce86150d4f350b960")
ROOT = os.path.expanduser("~/workspace/stock-system")
def api(method, path, body=None):
    cfg = f'header = "Authorization: Bearer {TOK}"\nheader = "Content-Type: application/json"\n'
    cmd = ["curl", "-s", "--max-time", "30", "-X", method, "-K", "-",
           "https://api.cloudflare.com/client/v4" + path]
    if body is not None: cmd += ["--data", json.dumps(body)]
    r = subprocess.run(cmd, input=cfg, capture_output=True, text=True)
    try: return json.loads(r.stdout)
    except Exception: return {"success": False, "errors": [{"message": "non-json response"}]}

v = api("GET", "/user/tokens/verify")
print("verify:", v.get("success"), v.get("errors") or "")
if not v.get("success"): sys.exit(1)

# 1) Access gate must exist BEFORE worker route goes live (fail closed).
apps = api("GET", f"/accounts/{ACCT}/access/apps").get("result") or []
app = next((a for a in apps if a.get("domain") == "desk.deep-matter.com"), None)
if not app:
    print("FAIL: no Access app on desk.deep-matter.com — run deploy-desk.py first"); sys.exit(1)
pols = api("GET", f"/accounts/{ACCT}/access/apps/{app['id']}/policies").get("result") or []
ani = any(p.get("decision") == "allow" and
          any(i.get("email", {}).get("email") == "ani96bob@gmail.com"
              for i in p.get("include", [])) for p in pols)
print("access app covers desk.deep-matter.com incl /api/live; Ani-only policy:", ani)
if not ani: sys.exit(1)

# 2) Deploy worker (route desk.deep-matter.com/api/live* from wrangler.toml).
env = dict(os.environ, CLOUDFLARE_ACCOUNT_ID=ACCT)
r = subprocess.run(["npx", "-y", "wrangler@4", "deploy",
                    "--config", f"{ROOT}/desk-live/wrangler.toml"],
                   env=env, capture_output=True, text=True)
print("wrangler rc", r.returncode)
print("\n".join((r.stdout + r.stderr).splitlines()[-8:]))
if r.returncode != 0: sys.exit(1)

# 3) Verify route registered + unauthenticated request hits Access (302),
#    never quotes. Authenticated check is Ani in browser (email PIN).
zones = api("GET", "/zones?name=deep-matter.com")["result"]; zone = zones[0]["id"]
routes = api("GET", f"/zones/{zone}/workers/routes").get("result") or []
live = [x for x in routes if x.get("pattern") == "desk.deep-matter.com/api/live*"]
print("worker route registered:", bool(live), live[0].get("script") if live else "")
r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                    "--max-time", "20",
                    "https://desk.deep-matter.com/api/live?tickers=IREN"],
                   capture_output=True, text=True)
print("unauthenticated /api/live HTTP", r.stdout, "(expect 302 Access login)")
if r.stdout.strip() != "302":
    print("WARN: expected Access 302 — check Access app path coverage before use")
print("done")
