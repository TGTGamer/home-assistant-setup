#!/usr/bin/env bash
# ------------------------------------------------------------------------------
# File: scripts/t3-hub.sh
# Project: home-assistant-setup
# Last modified: 2026-12-30
#
# Copyright 2026 TGTGamer - All Rights Reserved
#
# Licensed under the Fair Core License, Version 1.0, MIT Future License
# (FCL-1.0-MIT); you may not use this file except in compliance with the
# License in the LICENSE file at the root of this repository. Each version
# becomes available under the MIT license on the second anniversary of the
# date it is made available.
#
# You must not move, change, disable, or circumvent any license key
# functionality in this software, or modify it to remove protected
# functionality.
#
# Contributions are made under the TGTGamer Cooperation Commitment in
# CONTRIBUTING.md, and everyone taking part follows CODE_OF_CONDUCT.md.
#
# DELETING THIS NOTICE AUTOMATICALLY VOIDS YOUR LICENSE
# ------------------------------------------------------------------------------

set -euo pipefail
set +x

# Run locally as the desktop user. Never print a pairing credential.
action=${1:-}
hub=${2:-}
slug=${3:-local_t3_code}
if [[ -z "$hub" || "$hub" == -* || ! "$slug" =~ ^[a-z0-9_]+$ || ! "$action" =~ ^(link|open)$ ]]; then
    echo "Usage: $0 link|open SSH_HOST [APP_SLUG]" >&2
    exit 2
fi
if [[ $action == open ]]; then
    : "${WAYLAND_DISPLAY:?Run this in a Wayland desktop session}"
    command -v wl-copy >/dev/null
    command -v xdg-open >/dev/null
else
    command -v t3 >/dev/null
fi
read -r address credential < <(ssh -T "$hub" "timeout 45 cat /app_configs/$slug/pair.fifo")
[[ $address =~ ^http://(100\.[0-9.]+):3773$ && -n $credential ]] || exit 1
ip=${BASH_REMATCH[1]}
# T3 recognises MagicDNS names. A shared address alone does not prove VPN membership.
dns=$(tailscale status --json | python3 -c '
import json, sys
names = [peer["DNSName"].rstrip(".") for peer in json.load(sys.stdin)["Peer"].values()
         if sys.argv[1] in peer["TailscaleIPs"] and peer["Online"]]
if len(names) != 1 or not names[0].endswith(".ts.net"):
    sys.exit("Connect to the same tailnet as the hub.")
print(names[0])
' "$ip")
[[ $(getent ahostsv4 "$dns" | awk 'NR==1{print $1}') == "$ip" ]] || {
    echo "MagicDNS does not resolve to the hub." >&2
    exit 1
}
url="http://$dns:3773"
if [[ "$action" == link ]]; then
    printf '%s %s\n' "$url" "$credential" | t3 environment link --from - --access approval-required
else
    printf '%s' "$credential" | wl-copy --sensitive
    unset credential
    echo 'Paste the pairing code into T3 within two minutes. Then open Settings > Providers.'
    xdg-open "$url/pair"
fi
