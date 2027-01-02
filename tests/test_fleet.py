# ------------------------------------------------------------------------------
# File: tests/test_fleet.py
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

"""Test the full signed poll, offline, cancellation and expiry paths."""

import json
import runpy
import secrets
from pathlib import Path

import pytest

fleet = runpy.run_path(str(Path("ha-config/desktop/custom_components/desktop_boot/fleet.py")))
Computer = fleet["Computer"]
mac = fleet["mac"]


def test_signed_poll_and_command() -> None:
    key = secrets.token_bytes(32)
    pc = Computer()
    boot = secrets.token_hex(16)

    def poll(now: int, result: str = "") -> str:
        nonce = secrets.token_hex(16)
        raw = json.dumps(
            dict(nonce=nonce, time=now, boot=boot, result=result, metrics={"cpu": 22, "uptime": 5})
        )
        proof = mac(key, "poll:" + raw)
        assert pc.receive(key, "Windows", raw, "bad", now) == ""
        response = pc.receive(key, "Windows", raw, proof, now)
        assert not pc.receive(key, "Windows", raw, proof, now)
        command, signature = response.split(":")
        assert signature == mac(key, f"reply:{nonce}:{command}")
        return str(command)

    pc.wake("Windows", 100)
    assert poll(120) == "none"
    assert pc.duration == 20 and pc.result == "Windows online"
    pc.request("restart", 121)
    with pytest.raises(ValueError):
        pc.request("shutdown", 122)
    assert poll(135) == "restart"
    assert poll(150) == "none"
    assert poll(165, "cancelled") == "none"
    assert pc.result == "restart cancelled"
    pc.request("shutdown", 166)
    assert poll(220) == "none"
    assert pc.result == "shutdown unconfirmed"
    assert not pc.online(300)
    with pytest.raises(ValueError):
        pc.request("restart", 300)
    assert poll(310) == "none"
    pc.request("shutdown", 311)
    boot = secrets.token_hex(16)
    assert poll(325) == "none"


def test_unconfirmed_wake() -> None:
    pc = Computer()
    pc.wake("Windows", 100)
    pc.tick(281)
    assert pc.result == "Windows startup unconfirmed"
    assert not pc.requested


@pytest.mark.parametrize(("answer", "expected"), [(0, True), (1, False)])
def test_local_confirmation(monkeypatch: pytest.MonkeyPatch, answer: int, expected: bool) -> None:
    from unittest.mock import patch

    folder = Path("ha-config/desktop")
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.syspath_prepend(str(folder / "custom_components/desktop_boot"))
    monitor = runpy.run_path(str(folder / "monitor.py"))
    with (
        patch(
            "subprocess.check_output",
            side_effect=[
                "3 1000 user seat0 123 user",
                "User=1000\nType=wayland\nRemote=no\nIdleHint=no\nLockedHint=no",
            ],
        ),
        patch.object(Path, "glob", return_value=[Path("wayland-0")]),
        patch.object(Path, "is_socket", return_value=True),
        patch("subprocess.run") as run,
    ):
        run.return_value.returncode = answer
        assert monitor["approve"]("restart") is expected
        assert "/usr/bin/kdialog" in run.call_args.args[0]
        assert "--reuid=1000" in run.call_args.args[0]
        assert "/usr/bin/systemctl" not in run.call_args.args[0]


@pytest.mark.parametrize("session", ["Locked", "Unlocked", "Signed out", "Unknown", "Disconnected"])
def test_windows_session(session: str) -> None:
    pc = Computer()
    key = secrets.token_bytes(32)
    boot = secrets.token_hex(16)

    def report(now: int, **extra: str | bool) -> None:
        raw = json.dumps(
            dict(time=now, boot=boot, nonce=secrets.token_hex(16), metrics={}, **extra)
        )
        assert pc.receive(key, "Windows", raw, mac(key, "poll:" + raw), now)

    report(100)
    assert pc.session == "Session detected"
    assert pc.sunshine is None
    report(115, session=session, sunshine=True)
    assert pc.sunshine is True
    assert pc.session == session
    pc.request("shutdown", 116)
    report(130, session=session, sunshine=False)
    assert pc.sunshine is False
    report(175, session=session, result="timed out")
    assert pc.result == "shutdown timed out"
    assert not pc.pending


@pytest.mark.parametrize(
    ("action", "extra", "expected"),
    [
        ("windows", "", True),
        ("shutdown", "", False),
        ("restart", "", False),
        ("windows", "Type=wayland\nRemote=no\nLockedHint=yes", True),
        ("windows", "Type=wayland\nRemote=no\nIdleHint=yes", False),
        ("windows", "Type=wayland\nRemote=yes", False),
        ("windows", "Type=tty\nRemote=no", False),
    ],
)
def test_unattended_switch(
    monkeypatch: pytest.MonkeyPatch, action: str, extra: str, expected: bool
) -> None:
    from unittest.mock import patch

    folder = Path("ha-config/desktop")
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.syspath_prepend(str(folder / "custom_components/desktop_boot"))
    monitor = runpy.run_path(str(folder / "monitor.py"))
    rows = "1 1000 user - 1 manager\n2 999 login - 2 manager-early\nc1 999 login seat0 3 greeter"
    rows += "\n3 1000 user - 4 user"
    responses = [rows, "Type=tty\nRemote=yes\nIdleHint=no\nLockedHint=no"]
    if extra:
        responses[0] += "\n4 1000 user seat0 5 user"
        responses.append(extra)
    with patch("subprocess.check_output", side_effect=responses), patch("subprocess.run") as run:
        assert monitor["approve"](action) is expected
        run.assert_not_called()


@pytest.mark.parametrize(
    ("elapsed", "code", "activity", "expected"),
    [
        (60.1, 0, False, True),
        (60.1, 1, False, False),
        (60.1, 0, True, False),
        (12, 0, False, False),
        (72, 0, False, False),
    ],
)
def test_countdown_guard(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    elapsed: float,
    code: int,
    activity: bool,
    expected: bool,
) -> None:
    from unittest.mock import patch

    folder = Path("ha-config/desktop")
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.syspath_prepend(str(folder / "custom_components/desktop_boot"))
    monitor = runpy.run_path(str(folder / "monitor.py"))
    guard = monitor["countdown"]
    device = tmp_path / "event"
    device.touch()
    monkeypatch.setitem(guard.__globals__, "input_devices", lambda: {device})
    with (
        patch("select.poll") as watcher,
        patch("time.clock_gettime", side_effect=[0, elapsed]),
        patch("subprocess.Popen") as popen,
    ):
        dialog = popen.return_value.__enter__.return_value
        dialog.poll.return_value = code
        dialog.returncode = code
        watcher.return_value.poll.return_value = activity
        assert guard(["setpriv"], "shutdown") is expected
        assert popen.call_args.args[0][-1] == "shutdown"


@pytest.mark.parametrize("changed", [True, False])
@pytest.mark.parametrize("action", ["shutdown", "windows"])
@pytest.mark.parametrize("idle", ["yes", "no"])
@pytest.mark.parametrize("completed", [True, False])
def test_unlocked_countdown(
    monkeypatch: pytest.MonkeyPatch, changed: bool, action: str, idle: str, completed: bool
) -> None:
    from unittest.mock import Mock, patch

    folder = Path("ha-config/desktop")
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.syspath_prepend(str(folder / "custom_components/desktop_boot"))
    approve = runpy.run_path(str(folder / "monitor.py"))["approve"]
    countdown = Mock(return_value=completed)
    monkeypatch.setitem(approve.__globals__, "countdown", countdown)
    row = "3 1000 user seat0 123 user"
    props = f"User=1000\nType=wayland\nRemote=no\nIdleHint={idle}\nLockedHint=no"
    with (
        patch("subprocess.check_output", side_effect=[row, props, "" if changed else row]),
        patch.object(Path, "glob", return_value=[Path("wayland-0")]),
        patch.object(Path, "is_socket", return_value=True),
        patch("subprocess.run") as run,
    ):
        assert approve(action) is (completed and not changed)
        assert countdown.call_args.args[1] == action
        assert "--reuid=1000" in countdown.call_args.args[0]
        run.assert_not_called()
