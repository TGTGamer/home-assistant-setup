# ------------------------------------------------------------------------------
# File: ha-config/desktop/custom_components/desktop_boot/button.py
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

"""Device controls delegate to the existing guarded boot and power services."""

import time

from homeassistant.components.button import ButtonEntity
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import DOMAIN

ACTIONS = {
    "desktop": {
        "start_cachyos": ("Start CachyOS", "linux"),
        "start_windows": ("Start Windows", "microsoft-windows"),
        "shutdown": ("Shut down", "power"),
        "restart": ("Restart", "restart"),
        "windows": ("Restart into Windows", "microsoft-windows"),
        "cachyos": ("Restart into CachyOS", "linux"),
    },
    "second_desktop": {
        "start_second": ("Start Windows", "microsoft-windows"),
        "shutdown": ("Shut down", "power"),
        "restart": ("Restart", "restart"),
    },
}


async def async_setup_entry(hass, entry, async_add_entities):
    manager = hass.data[DOMAIN]
    async_add_entities(
        DesktopButton(manager, name, action, title, icon)
        for name, actions in ACTIONS.items()
        for action, (title, icon) in actions.items()
    )


class DesktopButton(ButtonEntity):
    """Offer a fixed action only while the matching PC is ready for it."""

    _attr_has_entity_name = False

    def __init__(self, manager, name, action, title, icon):
        self.manager = manager
        self.pc_name = name
        self.action = action
        self._attr_unique_id = f"{name}_{action}"
        self.entity_id = "button." + self._attr_unique_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, name)})
        self._attr_name = f"{manager.config[name + '_label']} - {title}"
        self._attr_icon = "mdi:" + icon

    @property
    def available(self):
        pc = self.manager.pcs[self.pc_name]
        if pc.pending or pc.requested:
            return False
        if (
            self.action in ("windows", "cachyos", "start_windows")
            and not self.manager.config["enabled"]
        ):
            return False
        online = pc.online(int(time.time()))
        if self.action.startswith("start_"):
            return not online and self.hass.states.is_state("switch." + self.pc_name, "off")
        return online and (
            self.action in ("shutdown", "restart")
            or (self.action == "windows" and pc.os == "CachyOS")
            or (self.action == "cachyos" and pc.os == "Windows")
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, f"{DOMAIN}_{self.pc_name}_controls", self._refresh)
        )

    @callback
    def _refresh(self):
        self.async_write_ha_state()

    async def async_press(self):
        if not self.available or not self._context or not self._context.user_id:
            raise HomeAssistantError("Desktop control requires a user and an available action")
        start = self.action.startswith("start_")
        await self.hass.services.async_call(
            DOMAIN,
            self.action if start else "power",
            {} if start else {"computer": self.pc_name, "action": self.action},
            blocking=True,
            context=self._context,
        )
