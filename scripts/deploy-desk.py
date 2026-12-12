#!/usr/bin/env python3
"""Deploy desk.deep-matter.com. Token ONLY via CLOUDFLARE_API_TOKEN env; never logged/saved."""
import json, os, subprocess, sys, urllib.request
TOK = os.environ["CLOUDFLARE_API_TOKEN"]
def api(method, path, body=None):
    # curl honors VM proxy env; urllib does not. Token via stdin config, never argv/log.
    cfg = f'header = "Authorization: Bearer {TOK}"\nheader = "Content-Type: application/json"\n'
    cmd = ["curl", "-s", "--max-time", "30", "-X", method, "-K", "-",
           "https://api.cloudflare.com/client/v4" + path]
    if body is not None: cmd += ["--data", json.dumps(body)]
    r = subprocess.run(cmd, input=cfg, capture_output=True, text=True)
    try: return json.loads(r.stdout)
    except Exception: return {"success": False, "errors": [{"message": "non-json response"}]}
def ok(r, what):
    print(what, "success" if r.get("success") else f"FAILED {r.get('errors')}")
    return r.get("success")
v = api("GET", "/user/tokens/verify"); print("verify:", v.get("success"), v.get("errors"))
acct = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "953ec2fdc48d874ce86150d4f350b960"); print("account ok")
zones = api("GET", "/zones?name=deep-matter.com")["result"]; zone = zones[0]["id"]; print("zone ok")
proj = api("POST", f"/accounts/{acct}/pages/projects",
           {"name": "desk-deep-matter", "production_branch": "main"})
ok(proj, "pages project create (exists ok)")
env = dict(os.environ, CLOUDFLARE_ACCOUNT_ID=acct)
r = subprocess.run(["npx", "-y", "wrangler@4", "pages", "deploy",
                    os.path.expanduser("~/workspace/stock-system/site"),
                    "--project-name=desk-deep-matter", "--branch=main"],
                   env=env, capture_output=True, text=True)
print("wrangler rc", r.returncode); print("\n".join((r.stdout + r.stderr).splitlines()[-8:]))
dom = api("POST", f"/accounts/{acct}/pages/projects/desk-deep-matter/domains",
          {"name": "desk.deep-matter.com"})
ok(dom, "custom domain attach (exists ok)")
dns = api("POST", f"/zones/{zone}/dns_records",
          {"type": "CNAME", "name": "desk", "content": "desk-deep-matter.pages.dev",
           "proxied": True, "ttl": 1})
ok(dns, "dns CNAME desk (exists ok)")
# Access app + policy (email PIN is default IdP when no IdP configured)
apps = api("GET", f"/accounts/{acct}/access/apps")["result"] or []
app = next((a for a in apps if a.get("domain") == "desk.deep-matter.com"), None)
if not app:
    res = api("POST", f"/accounts/{acct}/access/apps",
              {"name": "DeepMatter Desk", "domain": "desk.deep-matter.com", "type": "self_hosted",
               "session_duration": "24h", "auto_redirect_to_identity": False})
    ok(res, "access app create"); app = res.get("result") or {}
if app.get("id"):
    pols = api("GET", f"/accounts/{acct}/access/apps/{app['id']}/policies")["result"] or []
    if not pols:
        res = api("POST", f"/accounts/{acct}/access/apps/{app['id']}/policies",
                  {"name": "Ani only", "decision": "allow", "precedence": 1,
                   "include": [{"email": {"email": "ani96bob@gmail.com"}}]})
        ok(res, "access policy create")
    else: print("access policy exists")
print("done")
