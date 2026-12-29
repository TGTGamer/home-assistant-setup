# ------------------------------------------------------------------------------
# File: tests/test_household.py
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

"""Check the dashboard includes against a synthetic hub registry."""

import json
import runpy
from pathlib import Path

DIRECTORY = Path("ha-config/household")


def test_private_views(tmp_path: Path) -> None:
    def item(entity: str, platform: str, kind: str = "", device: str = "") -> dict[str, str]:
        return dict(id=entity, platform=platform, device=device, area="study", **{"class": kind})

    items = [
        item("weather.home", "forecast"),
        item("climate.study", "hive"),
        item("sensor.study_current_temperature", "hive", "temperature"),
        item("binary_sensor.study_state", "hive"),
        item("sensor.study_battery", "hive", "battery"),
        item("binary_sensor.hub", "hive", "connectivity"),
        item("binary_sensor.mains", "template", "plug"),
        item("binary_sensor.internet", "upnp", "connectivity"),
        item("binary_sensor.remote", "cloud", "connectivity"),
        item("sensor.ups_battery", "upsplus", "battery"),
        item("sensor.ups_supply_power", "upsplus", "power"),
        item("sensor.water_meter", "template", "water"),
    ]
    people = []
    for role in ("owner", "partner"):
        tracker = "device_tracker." + role
        people.append(dict(id="person." + role, tracker=tracker))
        items.append(item(tracker, "mobile_app", device=role))
        items.append(item(f"sensor.{role}_battery_level", "mobile_app", "battery", role))
    generate = runpy.run_path(str(DIRECTORY / "bindings.py"))["generate"]
    generate(dict(items=items, people=people), tmp_path)
    assert json.loads((tmp_path / "tile1.yaml").read_text())["type"] == "tile"
    for index, person in enumerate(people, 1):
        card = json.loads((tmp_path / f"person{index}.yaml").read_text())
        assert card["type"] == "tile"
        assert card["entity"] == person["id"]
        assert card["tap_action"]["action"] == "more-info"
        assert card["state_content"] == ["state", "last_changed"]
        graph = json.loads((tmp_path / f"battery{index}.yaml").read_text())
        assert graph["type"] == "history-graph"
    assert "target-temperature" in (tmp_path / "climate.yaml").read_text()
    assert "state_not" in (tmp_path / "energy.yaml").read_text()
    security = (tmp_path / "security.yaml").read_text()
    assert "integration_entities('simplisafe')" in security
    assert "states.alarm_control_panel" in security
