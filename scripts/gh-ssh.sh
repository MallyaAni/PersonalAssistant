#!/bin/sh
# SSH wrapper: VM egress is HTTP-proxy-only, so tunnel via CONNECT proxy.
exec ssh -i /home/hatch/.ssh/id_ed25519 -o IdentitiesOnly=yes \
  -o ProxyCommand="python3 /home/hatch/workspace/stock-system/scripts/proxy_connect.py %h %p" \
  -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/home/hatch/workspace/stock-system/.gh_known_hosts "$@"
