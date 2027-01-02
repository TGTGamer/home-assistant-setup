# Rooms and Overview

Rooms opens HaCasa Nova for everyday controls. Overview keeps the existing
household-home URL and focuses on weather, alerts, people and computer status.
Climate, Security and Energy each have a sidebar dashboard. Older links to
lighting, media, climate and security still work as subviews.

The owner profile uses the custom panel path `hacasa` as its frontend core
`default_panel`. The sidebar starts with Rooms, Overview and the 3D plan.
The original home, lovelace, climate, security and energy panels are hidden
only in that profile. Their URLs still work. Opening an explicit bookmark
overrides the landing page. Choose an ordinary dashboard in the profile
to reset the default, and use Edit sidebar to restore hidden entries.

## Rebuild

1. In Settings > Marketplace, download HaCasa Nova (damianeickhoff/HaCasa).
   Keep the panel path and use the Marketplace module URL in configuration.yaml.
   The People tab uses native tiles and history cards.
2. In Marketplace, download NeonPlan 3D (Mastershort/neonplan3d). Restart
   Core and add the integration only on a fresh install. Restore the private
   map from a backup or import a compatible plan in the editor. The repo
   deliberately contains no building geometry, phone IDs, photos or names.
3. From /config/.storage on the hub, run jq with the private person and
   device registries and the registry.jq filter. Pipe the result via SSH
   to bindings.py with a private destination directory as its argument.
   Copy the generated files to /config/household/. Never serve them under
   www or commit them. Run again after room or phone changes.
4. Install dashboard.yaml as /config/household.yaml and copy all three
   view-*.yaml files to /config/. Merge the configuration fragment into existing sections. Keep the desktop
   configuration and the two local display labels. Run the Core check
   before restarting. Open Rooms to choose per-user appearance and photos.

Example from this directory with the SSH destination set in HA_SSH:

```sh
umask 077
output=$(mktemp -d)
ssh "$HA_SSH" 'cd /config/.storage && jq --slurpfile d core.device_registry --slurpfile p person -f /dev/stdin core.entity_registry' <registry.jq | python3 bindings.py "$output"
tar -C "$output" -cf - . | ssh "$HA_SSH" 'mkdir -p /config/household && tar -C /config/household -xf -'
```

The two person cards use existing phone assignments. The dashboard hides
street addresses, travel times and distance. The cards do not change
location permissions. Only enable location tracking with consent.
The Security view reads alarm and sensor states at render time. Reconnect
SimpliSafe through Devices and services using the account owner's MFA.
The view is read-only and does not store credentials or alarm codes. Empty sections
do not indicate that the property is secured.


## Updates

Overview > Maintenance links to the update queue and Marketplace. Use the
queue to review each release, back up and install it. Reload the browser
after a dashboard update and restart Core when an integration requests it.
Keep automatic updates off for locally patched components. Check the UPS
compatibility note below after any UPS update.

The racing and flight cards ship with their integrations. The desktop
integration and YAML dashboards come from this repository. Supervisor
manages apps separately. Local app builds require a source update and
rebuild until they move to a compatible app repository.

## Data sources

The generator expects two linked mobile devices, Hive heating, a local
router, cloud connection status, the hub UPS, desktop reporting and the
manual water meter helper. Check the entity roles before using it elsewhere.
Water statistics start after the first positive cumulative reading. Hub
and GPU power can overlap with other metering and are never summed as a
household total.

On the hub, upsplus 1.1.2 returns an integer firmware version. Core rejects
that device registration. The local compatibility change in
`custom_components/upsplus/device.py` wraps `UPSManager().sw_version` in
`str(...)` for the device info field. Check this after integration updates.
No battery thresholds or power automations are changed by this fix.
