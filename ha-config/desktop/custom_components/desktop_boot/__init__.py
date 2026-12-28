# ------------------------------------------------------------------------------
# File: ha-config/desktop/custom_components/desktop_boot/__init__.py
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

"""Only an authenticated dashboard action can issue a Windows request."""

import time

import voluptuous as vol
from aiohttp import web
from homeassistant.components import webhook
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.typing import ConfigType

from .protocol import TTL, Queue

DOMAIN = "desktop_boot"
CONFIG_SCHEMA = vol.Schema(
    {DOMAIN: {vol.Required("key"): vol.Match(r"^[0-9a-f]{64}$"), vol.Required("enabled"): bool}},
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    key = bytes.fromhex(config[DOMAIN]["key"])
    enabled = config[DOMAIN]["enabled"]
    queue = Queue()

    def status(value: str) -> None:
        hass.states.async_set("sensor.desktop_boot_request", value)

    def expire(request: Queue) -> None:
        if request is queue:
            queue.expire()
            status(queue.status)

    async def start(call: ServiceCall) -> None:
        nonlocal queue
        if call.service == "start_windows" and not enabled:
            raise HomeAssistantError("Windows switching has not been enabled")
        if not hass.states.is_state("switch.desktop", "off"):
            raise HomeAssistantError("Desktop is online or its status is unknown")
        if queue.switching or (queue.issued and queue.windows and call.service == "start_windows"):
            raise HomeAssistantError("Windows request already pending")
        queue = Queue()
        queue.start(call.service == "start_windows", int(time.time()))
        hass.loop.call_later(TTL, expire, queue)
        status(queue.status)
        try:
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": "switch.desktop"}, blocking=True
            )
        except Exception:
            queue.issued = 0
            queue.status = "Wake failed"
            status(queue.status)
            raise

    async def claim(_hass: HomeAssistant, _id: str, request: web.Request) -> web.Response:
        previous = queue.status
        result = queue.claim(
            key,
            request.headers.get("X-Boot-Claim", ""),
            request.headers.get("X-Boot-Proof", ""),
            int(time.time()),
        )
        if previous != queue.status:
            status(queue.status)
        return web.Response(text=result)

    webhook.async_register(
        hass,
        DOMAIN,
        "Desktop boot",
        "desktop_boot_claim",
        claim,
        local_only=True,
        allowed_methods=["POST"],
    )
    for name in ("start_cachyos", "start_windows"):
        hass.services.async_register(DOMAIN, name, start, schema=vol.Schema({}))
    status("Idle" if enabled else "Windows switching disabled")
    return True
