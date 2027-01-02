# ------------------------------------------------------------------------------
# File: ha-config/household/registry.jq
# Project: home-assistant-setup
# Last modified: 2026-12-28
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
# Run privately on the hub with core.entity_registry as input.
[.data.entities[] | select(.disabled_by==null and (.entity_id|test("^(climate|light|weather|person|media_player|sensor|binary_sensor|device_tracker|lock|alarm_control_panel|input_number)\\."))) | . as $e |
  {id:.entity_id, area:(.area_id//([$d[0].data.devices[]|select(.id==$e.device_id)|.area_id][0])//""),
   platform:.platform,device:.device_id,class:(.device_class//.original_device_class//"")}] as $items |
{items:[$items[]|select((.id|test("^(climate|light|weather|person|media_player|device_tracker|lock|alarm_control_panel|input_number)\\.")) or (.platform=="hive") or (.class|IN("battery","problem","connectivity","water","plug","power","temperature","door","window","opening","motion","smoke","moisture","gas","safety")))],
 people:[.data.entities[]|select(.platform=="person")|. as $e|{id:.entity_id,tracker:([$p[0].data.items[]|select(.id==$e.unique_id)|.device_trackers[0]][0])}]}
