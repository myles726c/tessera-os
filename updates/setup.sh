#!/bin/sh
# Adds Tessera's signed updates to an installed Tessera OS. Run with sudo.
set -eu
URL="${TESSERA_URL:-https://raw.githubusercontent.com/myles726c/tessera-os/apt}"
[ "$(id -u)" = 0 ] || { echo "Run this with sudo."; exit 1; }
grep -q '^ID=tessera$' /etc/os-release || { echo "This is only for Tessera OS."; exit 1; }
t=$(mktemp); trap 'rm -f "$t"' EXIT
curl -fsSL --retry 3 "$URL/tessera.gpg" -o "$t"
install -D -m 644 "$t" /etc/apt/keyrings/tessera.gpg
cat > /etc/apt/sources.list.d/tessera.sources <<S
Types: deb
URIs: $URL
Suites: ./
Signed-By: /etc/apt/keyrings/tessera.gpg
S
# This source may only provide Tessera's own package.
cat > /etc/apt/preferences.d/tessera-updates <<S
Package: *
Pin: release o=Tessera
Pin-Priority: -1

Package: tessera-desktop
Pin: release o=Tessera
Pin-Priority: 500
S
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y tessera-desktop
echo "Done. Tessera updates will now show up in Discover."
