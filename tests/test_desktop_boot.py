# ------------------------------------------------------------------------------
# File: tests/test_desktop_boot.py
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

"""Boot intent tests without firmware access."""

import runpy
import secrets
from pathlib import Path

import pytest

protocol = runpy.run_path(str(Path("ha-config/desktop/custom_components/desktop_boot/protocol.py")))
sign = protocol["sign"]
Queue = protocol["Queue"]


@pytest.mark.parametrize(
    ("boot", "now", "valid"),
    [(99, 110, False), (100, 110, False), (101, 110, True), (110, 109, False), (110, 221, False)],
)
def test_fresh_boot_only(boot: int, now: int, valid: bool) -> None:
    key = secrets.token_bytes(32)
    queue = Queue(100)
    message = f"claim:{boot}:{secrets.token_hex(16)}"
    proof = sign(key, message)
    assert not queue.claim(key, message, "wrong", now)
    assert not Queue().claim(key, message, proof, now)
    assert queue.claim(key, message, proof, now) == (
        sign(key, "windows:" + message) if valid else ""
    )
    assert not queue.claim(key, message, proof, now)


def test_probe_never_consumes_request() -> None:
    key = secrets.token_bytes(32)
    queue = Queue(100)
    message = "probe:" + secrets.token_hex(16)
    assert queue.claim(key, message, sign(key, message), 103) == sign(key, "ready:" + message)
    assert queue.issued == 100


@pytest.mark.parametrize("mode", ["valid", "offline", "bad_reply", "late", "logged_in"])
def test_boot_client(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    from unittest.mock import MagicMock, patch

    desktop = Path("ha-config/desktop")
    monkeypatch.syspath_prepend(str(desktop / "custom_components/desktop_boot"))
    client = runpy.run_path(str(desktop / "boot_client.py"))
    key = secrets.token_bytes(32)
    connection = MagicMock()
    response = connection.getresponse.return_value
    response.status = 200

    def reply(_limit: int) -> bytes:
        headers = connection.request.call_args.kwargs["headers"]
        claim = headers["X-Boot-Claim"]
        assert headers["X-Boot-Proof"] == sign(key, claim)
        return sign(key, "windows:" + claim).encode() if mode == "valid" else b""

    response.read.side_effect = reply
    if mode == "offline":
        connection.request.side_effect = TimeoutError
    with (
        patch("time.clock_gettime", return_value=100 if mode == "late" else 10),
        patch.object(Path, "exists", return_value=mode != "logged_in"),
        patch.object(Path, "read_text", side_effect=[key.hex(), "hub"]),
        patch("http.client.HTTPConnection", return_value=connection),
        patch("subprocess.run") as run,
    ):
        client["main"]()
        if mode == "valid":
            run.assert_called_once_with(
                ["/usr/bin/systemctl", "reboot", "--boot-loader-entry=Windows-11"], check=True
            )
        else:
            run.assert_not_called()
        if mode in ("logged_in", "late"):
            connection.request.assert_not_called()
