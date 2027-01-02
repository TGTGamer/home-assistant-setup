#!/bin/bash
# Licensed under FCL-1.0-MIT. See LICENSE in the project root.
set -euo pipefail
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 && "$EUID" != 0 ]] || exit 1
export PATH="$HOME/.local/bin:$HOME/.t3/bin:/usr/local/bin:/opt/homebrew/bin:$PATH"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
fetch() {
    curl --proto '=https' --proto-redir '=https' -fsSL "$1" -o "$2"
    printf '%s  %s\n' "$3" "$2" | shasum -a 256 -c -
}
check_app() {
    codesign --verify --strict --deep "$1"
    codesign -dv --verbose=2 "$1" 2>&1 | grep -F 'Authority=Developer ID Application: Red Dawn Digital LLC ('
    spctl --assess --type execute "$1"
}
app=/Applications/TailRemote.app
if [[ ! -e "$app" ]]; then
    fetch https://github.com/LewisOrton/tailremote/releases/download/v2.5.1/TailRemote-2.5.1-arm64.zip host.zip b4f7c078cc2a1cf215716d81587f24fb51bdbf5b9bee63069aad94ed737657d1
    ditto -x -k host.zip .
    check_app TailRemote.app
    ditto TailRemote.app "$app"
fi
check_app "$app"
mkdir -p "$HOME/.local/bin"
cli="$app/Contents/MacOS/TailRemote"
link="$HOME/.local/bin/tailremote"
if [[ ! -e "$link" && ! -L "$link" ]]; then ln -s "$cli" "$link"; fi
open "$app"
if ! command -v t3 >/dev/null; then
    fetch https://github.com/pingdotgg/t3code/releases/download/v0.1.18/t3-0.1.18-darwin-arm64.tar.gz t3.tgz 87f84d2fcce6ddc3bada3373bb32fac216892310a6b7e8891f6f2cbe4090f26d
    runtime="$HOME/.t3/runtime/versions/0.1.18"
    [[ ! -e "$runtime" ]] || { echo "Existing runtime found. Check your T3 path."; exit 1; }
    tar -xzf t3.tgz
    mkdir -p "$(dirname "$runtime")"
    mv t3-0.1.18-darwin-arm64 "$runtime"
    "$runtime/t3" install
fi
cd "$HOME"
if [[ ! -f "$HOME/Library/LaunchAgents/com.t3tools.t3code.service.plist" ]]; then
    t3 service install
fi
t3 service status
echo 'Connect Tailscale. Grant TailRemote Screen Recording and Accessibility in System Settings.'
"$cli" status
