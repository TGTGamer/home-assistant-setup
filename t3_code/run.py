# ------------------------------------------------------------------------------
# File: t3_code/run.py
# Project: home-assistant-setup
# Last modified: 2026-12-30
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

"""Supervise a private, resource-constrained T3 workspace on the hub."""

import fcntl
import http.client
import ipaddress
import json
import os
import pwd
import re
import selectors
import signal
import socket
import socketserver
import stat
import struct
import subprocess
import threading
import time
from pathlib import Path
from typing import BinaryIO

HOME = Path("/data/home")
PIPE = Path("/config/pair.fifo")
PORT = 3773
BACKEND = ("127.0.0.1", 13773)
T3 = "/opt/t3/t3"
LIMIT = 1536 * 1024 * 1024
stopping = False


def address() -> str | None:
    """Wait for the existing VPN. Never substitute a wildcard or LAN address."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            result = fcntl.ioctl(sock, 0x8915, struct.pack("256s", b"tailscale0"))
        except OSError:
            return None
    ip = ipaddress.IPv4Address(result[20:24])
    return str(ip) if ip in ipaddress.IPv4Network("100.64.0.0/10") else None


def prepare() -> None:
    user = pwd.getpwnam("worker")
    os.umask(0o077)
    for path in (HOME, PIPE.parent):
        path.mkdir(exist_ok=True)
        if path.is_symlink():
            raise RuntimeError("Unexpected mount")
        path.chmod(0o700)
        os.chown(path, user.pw_uid, user.pw_gid)
    os.setgroups([])
    os.setgid(user.pw_gid)
    os.setuid(user.pw_uid)
    os.environ.clear()
    os.environ.update(
        HOME=str(HOME),
        USER="worker",
        LOGNAME="worker",
        SHELL="/bin/bash",
        PATH="/usr/local/bin:/usr/bin:/bin",
        LANG="C.UTF-8",
        T3CODE_HOME=str(HOME / ".t3"),
        NODE_OPTIONS="--max-old-space-size=640",
        RAYON_NUM_THREADS="1",
        TOKIO_WORKER_THREADS="2",
    )
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    os.nice(12)
    workspace = HOME / "workspace"
    workspace.mkdir(exist_ok=True)
    os.chdir(workspace)
    if PIPE.exists() and stat.S_ISFIFO(PIPE.lstat().st_mode):
        PIPE.unlink()
    os.mkfifo(PIPE, 0o600)


def pair(ip: str) -> None:
    # An administrator reading the private pipe requests one short-lived code.
    # No credentials go to the filesystem, command arguments or app log.
    try:
        fd = os.open(PIPE, os.O_WRONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError:
        return
    with os.fdopen(fd, "w") as stream:
        if not stat.S_ISFIFO(os.fstat(fd).st_mode):
            return
        result = subprocess.run(  # noqa: S603
            [T3, "auth", "pairing", "create", "--ttl", "2m", "--json", "--label", "Admin link"],
            capture_output=True,
            timeout=30,
            check=True,
        )
        code = json.loads(result.stdout)["credential"]
        stream.write(f"http://{ip}:{PORT} {code}\n")


def rss() -> int:
    pages = 0
    for path in Path("/proc").glob("[0-9]*/statm"):
        try:
            pages += int(path.read_text().split()[1])
        except (OSError, IndexError, ValueError):
            continue
    return pages * os.sysconf("SC_PAGE_SIZE")


def stop(_signum: int, _frame: object) -> None:
    global stopping
    stopping = True


class Forward(socketserver.BaseRequestHandler):
    """Forward HTTP and WebSockets without parsing or logging their contents."""

    def handle(self) -> None:
        try:
            with (
                socket.create_connection(BACKEND, timeout=5) as upstream,
                selectors.DefaultSelector() as events,
            ):
                client: socket.socket = self.request
                client.settimeout(30)
                upstream.settimeout(30)
                events.register(client, selectors.EVENT_READ, upstream)
                events.register(upstream, selectors.EVENT_READ, client)
                while True:
                    ready = events.select(timeout=600)
                    if not ready:
                        return
                    for key, _ in ready:
                        source = client if key.fd == client.fileno() else upstream
                        block = source.recv(65536)
                        if not block:
                            return
                        key.data.sendall(block)
        except OSError:
            return


class Tailnet(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 32

    def server_bind(self) -> None:
        # HA's Tailscale app rewrites the destination to the primary address.
        # Pin the incoming interface BEFORE binding, including after DNAT.
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"tailscale0\0")
        super().server_bind()

    def verify_request(self, request: object, client_address: tuple[str, int]) -> bool:
        return ipaddress.IPv4Address(client_address[0]) in ipaddress.IPv4Network("100.64.0.0/10")


def diagnostics(output: BinaryIO) -> None:
    """Report known startup errors without exposing pairing links or secrets."""
    for line in output:
        if b"error" in line.lower():
            print("Error categories:", re.findall(rb"[A-Za-z]+Error\b|\bE[A-Z_]{3,20}\b", line)[:5])
        for marker in (
            b"Error",
            b"ENOENT",
            b"EACCES",
            b"EPERM",
            b"ENOTFOUND",
            b"ECONNREFUSED",
            b"ETIMEDOUT",
            b"EADDRINUSE",
            b"EADDRNOTAVAIL",
            b"SQLITE",
            b"listening",
            b"Server started",
            b"loading",
            b"migrations",
            b"connecting",
            b"starting",
        ):
            if marker.lower() in line.lower():
                print("Runtime event:", marker.decode())
                break


def progress() -> None:
    folder = HOME / ".t3/userdata"
    runtime = folder / "server-runtime.json"
    if runtime.is_file():
        try:
            data = json.loads(runtime.read_text())
            print(
                "Runtime endpoint matches:",
                data.get("host") == BACKEND[0],
                data.get("port") == BACKEND[1],
            )
        except (OSError, ValueError):
            pass
    try:
        with (folder / "logs/server.trace.ndjson").open("rb") as trace:
            trace.seek(max(0, os.fstat(trace.fileno()).st_size - 32768))
            names = []
            for line in trace.readlines()[1:]:
                name = json.loads(line).get("name", "")
                if re.fullmatch(r"[A-Za-z.]{1,60}", name):
                    names.append(name)
            print("Recent startup steps:", names[-5:])
    except (OSError, ValueError):
        print("Startup trace unavailable")


def healthy(pid: int) -> bool:
    """Only forward to our own running server with anonymous access disabled."""
    data = json.loads((HOME / ".t3/userdata/server-runtime.json").read_text())
    if (data.get("host"), data.get("port")) != BACKEND or data.get("pid") != pid:
        return False
    conn = http.client.HTTPConnection(*BACKEND, timeout=4)
    try:
        conn.request("GET", "/api/auth/session")
        response = conn.getresponse()
        return (
            response.status == 200
            and json.loads(response.read(65536)).get("authenticated") is False
        )
    finally:
        conn.close()


def main() -> None:
    prepare()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print("Waiting for Tailscale")
    while not stopping:
        ip = address()
        if ip is None:
            time.sleep(3)
            continue
        print("Starting T3 on Tailscale only")
        with subprocess.Popen(  # noqa: S603
            [T3, "--no-browser", "--host", BACKEND[0], "--port", str(BACKEND[1]), str(Path.cwd())],
            start_new_session=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        ) as server:
            if server.stdout is not None:
                threading.Thread(target=diagnostics, args=(server.stdout,), daemon=True).start()
            proxy = None
            try:
                ready = False
                started = time.monotonic()
                report_at = started + 30
                while not stopping and server.poll() is None and address() == ip:
                    if rss() > LIMIT:
                        print("Workspace memory threshold exceeded, recycling")
                        break
                    try:
                        if not ready or time.monotonic() >= report_at:
                            if not healthy(server.pid):
                                raise ValueError("Server is not ready")
                            report_at = time.monotonic() + 60
                        if not ready:
                            print("Local T3 ready")
                            proxy = Tailnet(("", PORT), Forward)
                            threading.Thread(target=proxy.serve_forever, daemon=True).start()
                            print("T3 listening")
                            ready = True
                        pair(ip)
                    except (
                        OSError,
                        subprocess.SubprocessError,
                        ValueError,
                        KeyError,
                        http.client.HTTPException,
                    ) as exc:
                        if ready and time.monotonic() >= report_at:
                            print("Local health check failed, restarting")
                            break
                        if isinstance(exc, OSError) and exc.errno not in (2, 111, None):
                            print("Socket error number:", exc.errno)
                        if time.monotonic() >= report_at and not ready:
                            progress()
                            report_at = time.monotonic() + 60
                        if time.monotonic() - started > 420 and not ready:
                            print("Startup timed out")
                            break
                    time.sleep(3)
            finally:
                if proxy is not None:
                    proxy.shutdown()
                    proxy.server_close()
                if server.poll() is None:
                    server.terminate()
                    try:
                        server.wait(12)
                    except subprocess.TimeoutExpired:
                        server.kill()
                print("T3 stopped", server.wait())
        if not stopping:
            time.sleep(10)


if __name__ == "__main__":
    main()
