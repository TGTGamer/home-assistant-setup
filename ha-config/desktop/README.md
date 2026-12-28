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
shown as a return to CachyOS. Windows has no startup reporter yet, so
the hub shows Windows startup unconfirmed after the two-minute window.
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
   in secrets.yaml. Set desktop_label and second_desktop_label there too.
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
