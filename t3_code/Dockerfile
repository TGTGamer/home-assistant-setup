# ------------------------------------------------------------------------------
# File: t3_code/Dockerfile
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

FROM debian:trixie-slim AS fetch
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl
RUN mkdir -p /opt/t3 && \
    curl -fSL --retry 3 https://github.com/pingdotgg/t3code/releases/download/v0.1.18/t3-0.1.18-linux-arm64.tar.gz -o /tmp/t3.tgz && \
    echo '2ca70437fa3e5ab01db0c9f97a8d4a8e9cd5f774815522816536f1ba6ed09bb5  /tmp/t3.tgz' | sha256sum -c - && \
    tar -xzf /tmp/t3.tgz -C /opt/t3 --strip-components=1 && rm /tmp/t3.tgz
RUN curl -fSL --retry 3 https://github.com/openai/codex/releases/download/rust-v0.177.4/codex-aarch64-unknown-linux-musl.tar.gz -o /tmp/cli.tgz && \
    echo '191243322a421a9d6004051abae7258438566b726ac748d91a10c6aaf01bfeff  /tmp/cli.tgz' | sha256sum -c - && \
    tar -xzf /tmp/cli.tgz -C /opt codex-aarch64-unknown-linux-musl && \
    mv /opt/codex-aarch64-unknown-linux-musl /opt/codex && rm /tmp/cli.tgz

FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git openssh-client python3 ripgrep libatomic1 libstdc++6 nodejs && \
    rm -rf /var/lib/apt/lists/* && useradd -M -d /data/home -s /bin/bash worker
COPY --from=fetch /opt /opt
RUN ln -s /opt/t3/t3 /usr/local/bin/t3 && ln -s /opt/codex /usr/local/bin/codex && \
    t3 --version && codex --version
COPY run.py /opt/run.py
ENTRYPOINT ["/usr/bin/python3", "-I", "-u", "/opt/run.py"]
