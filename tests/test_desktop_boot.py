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


@pytest.mark.parametrize(
    "mode", ["valid", "offline", "bad_reply", "late", "logged_in", "rejected", "bad_efi", "missing"]
)
def test_boot_client(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    from unittest.mock import MagicMock, call, patch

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
        return (
            sign(key, "windows:" + claim).encode()
            if mode in ("valid", "rejected", "bad_efi", "missing")
            else b""
        )

    response.read.side_effect = reply
    if mode == "offline":
        connection.request.side_effect = TimeoutError
    with (
        patch("time.clock_gettime", return_value=100 if mode == "late" else 10),
        patch.object(Path, "exists", lambda p: str(p) == "/run/nologin" and mode != "logged_in"),
        patch.object(Path, "glob", return_value=[]),
        patch.object(
            Path,
            "read_bytes",
            return_value=b"attr"
            + ("wrong" if mode == "bad_efi" else "Windows-11").encode("utf-16-le"),
        ),
        patch.object(Path, "read_text", side_effect=[key.hex(), "hub"]),
        patch("http.client.HTTPConnection", return_value=connection),
        patch("subprocess.run") as run,
    ):
        run.return_value.stdout = b"[]" if mode == "missing" else b'[{"id":"Windows-11"}]'
        reboot = call(["/usr/bin/systemctl", "--no-block", "reboot"], check=True, timeout=3)
        clear = call(["/usr/bin/bootctl", "set-oneshot", ""], check=True, timeout=2)
        if mode in ("rejected", "bad_efi", "missing"):
            if mode == "rejected":
                run.side_effect = [run.return_value, None, RuntimeError("rejected"), None]
            with pytest.raises(RuntimeError):
                client["main"]()
            assert (clear in run.call_args_list) == (mode != "missing")
            assert (reboot in run.call_args_list) == (mode == "rejected")
            headers = connection.request.call_args.kwargs["headers"]
            assert headers["X-Boot-Claim"].startswith("failed:claim:")
            assert headers["X-Boot-Proof"] == sign(key, headers["X-Boot-Claim"])
            return
        client["main"]()
        if mode == "valid":
            assert run.call_args_list[1:] == [
                call(["/usr/bin/bootctl", "set-oneshot", "Windows-11"], check=True, timeout=2),
                reboot,
            ]
        else:
            run.assert_not_called()
        if mode in ("logged_in", "late"):
            connection.request.assert_not_called()


def test_cachyos_ack_and_timeout() -> None:
    key = secrets.token_bytes(32)
    queue = Queue()
    queue.start(False, 100)
    message = "claim:105:" + secrets.token_hex(16)
    assert not queue.claim(key, message, "wrong", 110)
    assert queue.status == "Waking CachyOS"
    assert not queue.claim(key, message, sign(key, message), 110)
    assert queue.status == "CachyOS started"
    assert not queue.issued
    queue.start(False, 200)
    queue.expire()
    assert queue.status == "Startup not confirmed"


def test_windows_failure_bound_to_claim() -> None:
    key = secrets.token_bytes(32)
    queue = Queue()
    queue.start(True, 100)
    message = "claim:105:" + secrets.token_hex(16)
    assert queue.claim(key, message, sign(key, message), 110)
    assert queue.status == "Switching to Windows"
    failure = "failed:" + message
    assert not queue.claim(key, failure, "wrong", 111)
    assert not queue.claim(key, message, sign(key, message), 111)
    assert queue.status == "Switching to Windows"
    queue.claim(key, failure, sign(key, failure), 112)
    assert queue.status == "Windows switch failed"
    queue.start(True, 120)
    queue.claim(key, failure, sign(key, failure), 121)
    assert queue.status == "Waking for Windows"


def test_windows_timeout_and_return_to_linux() -> None:
    key = secrets.token_bytes(32)
    first = "claim:105:" + secrets.token_hex(16)
    second = "claim:140:" + secrets.token_hex(16)
    for returned in (True, False):
        queue = Queue(100)
        assert queue.claim(key, first, sign(key, first), 110)
        if returned:
            assert not queue.claim(key, second, sign(key, second), 145)
        queue.expire()
        assert queue.status == (
            "Returned to CachyOS" if returned else "Windows startup unconfirmed"
        )
        assert not queue.switching
        assert not queue.claim(key, first, sign(key, first), 230)
