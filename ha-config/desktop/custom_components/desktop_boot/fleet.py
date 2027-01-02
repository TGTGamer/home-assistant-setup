# ------------------------------------------------------------------------------
# File: ha-config/desktop/custom_components/desktop_boot/fleet.py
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

"""Authenticated check-ins. A command belongs to one live session and one poll."""

import hashlib
import hmac
import json
import math
import re
from dataclasses import dataclass, field

FRESH = 65
METRICS = {
    "cpu": "%",
    "ram": "%",
    "disk": "%",
    "free": "GB",
    "cpu_temp": "°C",
    "gpu": "%",
    "gpu_temp": "°C",
    "gpu_power": "W",
    "rx": "kB/s",
    "tx": "kB/s",
    "uptime": "s",
}
COMMANDS = {"shutdown", "restart", "windows", "cachyos"}


def mac(key: bytes, text: str) -> str:
    return hmac.new(key, text.encode("ascii"), hashlib.sha256).hexdigest()


@dataclass
class Computer:
    os: str = ""
    boot: str = ""
    seen: int = 0
    last_stamp: int = 0
    metrics: dict[str, float] = field(default_factory=dict)
    active: bool = False
    session: str = "Unknown"
    sunshine: bool | None = None
    pending: str = ""
    deadline: int = 0
    delivered: bool = False
    result: str = "Idle"
    startup: int = 0
    wake_time: int = 0
    requested: str = ""
    duration: int | None = None
    reminded: str = ""

    def online(self, now: int) -> bool:
        return bool(self.seen and 0 <= now - self.seen < FRESH)

    def request(self, action: str, now: int) -> None:
        if self.pending or self.requested or not self.online(now) or action not in COMMANDS:
            raise ValueError("PC unavailable or busy")
        if action == self.os.lower():
            raise ValueError("Already running the requested OS")
        self.pending = action
        self.delivered = False
        self.deadline = now + 40
        self.result = f"Requested {action}"

    def wake(self, target: str, now: int) -> None:
        self.requested = target
        self.wake_time = now
        self.duration = None
        self.result = f"Waking for {target}"

    def tick(self, now: int) -> None:
        if self.requested and now - self.wake_time >= 180:
            self.result = f"{self.requested} startup unconfirmed"
            self.requested = ""
        if self.pending and now >= self.deadline:
            self.result = f"{self.pending} unconfirmed"
            self.pending = ""

    def receive(self, key: bytes, os_name: str, raw: str, proof: str, now: int) -> str:
        if (
            not raw.isascii()
            or not proof.isascii()
            or not hmac.compare_digest(mac(key, "poll:" + raw), proof)
        ):
            return ""
        data = json.loads(raw)
        stamp, nonce, boot = data["time"], data["nonce"], data["boot"]
        if (
            type(stamp) is not int
            or abs(now - stamp) > 30
            or stamp <= self.last_stamp
            or not re.fullmatch("[0-9a-f]{32}", nonce)
            or not re.fullmatch("[0-9a-f]{32}", boot)
        ):
            return ""
        values = data["metrics"]
        metrics = {
            k: round(float(v), 1)
            for k, v in values.items()
            if k in METRICS and type(v) in (int, float) and math.isfinite(v)
        }
        self.tick(now)
        changed = self.boot != boot or self.os != os_name
        if changed:
            self.startup = now - int(metrics.get("uptime", 0))
            if self.pending:
                self.result = f"{os_name} started"
                self.pending = ""
        self.os, self.boot, self.seen, self.last_stamp = os_name, boot, now, stamp
        self.active = bool(data.get("active", True))
        self.session = "Signed in" if self.active else "No session"
        if os_name == "Windows":
            label = data.get("session")
            if label in ("Unlocked", "Locked", "Signed out", "Disconnected", "Unknown"):
                self.session = label
            elif self.active:
                self.session = "Session detected"
        running = data.get("sunshine")
        self.sunshine = running if isinstance(running, bool) else None
        self.metrics = metrics
        if self.requested:
            self.duration = now - self.wake_time
            self.result = (
                f"{os_name} online"
                if os_name == self.requested
                else f"Expected {self.requested}, found {os_name}"
            )
            self.requested = ""
        action = "none"
        if self.pending and not self.delivered:
            action = self.pending
            self.delivered = True
            self.deadline = now + 120
            self.result = f"Awaiting {action} confirmation"
        elif self.pending and data.get("result") in (
            "cancelled",
            "failed",
            "accepted",
            "timed out",
            "blocked",
        ):
            outcome = data["result"]
            self.result = f"{self.pending} {outcome}"
            if outcome != "accepted" or self.pending == "shutdown":
                self.pending = ""
        return action + ":" + mac(key, f"reply:{nonce}:{action}")
