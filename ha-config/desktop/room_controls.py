# ------------------------------------------------------------------------------
# File: ha-config/desktop/room_controls.py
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

"""Generate personal HaCasa Office controls from the hub's private device names."""

import json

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


def confirmation(label: str, title: str) -> str:
    if title == "Start Windows":
        return f"Wake {label} and restart once into Windows?"
    return f"{label} - {title}? Save open work first."


def dashboard_labels(labels: dict[str, str]) -> dict[str, str]:
    """Generate private dashboard strings for the hub secrets file."""
    result = {}
    for pc, actions in ACTIONS.items():
        for suffix, (title, _) in actions.items():
            key = f"{pc}_{suffix}"
            result[key + "_button"] = f"{labels[pc]} - {title}"
            if not suffix.startswith("start_") or suffix == "start_windows":
                result[key + "_confirm"] = confirmation(labels[pc], title)
    return result


def configure(settings: dict, area: str, labels: dict[str, str]) -> None:
    """Edit only the desktop cards. Let the button state drive availability."""
    page = settings.setdefault("pages", {}).setdefault(area, {})
    cards = settings.setdefault("cards", {})
    old = {
        f"sensor.{pc}_{field}"
        for pc in ACTIONS
        for field in ("connection", "os", "cpu", "ram", "uptime_hours")
    }
    controls = []
    for pc, actions in ACTIONS.items():
        status = f"tpl:once:{pc}_status"
        connection = f"sensor.{pc}_connection"
        controls.append(status)
        cards[status] = {
            "fields": {"entity": connection},
            "once": {
                "name": labels[pc],
                "icon": "mdi:desktop-tower-monitor",
                "state": (
                    "{% set link = states('$entity') %}"
                    "{{ {'Online': '!Online', 'No response': 'Offline', "
                    "'Ping only': 'Ping only'}.get(link, 'Unknown') }}"
                ),
                "label": (
                    "{% set up = states('sensor." + pc + "_uptime') | int(-1) %}"
                    "{% if is_state('$entity', 'Online') and up >= 0 %}"
                    "Up {{ up // 3600 }}h {{ up % 3600 // 60 }}m"
                    "{% elif is_state('$entity', 'Ping only') %}Waiting for monitor"
                    "{% elif is_state('$entity', 'No response') %}No response{% endif %}"
                ),
                "tap": "more",
            },
        }
        for suffix, (title, icon) in actions.items():
            key = f"tpl:once:{pc}_{suffix}"
            button = f"button.{pc}_{suffix}"
            controls.append(key)
            confirm = suffix in {"restart", "shutdown", "cachyos", "windows", "start_windows"}
            prompt = confirmation(labels[pc], title)
            cards[key] = {
                "once": {
                    "name": labels[pc],
                    "state": title,
                    "icon": "mdi:" + icon,
                    "tap": "service",
                    "service": "button.press",
                    "data": json.dumps({"entity_id": button}),
                    "confirm": confirm,
                    "confirmText": prompt,
                },
                "visEntity": button,
                "visOp": "ne",
                "visValue": "unavailable",
            }
    for field in ("add", "order"):
        page[field] = [
            key for key in page.get(field, []) if key not in old and key not in controls
        ] + controls
    # Wake-only switches look like on/off toggles but cannot shut down a PC.
    page["hidden"] = list(
        dict.fromkeys([*page.get("hidden", []), "switch.desktop", "switch.second_desktop"])
    )
