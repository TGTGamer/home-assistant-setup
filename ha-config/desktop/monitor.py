# ------------------------------------------------------------------------------
# File: ha-config/desktop/monitor.py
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

"""Local desktop reporter. Only fixed power actions are accepted."""

import contextlib
import http.client
import json
import logging
import os
import secrets
import select
import shutil
import subprocess
import sys
import time
from pathlib import Path

from boot_client import switch_windows
from fleet import mac


def output(*args: str) -> str:
    return subprocess.check_output(args, text=True, timeout=4).strip()  # noqa: S603


def counters() -> tuple[float, int, int, int, int]:
    cpu = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    interface = Path("/sys/class/net") / Path("/etc/desktop-boot/interface").read_text().strip()
    rx, tx = (
        int((interface / "statistics" / name).read_text()) for name in ("rx_bytes", "tx_bytes")
    )
    return time.monotonic(), sum(cpu), cpu[3] + cpu[4], rx, tx


def sample(
    previous: tuple[float, int, int, int, int],
) -> tuple[dict[str, float], tuple[float, int, int, int, int]]:
    current = counters()
    elapsed, total, idle, rx, tx = (a - b for a, b in zip(current, previous, strict=True))
    mem = {s.split()[0]: int(s.split()[1]) for s in Path("/proc/meminfo").read_text().splitlines()}
    disk = shutil.disk_usage("/")
    metrics = {
        "cpu": 100 * (1 - idle / max(total, 1)),
        "ram": 100 * (1 - mem["MemAvailable:"] / mem["MemTotal:"]),
        "free": disk.free / 1e9,
        "disk": 100 * disk.used / disk.total,
        "rx": rx / max(elapsed, 0.1) / 1000,
        "tx": tx / max(elapsed, 0.1) / 1000,
        "uptime": time.clock_gettime(time.CLOCK_BOOTTIME),
    }
    for directory in Path("/sys/class/hwmon").glob("hwmon*"):
        with contextlib.suppress(OSError, ValueError):
            if (directory / "name").read_text().strip() in ("k10temp", "coretemp"):
                metrics["cpu_temp"] = int((directory / "temp1_input").read_text()) / 1000
    with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError, IndexError):
        fields = (
            output(
                "/usr/bin/nvidia-smi",
                "--query-gpu=utilization.gpu,temperature.gpu,power.draw",
                "--format=csv,noheader,nounits",
            )
            .splitlines()[0]
            .split(",")
        )
        for name, value in zip(("gpu", "gpu_temp", "gpu_power"), fields, strict=True):
            metrics[name] = float(value)
    return {k: round(v, 1) for k, v in metrics.items()}, current


def sessions() -> list[str]:
    rows = output("/usr/bin/loginctl", "list-sessions", "--no-legend", "--no-pager")
    background = {"manager", "manager-early", "greeter", "background", "background-light"}
    return [row.split()[0] for row in rows.splitlines() if row.split()[5] not in background]


def input_devices() -> set[Path]:
    devices = set()
    for path in Path("/dev/input").glob("event*"):
        dev = path.stat().st_rdev
        info = Path(f"/run/udev/data/c{os.major(dev)}:{os.minor(dev)}").read_text()
        if any(
            f"E:ID_INPUT_{kind}=1" in info
            for kind in ("KEY", "KEYBOARD", "MOUSE", "TOUCHPAD", "TOUCHSCREEN", "TABLET")
        ):
            devices.add(path)
    return devices


def countdown(command: list[str], action: str) -> bool:
    # Poll for readiness only. Never read, grab or record any input events.
    devices = input_devices()
    if not devices:
        return False
    script = Path(__file__).with_name("countdown.py").read_text()
    watcher = select.poll()
    with contextlib.ExitStack() as stack:
        for device in devices:
            watcher.register(stack.enter_context(device.open("rb", buffering=0)), select.POLLIN)
        start = time.clock_gettime(time.CLOCK_BOOTTIME)
        with subprocess.Popen([*command, "/usr/bin/python3", "-I", "-c", script, action]) as dialog:  # noqa: S603
            try:
                while dialog.poll() is None:
                    if watcher.poll(100) or time.clock_gettime(time.CLOCK_BOOTTIME) - start > 68:
                        return False
                elapsed = time.clock_gettime(time.CLOCK_BOOTTIME) - start
                return (
                    dialog.returncode == 0
                    and 60 <= elapsed <= 68
                    and devices == input_devices()
                    and not watcher.poll(0)
                )
            finally:
                if dialog.poll() is None:
                    dialog.kill()


def approve(action: str) -> bool:
    timed = action in ("windows", "shutdown")
    initial = sessions()
    prompt = None
    for session in initial:
        props = dict(
            line.split("=", 1)
            for line in output(
                "/usr/bin/loginctl",
                "show-session",
                session,
                "-p",
                "User",
                "-p",
                "Type",
                "-p",
                "Remote",
                "-p",
                "IdleHint",
                "-p",
                "LockedHint",
            ).splitlines()
        )
        if props.get("LockedHint") == "yes" or (not timed and props.get("IdleHint") == "yes"):
            continue
        # An SSH terminal cannot answer a local KDE dialog. Still check every
        # graphical session before allowing a dashboard-requested OS change.
        if action == "windows" and props.get("Remote") == "yes" and props.get("Type") == "tty":
            continue
        if props.get("Remote") != "no" or props.get("Type") != "wayland":
            return False
        if not props.get("User", "").isdigit():
            return False
        uid = int(props["User"])
        runtime = f"/run/user/{uid}"
        sockets = [path.name for path in Path(runtime).glob("wayland-*") if path.is_socket()]
        if len(sockets) != 1 or not uid:
            return False
        command = [
            "/usr/bin/setpriv",
            f"--reuid={uid}",
            f"--regid={uid}",
            "--init-groups",
            "/usr/bin/env",
            "-i",
            f"XDG_RUNTIME_DIR={runtime}",
            f"WAYLAND_DISPLAY={sockets[0]}",
            f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime}/bus",
            "QT_QPA_PLATFORM=wayland",
        ]
        if timed:
            if prompt is not None or props.get("LockedHint") != "no":
                return False
            prompt = command
            continue
        result = subprocess.run(  # noqa: S603
            [
                *command,
                "/usr/bin/kdialog",
                "--title",
                "Home Assistant",
                "--warningyesno",
                f"Allow remote power action ({action}) now? Save your work first.",
                "--yes-label",
                "Allow",
                "--no-label",
                "Cancel",
            ],
            timeout=45,
            check=False,
        )
        if result.returncode:
            return False
    if prompt is not None:
        return countdown(prompt, action) and sessions() == initial
    return True


def sunshine_running() -> bool:
    conn = http.client.HTTPConnection("127.0.0.1", 47989, timeout=1)
    try:
        conn.request("GET", "/serverinfo")
        reply = conn.getresponse()
        return reply.status == 200 and b"SUNSHINE_SERVER_" in reply.read(8192)
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def poll(host: str, key: bytes, body: dict[str, object]) -> str:
    nonce = secrets.token_hex(16)
    raw = json.dumps(dict(body, time=int(time.time()), nonce=nonce), separators=(",", ":"))
    link = http.client.HTTPConnection(host, timeout=5)
    try:
        link.request(
            "POST",
            "/api/webhook/desktop_monitor",
            raw,
            {"X-PC": "linux", "X-Proof": mac(key, "poll:" + raw)},
        )
        response = link.getresponse()
        action, _, signature = response.read(128).decode("ascii").partition(":")
        if response.status != 200 or not secrets.compare_digest(
            signature, mac(key, f"reply:{nonce}:{action}")
        ):
            raise ValueError("Hub reply not authenticated")
        return action
    finally:
        link.close()


def main() -> None:
    directory = Path("/etc/desktop-boot")
    host = (directory / "host").read_text().strip()
    key = bytes.fromhex((directory / "monitor.key").read_text().strip())
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip().replace("-", "")
    previous = counters()
    time.sleep(1)
    outcome = ""
    connected = False
    while True:
        try:
            metrics, previous = sample(previous)
            body = {"boot": boot, "metrics": metrics, "active": bool(sessions()), "result": outcome}
            body["sunshine"] = sunshine_running()
            if "--sample" in sys.argv:
                print(metrics)
                return
            action = poll(host, key, body)
            if not connected:
                print("Authenticated Home Assistant check-in succeeded", flush=True)
                connected = True
            outcome = ""
            if action in ("restart", "shutdown", "windows"):
                outcome = "failed"
                if not approve(action):
                    outcome = "cancelled"
                    continue
                elif action == "windows":
                    switch_windows()
                    outcome = "accepted"
                else:
                    subprocess.run(  # noqa: S603
                        [
                            "/usr/bin/systemctl",
                            "--no-block",
                            "poweroff" if action == "shutdown" else "reboot",
                        ],
                        check=True,
                        timeout=5,
                    )
                    outcome = "accepted"
        except Exception:
            connected = False
            logging.exception("Desktop check-in or action failed")
        time.sleep(15)


if __name__ == "__main__":
    main()
