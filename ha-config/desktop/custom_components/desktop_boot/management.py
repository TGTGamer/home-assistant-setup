# ------------------------------------------------------------------------------
# File: ha-config/desktop/custom_components/desktop_boot/management.py
# Project: home-assistant-setup
# Last modified: 2026-12-29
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

"""Desktop check-ins, command authorization, reachability and reminders."""

import logging
import time
from datetime import datetime, timedelta

import voluptuous as vol
from aiohttp import web
from homeassistant.components import persistent_notification, webhook
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.util import dt as dt_util

from .fleet import COMMANDS, METRICS, Computer

DOMAIN = "desktop_boot"
_LOGGER = logging.getLogger(__name__)


class Management:
    def __init__(self, hass: HomeAssistant, config: dict, status) -> None:
        self.hass = hass
        self.config = config
        self.status = status
        self.pcs = {"desktop": Computer(), "second_desktop": Computer()}
        self.clients = {
            "linux": ("desktop", "CachyOS"),
            "windows": ("desktop", "Windows"),
            "second": ("second_desktop", "Windows"),
        }
        self.previous = {}
        self.readings = {}

    @callback
    def reading(self, name, suffix, value, **attrs):
        key = f"{name}_{suffix}"
        if key in self.readings and self.readings[key][0] == value:
            return
        self.readings[key] = (value, attrs)
        async_dispatcher_send(self.hass, f"{DOMAIN}_{key}")

    def notify(self, name: str, text: str) -> None:
        title = self.config[name + "_label"]
        persistent_notification.async_create(self.hass, text, title, DOMAIN + "_" + name)
        if name == "desktop" and self.config.get("phone"):
            self.hass.async_create_task(self.push(title, text))

    async def push(self, title: str, text: str) -> None:
        try:
            await self.hass.services.async_call(
                "notify",
                "send_message",
                {"entity_id": self.config["phone"], "message": text, "title": title},
                blocking=True,
            )
        except HomeAssistantError:
            _LOGGER.exception("Phone push failed, see the notification centre")

    def publish(self, name: str) -> None:
        pc = self.pcs[name]
        states = self.hass.states
        now = int(time.time())
        online = pc.online(now)

        def sensor(suffix, value, **attrs):
            self.reading(name, suffix, value, **attrs)

        sensor("os", pc.os if online else None)
        sensor(
            "connection",
            "Online"
            if online
            else "Ping only"
            if states.is_state("switch." + name, "on")
            else "No response",
        )
        sensor("session", pc.session if online else None)
        streaming = {True: "Running", False: "Stopped", None: "Unknown"}
        sensor("sunshine", streaming[pc.sunshine] if online else None)
        sensor("operation", pc.result)
        sensor("wake_seconds", pc.duration, unit_of_measurement="s")
        for metric, unit in METRICS.items():
            attrs = {"unit_of_measurement": unit}
            if metric in {"cpu", "ram", "free", "gpu_temp", "gpu_power"}:
                attrs["state_class"] = "measurement"
            sensor(metric, pc.metrics.get(metric) if online else None, **attrs)
        uptime = pc.metrics.get("uptime") if online else None
        sensor(
            "uptime_hours",
            round(uptime / 3600, 2) if uptime is not None else None,
            unit_of_measurement="h",
            state_class="measurement",
        )
        for field, stamp in (
            ("last_start", pc.startup),
            ("last_seen", pc.seen),
            ("last_wake", pc.wake_time),
        ):
            sensor(
                field,
                dt_util.utc_from_timestamp(stamp) if stamp else None,
                device_class="timestamp",
            )
        async_dispatcher_send(self.hass, f"{DOMAIN}_{name}_controls")
        if self.previous.get(name) != pc.result:
            self.previous[name] = pc.result
            if pc.result.endswith(
                (" online", " failed", " unconfirmed", " cancelled", " started")
            ) or pc.result.startswith("Expected "):
                self.notify(name, pc.result)
                if name == "desktop":
                    self.status(pc.result)

    @callback
    def refresh(self, _time: datetime) -> None:
        now = dt_util.now()
        for name, pc in self.pcs.items():
            pc.tick(int(time.time()))
            self.publish(name)
            if (
                name == "desktop"
                and now.hour == 1
                and pc.reminded != now.date().isoformat()
                and pc.online(int(time.time()))
                and pc.metrics.get("uptime", 0) >= 7200
            ):
                pc.reminded = now.date().isoformat()
                self.notify(
                    name, "Your PC has been running for at least two hours and is still on."
                )

    async def poll(self, _hass: HomeAssistant, _id: str, request: web.Request) -> web.Response:
        client = request.headers.get("X-PC", "")
        if (
            client not in self.clients
            or not request.content_length
            or request.content_length > 2048
        ):
            return web.Response(status=400)
        name, os_name = self.clients[client]
        try:
            reply = self.pcs[name].receive(
                bytes.fromhex(self.config[client + "_key"]),
                os_name,
                (await request.read()).decode("ascii"),
                request.headers.get("X-Proof", ""),
                int(time.time()),
            )
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            return web.Response(status=400)
        if reply:
            self.publish(name)
        return web.Response(text=reply)

    async def control(self, call: ServiceCall) -> None:
        name = call.data["computer"]
        action = call.data["action"]
        if not call.context.user_id or (
            name == "second_desktop" and action not in ("shutdown", "restart")
        ):
            raise HomeAssistantError("Only an administrator can request a supported action")
        if action in ("windows", "cachyos") and not self.config["enabled"]:
            raise HomeAssistantError("OS switching disabled")
        try:
            self.pcs[name].request(action, int(time.time()))
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc
        self.publish(name)

    def setup(self) -> None:
        webhook.async_register(
            self.hass,
            DOMAIN,
            "Desktop check-in",
            "desktop_monitor",
            self.poll,
            local_only=True,
            allowed_methods=["POST"],
        )
        async_register_admin_service(
            self.hass,
            DOMAIN,
            "power",
            self.control,
            schema=vol.Schema(
                {
                    vol.Required("computer"): vol.In(self.pcs),
                    vol.Required("action"): vol.In(COMMANDS),
                }
            ),
        )
        async_track_time_interval(self.hass, self.refresh, timedelta(seconds=15))
        self.refresh(dt_util.now())
