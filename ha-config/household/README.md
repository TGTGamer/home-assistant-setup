# Household dashboard

The existing dashboards remain available. Household provides quick links,
people, lighting, climate, media, security and maintenance. Rooms opens
HaCasa Nova. The 3D panel uses the hub's private NeonPlan data.

## Rebuild

1. Download HaCasa Nova v3.2.0 from damianeickhoff/HaCasa and put
   hacasa-nova.js in /config/www/hacasa-nova/. Download both JavaScript
   assets from djdevil/person-tracker-card v1.4.21 to
   /config/www/person-tracker/. Verify the release checksums.
2. Extract Mastershort/neonplan3d v4.3.2 into
   /config/custom_components/neonplan3d/. Add the integration after
   restarting Core. Restore the private map from a hub backup or import
   a compatible plan in the editor. The repo deliberately contains no
   building geometry, phone IDs, photos or occupant names.
3. From /config/.storage on the hub, run jq with the private person and
   device registries and the registry.jq filter. Pipe the result via SSH
   to bindings.py with a private destination directory as its argument.
   Copy the generated files to /config/household/. Never serve them under
   www or commit them. Run again after room or phone changes.
4. Install dashboard.yaml as /config/household.yaml and merge the
   configuration fragment into existing sections. Keep the desktop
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
The Security view lists configured sensors. Empty sections do not indicate
that the property is secured.
