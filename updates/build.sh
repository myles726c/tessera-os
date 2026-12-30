#!/bin/bash
# Packs Tessera's own files as tessera-desktop_VERSION_all.deb. usage: build.sh OUT_DIR VERSION
# Only files under /usr go in: people's own settings in /etc and /home are left alone.
set -euo pipefail
cd "$(dirname "$0")/.."; . ./config.sh; O=$(realpath -m "$1") V=$2; mkdir -p "$O"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; P="$T/p"; mkdir -p "$P/DEBIAN"
cp -r overlay/usr "$P/usr"
# These belong to the USB installer or the boot image, not to an installed PC.
rm -rf "$P/usr/local" "$P/usr/bin/tessera-install" "$P/usr/share/applications/io.calamares.calamares.desktop" \
  "$P/usr/share/initramfs-tools" "$P/usr/share/plymouth"
find "$P/usr" -name __pycache__ -prune -exec rm -rf {} +
{ grep -rlE '@OS_[A-Z_]+@' "$P/usr" || true; } | while read -r f; do
  sed -i "s|@OS_NAME@|$OS_NAME|g;s|@OS_VERSION@|$OS_VERSION|g;s|@OS_HOME_URL@|$OS_HOME_URL|g" "$f"; done
assets/install.sh "$T/art" "$P"
chmod -R u=rwX,go=rX "$P"
cat > "$P/DEBIAN/control" <<C
Package: tessera-desktop
Version: $V
Architecture: all
Section: misc
Priority: optional
Maintainer: Tessera OS <noreply@example.invalid>
Installed-Size: $(du -sk "$P/usr" | cut -f1)
Depends: python3, python3-gi, gir1.2-atspi-2.0, at-spi2-core, qml6-module-org-kde-layershell, qml6-module-org-kde-prison, avahi-daemon, avahi-utils, libnss-mdns, uxplay, gstreamer1.0-plugins-bad, gstreamer1.0-libav, kdeconnect, deskflow, restic, fuse3, udisks2, whisper.cpp, libmtp-runtime
Description: Tessera OS desktop, AI tools and Setup app
 The look, the AI assistant and Tessera Setup. 
C
cat > "$P/DEBIAN/postinst" <<'C'
#!/bin/sh
set -e
[ "$1" = configure ] || exit 0
python3 -m compileall -q /usr/lib/tessera || true
# Clearer glass for PCs installed from the first image, only if the file is still as it shipped.
f=/etc/xdg/kwinrc
if [ -f "$f" ] && grep -qx BlurStrength=9 "$f" && grep -qx NoiseStrength=3 "$f"; then
  sed -i 's/^BlurStrength=9$/BlurStrength=6/;s/^NoiseStrength=3$/NoiseStrength=0/;/^cubeEnabled=true$/d' "$f"
fi
if [ -d /run/systemd/system ]; then
  udevadm control --reload 2>/dev/null || true
  udevadm trigger --subsystem-match=i2c-dev 2>/dev/null || true
  # Move people who are signed in to the new Vortex now, instead of at their next restart.
  for u in $(loginctl list-users --no-legend 2>/dev/null | awk '$1 >= 1000 {print $1}'); do
    [ -S "/run/user/$u/bus" ] || continue
    timeout 20 systemctl --user -M "$u@.host" daemon-reload 2>/dev/null || true
    timeout 20 systemctl --user -M "$u@.host" try-restart tessera-agent.service 2>/dev/null || true
  done
fi
if command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true; fi
C
mkdir -p "$P/etc/apt/apt.conf.d"
cat > "$P/etc/apt/apt.conf.d/53tessera-browser" <<'C'
// Everything updates by itself: Ubuntu, the browser and Tessera. Nothing restarts the PC without being asked.
Unattended-Upgrade::Origins-Pattern {
  "origin=Ubuntu,archive=resolute";          // only used when an update needs a new helper package
  "origin=Ubuntu,archive=resolute-updates";
  "site=packages.mozilla.org";
  "origin=Tessera,label=Tessera";
};
Unattended-Upgrade::Automatic-Reboot "false";
Unattended-Upgrade::MinimalSteps "true";
C
mkdir -p "$P/etc/xdg"; cp overlay/etc/xdg/{baloofilerc,kscreenlockerrc,powerdevilrc} "$P/etc/xdg/"
printf '%s\n' /etc/apt/apt.conf.d/53tessera-browser /etc/xdg/{baloofilerc,kscreenlockerrc,powerdevilrc} > "$P/DEBIAN/conffiles"
printf '#!/bin/sh\nset -e\nfind /usr/lib/tessera -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true\n' > "$P/DEBIAN/prerm"
chmod 755 "$P/DEBIAN/postinst" "$P/DEBIAN/prerm"
dpkg-deb --root-owner-group -Zxz --build "$P" "$O/tessera-desktop_${V}_all.deb"
