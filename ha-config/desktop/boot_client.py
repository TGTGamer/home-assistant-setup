# ------------------------------------------------------------------------------
# File: ha-config/desktop/boot_client.py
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

"""Run once before interactive logins. No pending request means normal startup."""

import http.client
import secrets
import subprocess
import sys
import time
from pathlib import Path

from protocol import sign


def main() -> None:
    uptime = time.clock_gettime(time.CLOCK_BOOTTIME)
    probe = sys.argv[1:] == ["--probe"]
    if not probe and (uptime >= 90 or not Path("/run/nologin").exists()):
        return
    directory = Path("/etc/desktop-boot")
    key = bytes.fromhex((directory / "key").read_text().strip())
    boot = int(time.time() - uptime)
    message = f"claim:{boot}:{secrets.token_hex(16)}"
    if probe:
        message = f"probe:{secrets.token_hex(16)}"
    connection = http.client.HTTPConnection((directory / "host").read_text().strip(), timeout=3)
    try:
        connection.request(
            "POST",
            "/api/webhook/desktop_boot_claim",
            headers={"X-Boot-Claim": message, "X-Boot-Proof": sign(key, message)},
        )
        reply = connection.getresponse()
        if probe:
            expected = sign(key, "ready:" + message).encode()
            if reply.status != 200 or not secrets.compare_digest(reply.read(65), expected):
                raise SystemExit("Hub probe failed")
            print("Authenticated hub probe passed")
            return
        if reply.status != 200 or not secrets.compare_digest(
            reply.read(65), sign(key, "windows:" + message).encode()
        ):
            return
    except (OSError, http.client.HTTPException):
        if probe:
            raise
        return
    finally:
        connection.close()
    if time.clock_gettime(time.CLOCK_BOOTTIME) >= 90 or not Path("/run/nologin").exists():
        return
    subprocess.run(["/usr/bin/systemctl", "reboot", "--boot-loader-entry=Windows-11"], check=True)


if __name__ == "__main__":
    main()
