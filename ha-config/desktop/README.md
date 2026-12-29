# Desktop power

Open Desktop on the hub over the LAN or the private tailnet. Start from full
shutdown. Wake from sleep or hibernation resumes the existing OS.

- Start CachyOS clears the pending Windows request and sends a magic packet.
- Start Windows queues one request for 120 seconds and sends a magic packet.
  During early startup CachyOS checks with the hub. A valid response selects
  the existing Windows-11 entry for one restart. The default remains CachyOS.

The hub requires a negative ping check. A missing ping alone does not prove
shutdown. The client requires a fresh boot after the request, the pre-login
marker and less than 90 seconds of uptime. It authenticates both messages
with HMAC and a fresh nonce. It cannot run on demand via systemctl start.
A missing hub, invalid response or hub restart leaves normal boot in place.
CachyOS started means the pre-login service checked in. Switching to Windows
means the hub answered the request. The client uses bootctl set-oneshot,
checks the EFI variable, then requests a normal restart. A local failure
is reported to the hub. A new CachyOS boot during the request window is
shown as a return to CachyOS. Without the Windows reporter,
the hub reports an unconfirmed startup after the request window.
Ping by itself cannot identify an OS. An interrupted wake may leave an intent
pending until expiry. Wait two minutes before a manual start in that case.

## Rebuild

1. On the desktop install boot_client.py and the component's protocol.py
   under /etc/desktop-boot with root-only access. Put the hub's reserved
   LAN address in host and a fresh random 32-byte hex key in key there.
   Deliver the same key privately as desktop_boot_key in the hub's
   secrets.yaml. Never commit the key or LAN details.
2. Install desktop-boot.service under /etc/systemd/system and enable it
   without starting it. Check the Limine entry name with bootctl list.
3. Copy custom_components/desktop_boot under /config/custom_components.
   Set desktop_mac, desktop_host, desktop_broadcast, second_desktop_mac and second_desktop_host
   in secrets.yaml. Set desktop_label and second_desktop_label there too. See Live management for the reporter settings.
   These labels appear on the dashboard and in its history graph.
   Merge configuration.yaml with the hub configuration and install
   dashboard.yaml as /config/desktop-dashboard.yaml. Check the configuration
   before restarting Core.
4. Run the installed boot_client.py with --probe as root. This verifies
   authentication without claiming a request or restarting the desktop.
5. Start Windows in the second section sends a magic packet to the second wired MAC.
   This assumes Windows is the default OS. The host setting is only for ping.
   Use the reserved address. A different lease or blocked ICMP will show
   no response even when the PC is running. Wake still uses the MAC.
6. Ping history shows the last 24 hours for both machines. The
   Ping history button opens the second PC in History. Select a date range
   within the recorder retention period. On means a ping reply and off means
   no reply.

To disable automatic switching, disable desktop-boot.service on the desktop
and set enabled to false in desktop_boot on the hub, then restart Core.
The standard wake switch remains available.

## Live management

Install monitor.py, boot_client.py, protocol.py and fleet.py together under
/etc/desktop-boot. Give the reporter the wired interface name in interface
and the desktop_monitor_linux key in monitor.key. Keep this directory
root-only. Enable desktop-monitor.service after the hub is ready. The
reporter makes outbound, signed local requests every 15 seconds. Telemetry
is authenticated but visible on the LAN. Choose independent random 32-byte
hex keys for desktop_monitor_linux, desktop_monitor_windows and
desktop_monitor_second. Keep all keys in the hub secrets file. Set
desktop_monitor_phone to a Companion App notify entity.

The monitor advertises the OS only for 65 seconds after a signed report.
A ping reply alone cannot enable management. Administrator actions expire
after 40 seconds if not collected. An active KDE session must accept the
local dialog. Locked or idle KDE sessions rely on the dashboard confirmation.
The monitor does not force applications closed. A restart follows the
default loader entry unless the one-time Windows action is used.

Windows setup needs a private archive containing the scripts in windows/
and settings.json with client (windows or second), key and endpoint (the
local hub URL ending in /api/webhook/desktop_monitor). Extract privately
and run Setup.cmd as administrator. The scheduled task runs as SYSTEM,
stores its configuration under Program Files using machine DPAPI and a
restricted ACL and asks interactive desktop users for approval. Remove
the extracted installer after use. To uninstall, stop and unregister
the Home Desktop Monitor task and remove its Program Files directory.
Never commit archives, settings, addresses or private keys.

The primary PC sends wake outcomes and a 01:00 local reminder to the chosen
phone if it has been running for at least two hours. The notification centre
also records results. Wake confirmation means a signed report from the
requested OS. It does not imply a user has logged in. Check the diagnostics
subviews for recent operations, check-in timestamps, temperatures and system
disk space. Unsupported metrics are unavailable. Recorder history persists
across Core restarts while outstanding requests are intentionally discarded.

### Updating existing Windows monitors

Extract the trusted update into a private folder. Run Update.ps1 there
as administrator alongside Monitor.ps1. This keeps settings.bin and the
scheduled task, saves Monitor.ps1.previous, and restarts only the task.
For a manual rollback, stop the task, copy the previous script over the
current one under Program Files, and start the task again.

On 64-bit Windows the monitor checks Windows session lock flags, then
rechecks the session before acting. Dashboard-confirmed shutdown is
allowed at the lock screen or when signed out. Locked sessions block
restart. An unlocked user must approve within 40 seconds. No response
cancels the request. Disconnected, ambiguous or unknown sessions block
power actions. Older agents report only session presence. Windows may
still block shutdown if an application needs attention.
