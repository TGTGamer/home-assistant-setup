# ------------------------------------------------------------------------------
# File: ha-config/household/bindings.py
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

"""Build private dashboard includes from the hub registry and person data on stdin."""

import json
import sys
from pathlib import Path
from typing import Any


def generate(data: dict[str, Any], dest: Path) -> None:
    items = data["items"]
    dest.mkdir(mode=0o700, exist_ok=True)

    def save(name: str, content: object) -> None:
        (dest / (name + ".yaml")).write_text(json.dumps(content, indent=2) + "\n")

    def entities(domain: str) -> list[dict[str, Any]]:
        return [e for e in items if e["id"].startswith(domain + ".")]

    save(
        "weather",
        dict(
            type="weather-forecast",
            entity=entities("weather")[0]["id"],
            show_forecast=True,
            forecast_type="daily",
        ),
    )
    persons = data["people"]
    if len(persons) != 2:
        raise ValueError("This view needs two linked people")
    for n, person in enumerate(persons, 1):
        tracker = next(e for e in items if e["id"] == person["tracker"])
        battery = next(
            e["id"]
            for e in items
            if e["device"] == tracker["device"] and e["id"].endswith("_battery_level")
        )
        save(
            "person" + str(n),
            dict(
                type="custom:person-tracker-card",
                entity=person["id"],
                layout="compact",
                battery_sensor=battery,
                show_geocoded_location=False,
                show_distance=False,
                show_travel_time=False,
                show_watch_battery=False,
                show_device_2_battery=False,
                show_activity=False,
                show_connection=False,
                show_particles=False,
                grid_options={"columns": "full", "rows": "auto"},
            ),
        )
        save(
            "battery" + str(n),
            dict(type="history-graph", title="Phone battery", hours_to_show=24, entities=[battery]),
        )
    save(
        "presence",
        dict(
            type="history-graph",
            title="Presence (24 hours)",
            hours_to_show=24,
            entities=[p["id"] for p in persons],
            grid_options=dict(columns="full", rows="auto"),
        ),
    )
    for domain, view in (("light", "lighting"), ("climate", "climate"), ("media_player", "media")):
        groups: dict[str, list[dict[str, Any]]] = {}
        for e in entities(domain):
            room = e["area"].replace("_", " ").title() or "Other devices"
            card: dict[str, Any] = dict(type="tile", entity=e["id"])
            if domain == "climate":
                card = dict(type="thermostat", entity=e["id"])
            elif domain == "media_player":
                card = dict(type="media-control", entity=e["id"])
            groups.setdefault(room, []).append(card)
        save(
            view,
            [
                dict(
                    type="grid", cards=[dict(type="heading", heading_style="title", heading=k), *v]
                )
                for k, v in sorted(groups.items())
            ],
        )
    save(
        "health",
        dict(
            type="entities",
            title="Hub and connectivity",
            show_header_toggle=False,
            entities=[
                e["id"]
                for e in items
                if e["class"] in ("problem", "connectivity") and e["platform"] != "mobile_app"
            ],
        ),
    )


if __name__ == "__main__":
    generate(json.load(sys.stdin), Path(sys.argv[1]))
