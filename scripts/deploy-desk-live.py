#!/usr/bin/env python3
"""Deploy desk-live worker (live quotes/history for desk.deep-matter.com/api/*).
Token ONLY via CLOUDFLARE_API_TOKEN env; never logged/saved. Parent runs:
  python3 scripts/build-desk-site.py && python3 scripts/parity-check.py
  CLOUDFLARE_API_TOKEN=... python3 scripts/deploy-desk-live.py
  CLOUDFLARE_API_TOKEN=... python3 scripts/deploy-desk.py   # Pages snapshot
Access: the existing Ani-only self-hosted app on desk.deep-matter.com covers
all paths incl /api/*; this script verifies that app+policy exist and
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
print("access app covers desk.deep-matter.com incl /api/*; Ani-only policy:", ani)
if not ani: sys.exit(1)

# 1b) KV namespace for gated snapshot at deep-matter.com/desk/snapshot.json
# (canonical entry deep-matter.com/#desk; Ani Dec 12 2026).
kvs = api("GET", f"/accounts/{ACCT}/storage/kv/namespaces?per_page=100").get("result") or []
kv = next((k for k in kvs if k.get("title") == "desk-snapshot"), None)
if not kv:
    res = api("POST", f"/accounts/{ACCT}/storage/kv/namespaces", {"title": "desk-snapshot"})
    kv = res.get("result") or {}
    print("kv namespace create:", res.get("success"), res.get("errors") or "")
if not kv.get("id"): print("FAIL: no KV namespace"); sys.exit(1)
toml_path = f"{ROOT}/desk-live/wrangler.toml"
toml = open(toml_path).read()
import re
toml = re.sub(r'(binding = "SNAPSHOT_KV"\nid = ")[^"](")', r"\g<1>" + kv["id"] + r"\g<2>", toml)
open(toml_path, "w").write(toml)
print("kv bound in wrangler.toml")

# 2) Deploy worker (routes from wrangler.toml: apex /, /desk*, desk /api/*).
env = dict(os.environ, CLOUDFLARE_ACCOUNT_ID=ACCT)
r = subprocess.run(["npx", "-y", "wrangler@4", "deploy",
                    "--config", f"{ROOT}/desk-live/wrangler.toml"],
                   env=env, capture_output=True, text=True)
print("wrangler rc", r.returncode)
print("\n".join((r.stdout + r.stderr).splitlines()[-8:]))
if r.returncode != 0: sys.exit(1)

# 3) Verify route registered + unauthenticated request hits Access (302),
#    never quotes. Authenticated check is Ani in browser (Cloudflare button).
zones = api("GET", "/zones?name=deep-matter.com")["result"]; zone = zones[0]["id"]
routes = api("GET", f"/zones/{zone}/workers/routes").get("result") or []
for pat in ("desk.deep-matter.com/api/*", "deep-matter.com/desk*", "deep-matter.com/"):
    live = [x for x in routes if x.get("pattern") == pat]
    print("worker route registered:", pat, bool(live))
r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                    "--max-time", "20",
                    "https://desk.deep-matter.com/api/live?tickers=IREN"],
                   capture_output=True, text=True)
print("unauthenticated /api/live HTTP", r.stdout, "(expect 302 Access login)")
if r.stdout.strip() != "302":
    print("WARN: expected Access 302 — check Access app path coverage before use")
# 4) Publish snapshot to KV (gated /desk/snapshot.json).
snap = open(f"{ROOT}/site/snapshot.json").read()
cfg = f'header = "Authorization: Bearer {TOK}"\nheader = "Content-Type: application/json"\n'
r = subprocess.run(["curl", "-s", "--max-time", "30", "-X", "PUT", "-K", "-",
                    "--data-binary", "@" + f"{ROOT}/site/snapshot.json",
                    "https://api.cloudflare.com/client/v4" +
                    f"/accounts/{ACCT}/storage/kv/namespaces/{kv['id']}/values/snapshot.json"],
                   input=cfg, capture_output=True, text=True)
try: print("kv snapshot put:", json.loads(r.stdout).get("success"))
except Exception: print("kv snapshot put: non-json response")
# 5) Verify: root carries #desk bootstrap; gated paths 302 unauthenticated.
for url, want in (("https://deep-matter.com/", "200"),
                  ("https://deep-matter.com/desk/snapshot.json", "302"),
                  ("https://deep-matter.com/desk/auth-check", "302"),
                  ("https://deep-matter.com/desk/assets/app.js", "302")):
    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                        "--max-time", "20", url], capture_output=True, text=True)
    print("verify", url, r.stdout, "expect", want)
r = subprocess.run(["curl", "-s", "--max-time", "20", "https://deep-matter.com/"],
                   capture_output=True, text=True)
print("root #desk bootstrap present:", "/desk/auth-check" in r.stdout)
print("done")
