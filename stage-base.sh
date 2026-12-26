#!/bin/bash
# Stage 1: download and unpack every package into $WORK/base (slow, cached).
set -euo pipefail
cd "$(dirname "$0")"; . ./config.sh
[ "$(id -u)" = 0 ] || { echo "Run as root"; exit 1; }
mkdir -p "$WORK"
if [ -e "$WORK/base.done" ]; then
  # Reuse the cached tree, adding only packages that are new in the list.
  B="$WORK/base"; NEW=()
  for p in $(sed 's/#.*//' packages.list); do
    chroot "$B" dpkg-query -W -f '${Status}\n' "$p" 2>/dev/null | grep -q 'ok installed' || NEW+=("$p")
  done
  [ ${#NEW[@]} = 0 ] && { echo "base: using cached $B"; exit 0; }
  mountpoint -q "$WORK/root" && umount -R "$WORK/root"
  mount -t proc proc "$B/proc"; mount -t tmpfs run "$B/run"
  mkdir -p "$B/run/systemd/resolve"; cp -L /etc/resolv.conf "$B/run/systemd/resolve/stub-resolv.conf"
  trap 'umount "$B/proc" "$B/run"' EXIT
  printf '#!/bin/sh\nexit 101\n' > "$B/usr/sbin/policy-rc.d"; chmod +x "$B/usr/sbin/policy-rc.d"
  chroot "$B" apt-get update -qq
  DEBIAN_FRONTEND=noninteractive chroot "$B" apt-get install -y -qq --no-install-recommends "${NEW[@]}"
  chroot "$B" apt-get clean; rm "$B/usr/sbin/policy-rc.d"
  exit 0
fi
rm -rf --one-file-system "$WORK/base"
KEY=/usr/share/keyrings/ubuntu-archive-keyring.gpg
PK=$(sed 's/#.*//' packages.list | tr -s ' \n' ',,' | sed 's/^,//;s/,$//')
C="main restricted universe multiverse"
mmdebstrap --mode=root --variant=important --architectures=amd64 \
  --keyring="$KEY" --include="$PK" \
  --aptopt='Acquire::Retries "4"' --aptopt='APT::Install-Recommends "false"' \
  --dpkgopt='force-confdef' --dpkgopt='force-confold' \
  --essential-hook='mkdir -p "$1/etc/initramfs-tools/conf.d"; echo "RESUME=none" > "$1/etc/initramfs-tools/conf.d/resume"' \
  "$BASE_SUITE" "$WORK/base" \
  "deb [signed-by=$KEY] $MIRROR $BASE_SUITE $C" \
  "deb [signed-by=$KEY] $MIRROR $BASE_SUITE-updates $C" \
  "deb [signed-by=$KEY] $SECURITY_MIRROR $BASE_SUITE-security $C"
touch "$WORK/base.done"
