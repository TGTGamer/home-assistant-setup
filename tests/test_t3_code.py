# ------------------------------------------------------------------------------
# File: tests/test_t3_code.py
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

"""Verify T3 interface selection and the private pairing pipe without a hub."""

import os
import runpy
import socket
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.mark.parametrize(
    ("ip", "expected"),
    [
        ("100.64.0.1", "100.64.0.1"),
        ("100.127.255.254", "100.127.255.254"),
        ("100.128.0.1", None),
        ("192.0.2.1", None),
        ("0.0.0.0", None),  # noqa: S104
        (None, None),
    ],
)
def test_vpn_address(ip: str | None, expected: str | None) -> None:
    address = runpy.run_path("t3_code/run.py")["address"]
    with patch("fcntl.ioctl") as ioctl:
        if ip:
            ioctl.return_value = bytes(20) + socket.inet_aton(ip)
        else:
            ioctl.side_effect = OSError
        assert address() == expected
        assert ioctl.call_args.args[2].rstrip(b"\0") == b"tailscale0"


def test_pair_only_when_pipe_has_reader(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pair = runpy.run_path("t3_code/run.py")["pair"]
    pipe = tmp_path / "pair.fifo"
    pair.__globals__["PIPE"] = pipe
    with patch("subprocess.run") as run:
        pipe.write_text("untouched")
        pair("100.64.0.1")
        assert pipe.read_text() == "untouched"
        pipe.unlink()
        os.mkfifo(pipe, 0o600)
        pair("100.64.0.1")
        run.assert_not_called()
        run.return_value.stdout = b'{"credential":"example"}'
        reader = os.open(pipe, os.O_RDONLY | os.O_NONBLOCK)
        try:
            pair("100.64.0.1")
            assert os.read(reader, 256) == b"http://100.64.0.1:3773 example\n"
        finally:
            os.close(reader)
        run.assert_called_once()
        assert "2m" in run.call_args.args[0]
        assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    ("pid", "authenticated", "ok"), [(17, False, True), (17, True, False), (18, False, False)]
)
def test_requires_private_local_server(
    tmp_path: Path, pid: int, authenticated: bool, ok: bool
) -> None:
    import json

    healthy = runpy.run_path("t3_code/run.py")["healthy"]
    healthy.__globals__["HOME"] = tmp_path
    folder = tmp_path / ".t3/userdata"
    folder.mkdir(parents=True)
    host, port = healthy.__globals__["BACKEND"]
    (folder / "server-runtime.json").write_text(json.dumps({"pid": 17, "host": host, "port": port}))
    with patch("http.client.HTTPConnection") as connection:
        reply = connection.return_value.getresponse.return_value
        reply.status = 200
        reply.read.return_value = json.dumps({"authenticated": authenticated})
        assert healthy(pid) is ok
        if pid == 17:
            connection.return_value.request.assert_called_once_with("GET", "/api/auth/session")
        else:
            connection.assert_not_called()


def test_only_allow_tailnet_clients() -> None:
    verify = runpy.run_path("t3_code/run.py")["Tailnet"].verify_request
    assert verify(None, None, ("100.64.0.1", 1))
    assert not verify(None, None, ("192.0.2.1", 1))


def test_forward_http_and_upgrade() -> None:
    import threading

    forward = runpy.run_path("t3_code/run.py")["Forward"]
    caller, client = socket.socketpair()
    app, upstream = socket.socketpair()
    with caller, client, app, upstream:
        caller.settimeout(2)
        app.settimeout(2)
        with patch("socket.create_connection", return_value=upstream):
            thread = threading.Thread(target=forward, args=(client, None, None), daemon=True)
            thread.start()
            caller.sendall(b"GET / HTTP/1.1\r\n\r\n")
            assert app.recv(1024) == b"GET / HTTP/1.1\r\n\r\n"
            app.sendall(b"HTTP/1.1 101 Switching Protocols\r\n\r\n")
            assert caller.recv(1024).startswith(b"HTTP/1.1 101")
            caller.sendall(b"\x82\x01x")
            assert app.recv(1024) == b"\x82\x01x"
            caller.shutdown(socket.SHUT_RDWR)
            thread.join(2)
            assert not thread.is_alive()


def test_interface_is_pinned_before_bind() -> None:
    from unittest.mock import Mock

    server = runpy.run_path("t3_code/run.py")["Tailnet"]
    calls = Mock()
    with patch("socketserver.TCPServer.server_bind", side_effect=lambda: calls.bind()):
        instance = server.__new__(server)
        instance.socket = calls
        instance.server_bind()
    assert [event[0] for event in calls.mock_calls] == ["setsockopt", "bind"]
    calls.setsockopt.assert_called_once_with(
        socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"tailscale0\0"
    )
    calls.setsockopt.side_effect = PermissionError
    with pytest.raises(PermissionError):
        instance.server_bind()
    calls.bind.assert_called_once()
