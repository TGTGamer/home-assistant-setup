# ------------------------------------------------------------------------------
# File: ha-config/desktop/custom_components/desktop_boot/sensor.py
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

"""Native push sensors retain the original dashboard and recorder IDs."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import DOMAIN

FIELDS = {
    "connection": ("Connection", "lan-connect"),
    "os": ("Operating system", "desktop-tower-monitor"),
    "session": ("Session", "account-lock"),
    "sunshine": ("Sunshine host", "monitor-share"),
    "operation": ("Last operation", "history"),
    "boot_request": ("Boot request", "power-settings"),
    "wake_seconds": ("Wake to check-in", "timer-outline"),
    "cpu": ("CPU usage", "cpu-64-bit"),
    "ram": ("RAM usage", "memory"),
    "disk": ("Disk usage", "harddisk"),
    "free": ("Free space", "harddisk"),
    "cpu_temp": ("CPU temperature", "thermometer"),
    "gpu": ("GPU usage", "expansion-card"),
    "gpu_temp": ("GPU temperature", "thermometer"),
    "gpu_power": ("GPU power", "flash"),
    "rx": ("Download", "download"),
    "tx": ("Upload", "upload"),
    "uptime": ("Uptime in seconds", "timer-outline"),
    "uptime_hours": ("Uptime in hours", "clock-outline"),
    "last_start": ("Last startup", "power"),
    "last_seen": ("Last report", "clock-check-outline"),
    "last_wake": ("Last wake request", "alarm"),
}


async def async_setup_entry(hass, entry, async_add_entities):
    manager = hass.data[DOMAIN]
    entities = []
    for name in manager.pcs:
        # Follow the existing Wake-on-LAN area only on initial device creation.
        switch = er.async_get(hass).async_get("switch." + name)
        area = (
            ar.async_get(hass).async_get_area(switch.area_id) if switch and switch.area_id else None
        )
        device = DeviceInfo(
            identifiers={(DOMAIN, name)},
            name=manager.config[name + "_label"],
            model="Desktop PC",
            suggested_area=area.name if area else None,
        )
        for suffix, (title, icon) in FIELDS.items():
            key = f"{name}_{suffix}"
            if key in manager.readings:
                label = manager.config[name + "_label"]
                entities.append(DesktopSensor(manager, device, key, f"{label} - {title}", icon))
    async_add_entities(entities)


class DesktopSensor(SensorEntity):
    """Expose a signed reading through the standard HA entity lifecycle."""

    _attr_should_poll = False
    _attr_has_entity_name = False

    def __init__(self, manager, device, key, title, icon):
        self.manager = manager
        self.entity_id = "sensor." + key
        self._attr_unique_id = key
        self._attr_device_info = device
        self._attr_name = title
        if not key.endswith(("_uptime_hours", "_connection")):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_icon = "mdi:" + icon
        attrs = manager.readings[key][1]
        self._attr_native_unit_of_measurement = attrs.get("unit_of_measurement")
        self._attr_state_class = attrs.get("state_class")
        self._attr_device_class = attrs.get("device_class")

    @property
    def native_value(self):
        return self.manager.readings[self.unique_id][0]

    @property
    def available(self):
        return self.native_value is not None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, f"{DOMAIN}_{self.unique_id}", self._update_reading)
        )

    @callback
    def _update_reading(self):
        self.async_write_ha_state()
