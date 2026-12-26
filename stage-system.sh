#!/bin/bash
# Stage 2: lay the Tessera OS files and settings over the base system.
# Leaves the finished root tree mounted at $WORK/root.
set -euo pipefail
cd "$(dirname "$0")"; . ./config.sh
[ "$(id -u)" = 0 ] || { echo "Run as root"; exit 1; }
R="$WORK/root"
unmount() { for m in dev/pts dev sys proc run ""; do mountpoint -q "$R/$m" && umount "$R/$m"; done; true; }
unmount
rm -rf --one-file-system "$WORK/upper" "$WORK/ovl"; mkdir -p "$R" "$WORK/upper" "$WORK/ovl"
mount -t overlay overlay -o "lowerdir=$WORK/base,upperdir=$WORK/upper,workdir=$WORK/ovl" "$R"
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"
mount --bind /dev "$R/dev"; mount -t devpts devpts "$R/dev/pts" -o newinstance,ptmxmode=0666; mount -t tmpfs run "$R/run"
trap 'for m in dev/pts dev sys proc run; do umount "$R/$m" 2>/dev/null || true; done' EXIT
in_root() { chroot "$R" env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LANG=C.UTF-8 DEBIAN_FRONTEND=noninteractive "$@"; }

# --- files owned by other packages that we replace for good
for f in /usr/lib/os-release /etc/lsb-release /etc/issue /etc/issue.net; do
  in_root dpkg-divert --quiet --local --rename --divert "$f.ubuntu" --add "$f"
done

# --- overlay
cp -a --no-preserve=ownership overlay/. "$R/"
grep -rlE '@OS_[A-Z_]+@' overlay | while read -r f; do
  sed -i "s|@OS_NAME@|$OS_NAME|g;s|@OS_VERSION@|$OS_VERSION|g;s|@OS_HOME_URL@|$OS_HOME_URL|g" "$R/${f#overlay/}"
done
chmod 600 "$R/etc/netplan/01-network-manager-all.yaml"

cat > "$R/usr/lib/os-release" <<E2
NAME="$OS_NAME"
PRETTY_NAME="$OS_NAME $OS_VERSION"
VERSION_ID="$OS_VERSION"
VERSION="$OS_VERSION ($OS_CODENAME)"
VERSION_CODENAME=$BASE_SUITE
ID=$OS_ID
ID_LIKE="ubuntu debian"
UBUNTU_CODENAME=$BASE_SUITE
HOME_URL="$OS_HOME_URL"
LOGO=tessera
E2
cat > "$R/etc/lsb-release" <<E2
DISTRIB_ID="$OS_NAME"
DISTRIB_RELEASE=$OS_VERSION
DISTRIB_CODENAME=$BASE_SUITE
DISTRIB_DESCRIPTION="$OS_NAME $OS_VERSION"
E2
echo "$OS_NAME $OS_VERSION \\n \\l" > "$R/etc/issue"; echo "$OS_NAME $OS_VERSION" > "$R/etc/issue.net"

# --- artwork
ART="$WORK/art"; assets/install.sh "$ART" "$R"
cp "$ART"/logo-*.png "$R/etc/calamares/branding/tessera/"
P="$R/usr/share/plymouth/themes/tessera"; cp "$R"/usr/share/plymouth/themes/spinner/*.png "$P/"; cp "$ART/logo-128.png" "$P/watermark.png"
in_root gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true

# --- settings
in_root locale-gen en_US.UTF-8 >/dev/null; echo 'LANG=en_US.UTF-8' > "$R/etc/default/locale"
echo tessera > "$R/etc/hostname"
printf '127.0.0.1\tlocalhost\n127.0.1.1\ttessera\n::1\tlocalhost ip6-localhost ip6-loopback\n' > "$R/etc/hosts"
cat > "$R/etc/casper.conf" <<E2
export USERNAME="live"
export USERFULLNAME="Live session"
export HOST="tessera"
export BUILD_SYSTEM="Ubuntu"
export FLAVOUR="Tessera"
E2
printf '\n[ -r ~/.config/tessera/shell.sh ] && . ~/.config/tessera/shell.sh\n' >> "$R/etc/skel/.bashrc"
sed -i 's/^ENABLED=.*/ENABLED=yes/' "$R/etc/ufw/ufw.conf"
mkdir -p "$R/usr/share/python-apt/templates"
echo /usr/bin/sddm > "$R/etc/X11/default-display-manager"
in_root systemctl enable -q sddm NetworkManager systemd-resolved bluetooth ufw tessera-flathub
in_root systemctl disable -q ssh 2>/dev/null || true
in_root systemctl mask -q NetworkManager-wait-online.service 2>/dev/null || true
in_root systemctl set-default -q graphical.target
in_root systemctl --global disable -q tessera-ai.service 2>/dev/null || true
in_root update-alternatives --quiet --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/tessera/tessera.plymouth 200
in_root update-alternatives --quiet --set default.plymouth /usr/share/plymouth/themes/tessera/tessera.plymouth
cat > "$R/etc/apt/sources.list.d/ubuntu.sources" <<E2
Types: deb
URIs: http://archive.ubuntu.com/ubuntu
Suites: $BASE_SUITE $BASE_SUITE-updates $BASE_SUITE-backports
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: http://security.ubuntu.com/ubuntu
Suites: $BASE_SUITE-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
E2
rm -f "$R/etc/apt/sources.list" "$R"/etc/apt/sources.list.d/0000*
[ -x hooks/browser.sh ] && hooks/browser.sh "$R"

# --- boot image, then clean up anything specific to this build machine
in_root python3 -m compileall -q /usr/lib/tessera
in_root update-initramfs -u -k all
rm -rf "$R"/var/lib/apt/lists/* "$R"/var/cache/apt/*.bin "$R"/var/cache/apt/archives/*.deb "$R"/var/log/*.log "$R"/var/log/apt "$R"/tmp/* "$R"/root/.cache
rm -f "$R"/etc/ssh/ssh_host_* "$R"/var/lib/systemd/random-seed "$R"/var/lib/dbus/machine-id
: > "$R/etc/machine-id"
ln -sf ../run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf"
echo "system: ready in $R"
