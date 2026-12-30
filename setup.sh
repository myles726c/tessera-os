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
export DEBIAN_FRONTEND=noninteractive
apt-get install -y tessera-desktop

# The basic driver flickers on many NVIDIA cards. Pick the newest one that supports this card.
gpu=
n=$(python3 - "${TESSERA_TEST_SYS:-}" 2>/dev/null <<'P' || true
import re, sys, apt_pkg, UbuntuDrivers.detect as d
apt_pkg.init()
found = d.system_driver_packages(apt_cache=apt_pkg.Cache(None), sys_path=sys.argv[1] or None)
best = [k for k, v in found.items() if v.get("recommended") and re.fullmatch(r"nvidia-driver-\d+(-open)?", k)]
print(best[0].removeprefix("nvidia-driver-") if best else "")
P
)
if [ -n "$n" ]; then
  echo "Installing the driver for your NVIDIA card (version $n)"
  # The modules follow the same kernel track as Tessera, so kernel updates keep working.
  if apt-get install -y "nvidia-driver-$n" "linux-modules-nvidia-$n-generic-hwe-26.04"; then gpu=" and use the NVIDIA driver"
  else echo "The NVIDIA driver didn't install. Everything else did."; fi
fi
echo
echo "Done. Restart now to meet Vortex$gpu. Later updates show up in Discover."
