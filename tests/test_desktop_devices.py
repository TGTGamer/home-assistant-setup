# ------------------------------------------------------------------------------
# File: tests/test_desktop_devices.py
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

"""Check device grouping and ID stability without a running hub."""

import asyncio
import re
import runpy
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest


def test_pc_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    directory = Path("ha-config/desktop")
    package = directory / "custom_components/desktop_boot"
    monkeypatch.syspath_prepend(str(package.parent))
    module = SimpleNamespace(DOMAIN="desktop_boot", __path__=[str(package)])
    monkeypatch.setitem(sys.modules, "desktop_boot", module)
    helpers = MagicMock()
    helpers.entity_registry.async_get.return_value.async_get.return_value.area_id = "study"
    helpers.area_registry.async_get.return_value.async_get_area.return_value.name = "Study"
    for path, stub in {
        "homeassistant": MagicMock(),
        "homeassistant.components.sensor": SimpleNamespace(SensorEntity=object),
        "homeassistant.const": MagicMock(),
        "homeassistant.components.button": SimpleNamespace(ButtonEntity=object),
        "homeassistant.exceptions": SimpleNamespace(HomeAssistantError=RuntimeError),
        "homeassistant.core": SimpleNamespace(callback=lambda f: f),
        "homeassistant.helpers": helpers,
        "homeassistant.helpers.device_registry": SimpleNamespace(DeviceInfo=SimpleNamespace),
        "homeassistant.helpers.dispatcher": MagicMock(),
    }.items():
        monkeypatch.setitem(sys.modules, path, stub)
    platform = runpy.run_module("desktop_boot.sensor")
    metrics = runpy.run_path(str(package / "fleet.py"))["METRICS"]
    assert metrics.keys() <= platform["FIELDS"].keys()
    labels = {"desktop": "First PC", "second_desktop": "Second PC"}
    readings: dict[str, tuple[None, dict[str, str]]] = {
        f"{pc}_{suffix}": (None, {})
        for pc in labels
        for suffix in platform["FIELDS"]
        if suffix != "boot_request" or pc == "desktop"
    }
    manager = SimpleNamespace(
        pcs=labels, config={k + "_label": v for k, v in labels.items()}, readings=readings
    )
    hass = SimpleNamespace(data={"desktop_boot": manager})
    entities: list[Any] = []
    asyncio.run(platform["async_setup_entry"](hass, None, entities.extend))
    ids = {item.entity_id for item in entities}
    assert len(ids) == len(entities) == 43
    dashboard = (directory / "dashboard.yaml").read_text()
    assert set(re.findall(r"sensor\.(?:second_)?desktop_\w+", dashboard)) <= ids
    for item in entities:
        device = item._attr_device_info
        assert device.suggested_area == "Study"
        key = item._attr_unique_id
        pc = "second_desktop" if key.startswith("second_") else "desktop"
        assert device.name == labels[pc] and device.identifiers == {("desktop_boot", pc)}
        assert item._attr_name.startswith(labels[pc] + " - ")
        assert hasattr(item, "_attr_entity_category") != key.endswith(
            ("_uptime_hours", "_connection")
        )

    buttons = runpy.run_module("desktop_boot.button")
    controls: list[Any] = []
    asyncio.run(buttons["async_setup_entry"](hass, None, controls.extend))
    assert len(controls) == 9
    manager.config["enabled"] = True
    computer = runpy.run_path(str(package / "fleet.py"))["Computer"]
    manager.pcs = {name: computer() for name in labels}
    hass.states = MagicMock()
    hass.states.is_state.return_value = True
    for button in controls:
        assert button._attr_name.startswith(labels[button.pc_name] + " - ")
        button.hass = hass
        assert button.available == button.action.startswith("start_")
        with pytest.raises(RuntimeError):
            button._context = None
            asyncio.run(button.async_press())
    for pc in manager.pcs.values():
        pc.seen = int(time.time())
        pc.os = "Windows"
    assert {item.action for item in controls if item.available} == {
        "shutdown",
        "restart",
        "cachyos",
    }
    manager.pcs["desktop"].os = "CachyOS"
    assert {item.action for item in controls if item.available} == {
        "shutdown",
        "restart",
        "windows",
    }
    hass.services = SimpleNamespace(async_call=AsyncMock())
    context = SimpleNamespace(user_id="operator")
    change = next(item for item in controls if item.action == "windows")
    change._context = context
    asyncio.run(change.async_press())
    hass.services.async_call.assert_awaited_once_with(
        "desktop_boot",
        "power",
        {"computer": "desktop", "action": "windows"},
        blocking=True,
        context=context,
    )
    manager.pcs["desktop"].pending = "shutdown"
    assert not any(item.available for item in controls if item.pc_name == "desktop")


def test_room_controls() -> None:
    import json

    configure = runpy.run_path("ha-config/desktop/room_controls.py")["configure"]
    page = {"add": ["sensor.desktop_ram", "light.desk"]}
    config: dict[str, Any] = {"pages": {"study": page}}
    labels = {"desktop": "First PC", "second_desktop": "Second PC"}
    configure(config, "study", labels)
    saved = json.dumps(config)
    configure(config, "study", labels)
    assert json.dumps(config) == saved
    assert "light.desk" in page["add"] and "sensor.desktop_ram" not in page["add"]
    assert not any(key.startswith("sensor.") for key in page["add"])
    for pc in labels:
        status = config["cards"][f"tpl:once:{pc}_status"]
        assert status["fields"]["entity"] == f"sensor.{pc}_connection"
        assert "visEntity" not in status and "Offline" in status["once"]["state"]
        assert f"sensor.{pc}_uptime" in status["once"]["label"]
    for key, card in config["cards"].items():
        if key.startswith("tpl:") and not key.endswith("_status"):
            action = card["once"]
            assert json.loads(action["data"])["entity_id"] == card["visEntity"]
            if "start_" not in key:
                assert action["confirm"]
                assert action["name"] in action["confirmText"]


def test_dashboard_power_targets() -> None:
    directory = Path("ha-config/desktop")
    helpers = runpy.run_path(str(directory / "room_controls.py"))
    labels = {"desktop": "First PC", "second_desktop": "Second PC"}
    strings = helpers["dashboard_labels"](labels)
    dashboard = (directory / "dashboard.yaml").read_text()
    assert set(re.findall(r"!secret (\w+_(?:button|confirm))", dashboard)) == set(strings)
    for card in dashboard.split("- type: button")[1:]:
        name = re.search(r"name: !secret (\w+_button)", card)
        if name is None:
            assert "perform_action: desktop_boot." not in card
            continue
        key = name[1].removesuffix("_button")
        pc = "second_desktop" if key.startswith("second_") else "desktop"
        action = key.removeprefix(pc + "_")
        assert labels[pc] in strings[name[1]]
        if action.startswith("start_"):
            assert f"perform_action: desktop_boot.{action}" in card
        else:
            assert f"computer: {pc}, action: {action}" in card
            assert f"text: !secret {key}_confirm" in card
            assert labels[pc] in strings[key + "_confirm"]
