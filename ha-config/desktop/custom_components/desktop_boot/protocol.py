# ------------------------------------------------------------------------------
# File: ha-config/desktop/custom_components/desktop_boot/protocol.py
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

"""Single-use boot intent, kept only in the hub's memory."""

import hashlib
import hmac
from dataclasses import dataclass

TTL = 120


def sign(key: bytes, message: str) -> str:
    return hmac.new(key, message.encode(), hashlib.sha256).hexdigest()


@dataclass
class Queue:
    issued: int = 0
    windows: bool = True
    status: str = "Idle"
    switching: str = ""

    def start(self, windows: bool, now: int) -> None:
        self.issued = now
        self.windows = windows
        self.switching = ""
        self.status = "Waking for Windows" if windows else "Waking CachyOS"

    def expire(self) -> None:
        if self.issued:
            self.issued = 0
            self.status = "Startup not confirmed"
        if self.switching:
            self.switching = ""
            self.status = "Windows startup unconfirmed"

    def claim(self, key: bytes, message: str, proof: str, now: int) -> str:
        if (
            not message.isascii()
            or not proof.isascii()
            or not hmac.compare_digest(sign(key, message), proof)
        ):
            return ""
        if message.startswith("probe:"):
            return sign(key, "ready:" + message)
        if self.switching and message == "failed:" + self.switching:
            self.switching = ""
            self.status = "Windows switch failed"
            return ""
        action, _, rest = message.partition(":")
        timestamp, _, nonce = rest.partition(":")
        if len(nonce) != 32 or not nonce.isascii():
            return ""
        if not timestamp.isdecimal() or len(timestamp) > 12 or action != "claim":
            return ""
        boot = int(timestamp)
        if self.switching and message != self.switching:
            if int(self.switching.split(":")[1]) < boot <= now:
                self.status = "Returned to CachyOS"
                self.switching = ""
            return ""
        if not self.issued or not self.issued < boot <= now or now - self.issued > TTL:
            return ""
        self.issued = 0
        if not self.windows:
            self.status = "CachyOS started"
            return ""
        self.switching = message
        self.status = "Switching to Windows"
        return sign(key, "windows:" + message)
