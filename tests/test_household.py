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
import shutil
import subprocess
from pathlib import Path

import pytest

DIRECTORY = Path("ha-config/household")


def test_tracker_waits_for_lovelace(tmp_path: Path) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Node required to test the frontend loader")
    shutil.copy(DIRECTORY / "people-loader.js", tmp_path)
    (tmp_path / "person-tracker-card.js").write_text(
        "if (!globalThis.ready) throw Error('Lovelace not loaded');"
        "globalThis.loaded = true; signalReady();"
    )
    subprocess.run(  # noqa: S603 - fixed script and locally resolved Node executable
        [
            node,
            "--input-type=module",
            "-e",
            """
            import assert from 'node:assert/strict';
            let register;
            const trackerReady = new Promise(resolve => globalThis.signalReady = resolve);
            globalThis.customElements = {
              get: () => undefined,
              whenDefined: name => new Promise(resolve => {
                if (name === 'ha-panel-lovelace') register = resolve;
              })
            };
            await import('./people-loader.js');
            assert.equal(globalThis.loaded, undefined);
            globalThis.ready = true;
            register();
            await trackerReady;
            assert.equal(globalThis.loaded, true);
            """,
        ],
        cwd=tmp_path,
        check=True,
        timeout=10,
    )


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
    assert json.loads((tmp_path / "person2.yaml").read_text())["entity"] == "person.partner"
    assert "target-temperature" in (tmp_path / "climate.yaml").read_text()
    assert "Presence only" in (tmp_path / "security.yaml").read_text()
    assert "state_not" in (tmp_path / "energy.yaml").read_text()
    items.append(item("binary_sensor.entry", "contact", "door"))
    generate(dict(items=items, people=people), tmp_path)
    security = (tmp_path / "security.yaml").read_text()
    assert "Presence only" not in security
    assert "binary_sensor.entry" in security
