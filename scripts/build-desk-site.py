#!/usr/bin/env python3
"""Build DeepMatter desk: shared DashboardApp bundle + snapshot.

No rendering or data logic lives here. The desk and the artifact
dashboard render the single shared component in
dashboard/shared/DashboardApp.tsx; dashboard/desk/build-snapshot.ts
composes snapshot.json from the same source files with the same
shared composition code as the artifact server, and
dashboard/desk/build.mjs bundles the desk entrypoint into site/.
site/ is gitignored — holdings never enter the repo. Verify with
scripts/parity-check.py before deploy; mismatch blocks publish."""
import os, subprocess, sys

ROOT = os.path.expanduser("~/workspace/stock-system")
DASH = os.path.join(ROOT, "dashboard")

# Desk bundle needs dashboard dependencies. In the artifact build
# environment they are installed; on this VM the SDK dependency tree
# is the same pinned set, so link it when node_modules is absent.
if not os.path.exists(os.path.join(DASH, "node_modules", "react", "package.json")):
    deps = "/opt/muse/assets/spaces/ts-runtime/dist/space-ts-deps/node_modules"
    if os.path.isdir(deps):
        link = os.path.join(DASH, "node_modules")
        if os.path.islink(link) or os.path.exists(link):
            subprocess.run(["rm", "-rf", link], check=True)
        os.symlink(deps, link)
    else:
        subprocess.run(["bun", "install", "--frozen-lockfile"], cwd=DASH, check=True)

for cmd in (["bun", "desk/build-snapshot.ts"], ["bun", "desk/build.mjs"]):
    result = subprocess.run(cmd, cwd=DASH)
    if result.returncode != 0:
        sys.exit(result.returncode)
