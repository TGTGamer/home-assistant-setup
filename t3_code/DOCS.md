# T3 Code on Home Assistant OS

This app runs a private T3 Code server and the Codex CLI on a 64-bit ARM
hub. It is a separate coding workspace. It cannot directly edit Home
Assistant configuration. Use a small project and keep heavy builds off
the hub.

## Access

1. Connect the hub's Tailscale app in kernel networking mode. The app waits
   for tailscale0. It checks the local T3 authentication endpoint before
   forwarding TCP port 3773 on that interface to the loopback server.
   The hub rewrites the destination address. The forwarder pins its socket
   to tailscale0 before binding and requires tailnet IPv4 sources. The HTTP
   connection travels inside the encrypted Tailscale tunnel.
   Keep access restricted to trusted clients in the tailnet policy.
2. Enable Start on boot and Watchdog in the app. Start the app and look for
   "T3 listening". No router port forwarding, Funnel or LAN port is needed.
3. On a trusted Linux client with T3, Tailscale and Python installed,
   replace HUB with the administrative SSH alias. Run these from the
   repository. For a repository store installation, pass the installed
   app slug as the final argument. The default is the local app.

   ```sh
   scripts/t3-hub.sh link HUB
   scripts/t3-hub.sh open HUB
   ```

   The first command links the agent environments. The second opens a
   browser on a Wayland desktop and places a fresh pairing code on the
   clipboard using wl-copy's sensitive hint. Paste it into T3 promptly
   and clear the clipboard. Do not share it. The commands check the hub's
   MagicDNS name against its Tailscale address before using the code.

   Each read requests a single-use pairing credential valid for two minutes.
   Never log or share the output of the first command. The link grants the
   client broad T3 access. Review clients under Sharing & access. Revoke
   unused clients there.
4. Select the hub environment. Use Settings > Providers to authenticate Codex
   on the hub with your own account before submitting work. A desktop
   provider sign-in does not transfer. No credentials belong in app options.

## Isolation and recovery

The container shares the network namespace to find the VPN interface. It
can reach local network services. Run trusted work only. It has no Docker
socket, Home Assistant API grant, Supervisor API grant or home configuration
mount. The app drops to an unprivileged account and clears its environment
before running T3. The private app config folder holds only the pairing
pipe. The home directory under /data/home contains workspace files, T3
sessions and provider credentials. Protect and encrypt backups accordingly.

The wrapper restricts the worker to one logical CPU at low priority and
checks aggregate resident memory every few seconds. Above 1.5 GiB it
recycles the server, interrupting work. This is a soft threshold and shared
pages can be counted twice. The wrapper restarts an exited server, and
waits for the VPN if its address changes or disappears. A changed address
can require relinking. Start on boot restores the server after a hub restart.

To roll back, stop the app and disable Start on boot. Revoke any client and
provider access before removing the app. Uninstalling can delete the workspace.
