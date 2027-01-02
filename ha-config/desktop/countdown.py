# ------------------------------------------------------------------------------
# File: ha-config/desktop/countdown.py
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

"""Run as the desktop user. Only a full, uninterrupted timer returns success."""

import math
import sys
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QVBoxLayout


def show_countdown(action: str) -> bool:
    heading = {
        "windows": "Restarting into Windows",
        "shutdown": "Shutting down",
        "restart": "Restarting",
    }[action]
    app = QApplication([])
    dialog = QDialog()
    dialog.setWindowTitle("Home Assistant")
    dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
    layout = QVBoxLayout(dialog)
    title = QLabel()
    layout.addWidget(title)
    layout.addWidget(QLabel("Move the mouse, press a key or select Cancel to stay in CachyOS."))
    cancel = QPushButton("Cancel")
    cancel.clicked.connect(dialog.reject)
    layout.addWidget(cancel)
    deadline = time.monotonic() + 60
    expired = False

    def tick() -> None:
        nonlocal expired
        remaining = math.ceil(deadline - time.monotonic())
        if remaining <= 0:
            expired = True
            dialog.accept()
            return
        title.setText(f"<h2>{heading} in {remaining} seconds</h2>")

    timer = QTimer(dialog)
    timer.timeout.connect(tick)
    timer.start(100)
    tick()
    return dialog.exec() == QDialog.DialogCode.Accepted and expired and bool(app)


if __name__ == "__main__":
    sys.exit(0 if show_countdown(sys.argv[1]) else 1)
