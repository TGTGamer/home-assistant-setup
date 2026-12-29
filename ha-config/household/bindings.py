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
            "tile" + str(n),
            dict(
                type="tile",
                entity=person["id"],
                show_entity_picture=True,
                state_content=["state", "last_changed"],
                tap_action=dict(action="navigate", navigation_path="/household-home/people"),
            ),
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
    for domain, view in (("light", "lighting"), ("media_player", "media")):
        groups: dict[str, list[dict[str, Any]]] = {}
        for e in entities(domain):
            room = e["area"].replace("_", " ").title() or "Other devices"
            card: dict[str, Any] = dict(type="tile", entity=e["id"])
            if domain == "media_player":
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

    def section(title: str, icon: str, *cards: dict[str, Any]) -> dict[str, Any]:
        return dict(
            type="grid",
            cards=[
                dict(type="heading", heading=title, heading_style="title", icon="mdi:" + icon),
                *cards,
            ],
        )

    def tile(entity: str, name: str, **kwargs: Any) -> dict[str, Any]:
        return dict(type="tile", entity=entity, name=name, **kwargs)

    def graph(title: str, series: list[dict[str, str]], hours: int = 24) -> dict[str, Any]:
        return dict(
            type="history-graph",
            title=title,
            entities=series,
            hours_to_show=hours,
            grid_options=dict(columns="full", rows="auto"),
        )

    def row(entity: str, name: str) -> dict[str, str]:
        return dict(entity=entity, name=name)

    def find(platform: str, kind: str) -> str:
        return next(e["id"] for e in items if e["platform"] == platform and e["class"] == kind)

    def note(content: str) -> dict[str, Any]:
        return dict(type="markdown", content=content)

    zones = sorted(entities("climate"), key=lambda e: e["area"])
    temps = []
    demand = []
    controls = []
    ids = {e["id"] for e in items}
    for z in zones:
        room = (
            z["area"].replace("_", " ").title() or z["id"].split(".")[1].replace("_", " ").title()
        )
        base = z["id"].split(".")[1]
        temp = f"sensor.{base}_current_temperature"
        if temp in ids:
            temps.append(row(temp, room))
        state = f"binary_sensor.{base}_state"
        if state in ids:
            demand.append(row(state, room))
        controls.append(
            tile(
                z["id"],
                room,
                state_content=["current_temperature", "temperature", "hvac_action"],
                features=[{"type": "target-temperature"}],
                grid_options=dict(columns="full", rows="auto"),
            )
        )
    save(
        "climate",
        [
            section("Heating zones", "thermostat", *controls),
            section(
                "Last 24 hours",
                "chart-line",
                tile(find("hive", "connectivity"), "Heating hub"),
                *([graph("Room temperatures", temps)] if temps else []),
                *([graph("Heating activity", demand)] if demand else []),
                dict(
                    type="entities",
                    title="Thermostat batteries",
                    show_header_toggle=False,
                    entities=[
                        row(e["id"], e["area"].replace("_", " ").title())
                        for e in items
                        if e["platform"] == "hive" and e["class"] == "battery"
                    ],
                ),
            ),
        ],
    )
    mains = find("template", "plug")
    internet = find("upnp", "connectivity")
    cloud = find("cloud", "connectivity")
    power = "sensor.ups_supply_power"
    battery_id = find("upsplus", "battery")
    presence = [
        dict(
            type="tile",
            entity=p["id"],
            show_entity_picture=True,
            state_content=["state", "last_changed"],
        )
        for p in persons
    ]
    physical = [
        e["id"]
        for e in items
        if e["id"].startswith(("lock.", "alarm_control_panel."))
        or (
            e["id"].startswith("binary_sensor.")
            and e["class"]
            in ("door", "window", "motion", "opening", "smoke", "gas", "safety", "moisture")
        )
    ]
    coverage = (
        dict(type="entities", title="Entry and safety", entities=physical, show_header_toggle=False)
        if physical
        else note(
            "**Presence only**\n\nNo door, motion, lock or alarm sensors are linked. "
            "Phone presence cannot confirm the house is secure."
        )
    )
    save(
        "security",
        [
            section(
                "Who’s home",
                "account-group-outline",
                *presence,
                graph("Presence over 24 hours", [dict(entity=p["id"]) for p in persons]),
                coverage,
            ),
            section(
                "Monitoring availability",
                "shield-check-outline",
                tile(internet, "Internet"),
                tile(cloud, "Cloud access"),
                tile(mains, "Mains supply"),
                tile(battery_id, "Backup battery"),
                graph(
                    "Connection history",
                    [row(internet, "Internet"), row(cloud, "Cloud"), row(mains, "Mains")],
                    48,
                ),
                dict(
                    type="logbook",
                    title="Arrivals and departures",
                    hours_to_show=24,
                    entities=[p["id"] for p in persons],
                ),
            ),
        ],
    )
    gpu = "sensor.desktop_gpu_power"
    meter = find("template", "water")
    save(
        "energy",
        [
            section(
                "Measured power",
                "lightning-bolt-outline",
                tile(power, "Hub supply"),
                tile(gpu, "Desktop GPU"),
                graph(
                    "Power draw over 24 hours", [row(power, "Hub supply"), row(gpu, "Desktop GPU")]
                ),
                note(
                    "These readings cover the hub and graphics card only. "
                    "Whole-home electricity and gas meters are not connected."
                ),
                graph("Backup battery", [row(battery_id, "Charge")]),
            ),
            section(
                "Backup power",
                "battery-charging-outline",
                tile(mains, "Mains supply"),
                tile(battery_id, "UPS charge"),
                graph("Mains availability", [row(mains, "Mains")], 48),
                dict(
                    type="heading", heading="Water", heading_style="title", icon="mdi:water-outline"
                ),
                note(
                    "{% if has_value('"
                    + meter
                    + "') %}**Meter reading** · {{ states('"
                    + meter
                    + "') }} m³{% else %}Enter the first cumulative reading in m³ "
                    "to begin tracking water use.{% endif %}"
                ),
                tile(
                    "input_number.water_meter_reading",
                    "Record meter reading",
                    grid_options=dict(columns="full", rows="auto"),
                ),
                dict(
                    type="conditional",
                    conditions=[
                        dict(condition="state", entity=meter, state_not=["unavailable", "unknown"])
                    ],
                    card=dict(
                        type="statistics-graph",
                        entities=[meter],
                        days_to_show=14,
                        period="day",
                        stat_types=["change"],
                        chart_type="bar",
                        title="Daily water use",
                    ),
                ),
                dict(
                    type="button",
                    name="Meter history",
                    icon="mdi:chart-bar",
                    icon_height="24px",
                    tap_action=dict(action="navigate", navigation_path="/energy"),
                ),
            ),
        ],
    )
    save(
        "summary",
        dict(
            type="entities",
            show_header_toggle=False,
            entities=[
                dict(
                    **row(entity, name),
                    icon="mdi:" + icon,
                    tap_action=dict(
                        action="navigate", navigation_path="/home-" + view + "/overview"
                    ),
                )
                for entity, name, icon, view in [
                    (find("hive", "connectivity"), "Heating hub", "thermostat", "climate"),
                    (internet, "Internet", "wan", "security"),
                    (power, "Hub supply", "lightning-bolt-outline", "energy"),
                ]
            ],
        ),
    )


if __name__ == "__main__":
    generate(json.load(sys.stdin), Path(sys.argv[1]))
