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

import contextlib
import http.client
import json
import secrets
import subprocess
import sys
import time
from pathlib import Path

from protocol import sign

ENTRY = "Windows-11"
EFI = Path("/sys/firmware/efi/efivars")
ONESHOT = EFI / "LoaderEntryOneShot-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f"


def check_target() -> None:
    entries = subprocess.run(
        ["/usr/bin/bootctl", "list", "--json=short"], check=True, capture_output=True, timeout=2
    )
    if not any(item.get("id") == ENTRY for item in json.loads(entries.stdout)):
        raise RuntimeError("Limine did not report Windows-11")
    if ONESHOT.exists() or any(EFI.glob("BootNext-*")):
        raise RuntimeError("Another one-time boot is already configured")


def switch_windows() -> None:
    check_target()
    subprocess.run(["/usr/bin/bootctl", "set-oneshot", ENTRY], check=True, timeout=2)  # noqa: S603 - fixed local target
    try:
        # efivarfs prepends four attribute bytes to the UTF-16LE entry.
        if ONESHOT.read_bytes()[4:].decode("utf-16-le").rstrip("\0") != ENTRY:
            raise RuntimeError("One-time entry verification failed")
        subprocess.run(["/usr/bin/systemctl", "--no-block", "reboot"], check=True, timeout=3)
    except Exception:
        subprocess.run(["/usr/bin/bootctl", "set-oneshot", ""], check=True, timeout=2)
        raise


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
            check_target()
            print("Authenticated hub probe and Limine target check passed")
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
    try:
        switch_windows()
    except Exception:
        failure = "failed:" + message
        with contextlib.suppress(OSError, http.client.HTTPException):
            connection.request(
                "POST",
                "/api/webhook/desktop_boot_claim",
                headers={"X-Boot-Claim": failure, "X-Boot-Proof": sign(key, failure)},
            )
            connection.getresponse().close()
            connection.close()
        raise


if __name__ == "__main__":
    main()
