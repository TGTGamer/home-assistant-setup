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

Install monitor.py, countdown.py, boot_client.py, protocol.py and fleet.py together under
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
after 40 seconds if not collected. Shutdown, restart and switching to Windows
on an unlocked KDE desktop each show a 60-second countdown using python-pyqt6. Keyboard or pointer
activity, Cancel, closing the dialog or a changed session aborts the action.
The monitor checks Linux input readiness without reading events. Locked
or signed-out desktops rely on the dashboard confirmation.
For a switch to Windows, SSH terminals and login-screen services do not
require local approval. The restart disconnects SSH sessions.
The monitor does not force applications closed. A restart follows the
default loader entry unless the one-time Windows action is used.

Windows setup needs a private archive containing the scripts in windows/,
remote/RemoteTools.ps1 (in the same archive directory as Setup.cmd)
and settings.json with client (windows or second), key and endpoint (the
local hub URL ending in /api/webhook/desktop_monitor). Extract privately
and double-click Setup.cmd as the intended desktop user. The scheduled task runs as SYSTEM,
stores its configuration under Program Files using machine DPAPI and a
restricted ACL. Remove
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

Extract the trusted bundle into a private folder. Run Setup.cmd and accept
elevation. Both new installs and updates use
the same launcher. This keeps settings.bin and the
scheduled task, saves Monitor.ps1.previous on change and restarts the
monitor task and Sunshine service. After elevation ends the launcher runs
RemoteTools.ps1 with -TailRemoteOnly and -EnableRemoteUnlock in the original user session. This checks
Tailscale, verifies the TailRemote publisher and adds tray startup. It skips
T3. Both PC bundles enable unattended Tailscale and check that the Remote
Unlock service starts automatically and is running, including on existing
installations. Approve Windows elevation requests and sign into Tailscale
if needed. Windows sign-in still requires valid credentials. Run the launcher again if pairing or network setup failed.
For a manual rollback, stop the task, copy the previous script over the
current one under Program Files, and start the task again.

On 64-bit Windows the monitor checks Windows session lock flags, then
rechecks the session before acting. Dashboard-confirmed shutdown, restart and return to
CachyOS (dual-boot PC only) proceed when locked or signed out. On an unlocked
session the Windows warning must time out after 60 seconds. Dismissing it,
changed last-input time or a session change cancels the action. An invalid
timeout, unknown session, disconnection or prompt failure blocks it.
A normal restart follows the firmware default, including on the dual-boot PC. Older agents report only session presence. Windows may
still block shutdown if an application needs attention.

### Streaming over Tailscale

Set desktop_moonlight_notify in hub secrets to the intended mobile app
notification action. The dashboard shortcut sends an Android notification
that opens Moonlight. Each monitor checks the local Sunshine server info
endpoint. Running means the host answers locally. Pairing and network
reachability are independent.

Use the encrypted archive specific to each PC. Include all Windows scripts
and private settings.json. An optional adapter field contains the physical
MAC without separators for a fresh install. Existing installs check the
encrypted client and key. Extract privately, run Setup.cmd, then remove the
extracted folder. Use a current WinGet and an authenticated Tailscale
connection. Streaming.ps1 installs or upgrades both streaming packages and
limits the standard Windows Sunshine program exceptions to Tailscale IPv4.
A setup failure can leave the inbound guard enabled. Correct the reported
problem and rerun Setup.cmd. Use the same setup for future host upgrades.
The local admin UI is https://localhost:47990 on each host. Create a unique
login there, then approve the PIN from a trusted Moonlight client.

On CachyOS install sunshine and moonlight-qt. In the user Sunshine config,
set capture to kms, upnp to disabled, address_family to ipv4 and
origin_web_ui_allowed to pc. Require inbound firewall blocking outside the
tailnet. Enable the sunshine user service for graphical login. The Linux
service requires a graphical session. Add each host by its Tailscale IPv4
in Moonlight and select Desktop. No router port forwarding is needed.

### Devices and room cards

On first startup the YAML integration imports a single Desktop management
entry with no credentials in its data. Each computer has a stable device
identifier and takes its initial area from the matching Wake-on-LAN switch.
Subsequent moves use the device's area in Settings. The original wake
switches belong to their own platform and retain their separate assignments.

All existing desktop sensor IDs and units are retained for history and
dashboard references. Temperature readings from computer components have
no ambient temperature device class so they cannot bias room averages.
Connection and uptime in hours stay in the main sensor section. Other measurements
are grouped under Diagnostics. The device buttons call the same guarded
services used by the desktop dashboard and pass through the user context.

Before loading dashboard.yaml, merge room_controls.dashboard_labels(labels)
into the hub secrets file. Map desktop and second_desktop to their private
display labels. Set the two wake switch display names in Settings to those
same labels, keeping their entity IDs. Buttons use the full target and action
even where mobile clients omit the device. Regenerate strings after renaming.

For a personal HaCasa layout, room_controls.configure updates a copy of
the profile settings with the area ID and private PC labels. It hides the
two wake-only switches, adds state-dependent button cards and shows connection
status with uptime while online. Confirmations on room cards protect shutdown, restart and
OS changes. Keep profile settings on the hub and back up the profile before
applying the layout. HaCasa stores these choices per user.

### Remote desktop and T3

The separate remote/ setup does not replace monitor settings, change a PIN
or require either PC's private bundle. Connect Tailscale first. Stay in
Tailscale mode and review which peers may reach the host before granting
screen control.

- On Windows x64 extract the folder and run Setup.cmd as the desktop user.
  The signed TailRemote installer adds application firewall exceptions.
  Its optional Remote Unlock helper can interact with the sign-in screen
  and elevation prompts. Only select it on a trusted network. It also
  enables Tailscale unattended mode. Existing installations keep their
  settings. T3 keeps its per-user sign-in task. Setup also registers a
  limited PreLogin boot task under the same account using S4U, with no
  password stored. Network access and encrypted credentials can be
  unavailable. Test before sign-in after a reboot. If only the local server
  starts, disable the extra task ending in -PreLogin in Task Scheduler
  and use the normal sign-in task on the next boot. The two launchers
  share a lock. Signing in does not replace an already running server.
- On Apple Silicon run Setup.command as the Mac user. Grant Screen
  Recording and Accessibility locally. T3 uses its per-user LaunchAgent.
- On CachyOS enable tailremote-host.service in the user manager for KDE
  startup. Approve screen sharing in the portal. A signed-out KDE session
  has no desktop to capture. The T3 user service can run with lingering.

For a new T3 environment, run t3 connect and sign in on the intended account.
Configure an AI provider separately. Verify service status with t3 service
status. Avoid reinstalling or restarting a service during an active turn.
