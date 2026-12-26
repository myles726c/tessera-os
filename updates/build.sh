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
Depends: python3
Description: Tessera OS desktop, AI tools and Setup app
 The look, the AI assistant and Tessera Setup. Sign out and back in after an update.
C
cat > "$P/DEBIAN/postinst" <<'C'
#!/bin/sh
set -e
[ "$1" = configure ] || exit 0
python3 -m compileall -q /usr/lib/tessera || true
if command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true; fi
C
printf '#!/bin/sh\nset -e\nfind /usr/lib/tessera -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true\n' > "$P/DEBIAN/prerm"
chmod 755 "$P/DEBIAN/postinst" "$P/DEBIAN/prerm"
dpkg-deb --root-owner-group -Zxz --build "$P" "$O/tessera-desktop_${V}_all.deb"
