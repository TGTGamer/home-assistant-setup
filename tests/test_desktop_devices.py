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
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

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
