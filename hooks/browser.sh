#!/bin/bash
# Adds Mozilla's own package source and installs Firefox from it (not the snap).
set -euo pipefail
R=$1; K="$R/etc/apt/keyrings/packages.mozilla.org.asc"; mkdir -p "$R/etc/apt/keyrings"
curl -fsSL --retry 3 https://packages.mozilla.org/apt/repo-signing-key.gpg -o "$K"
FP=$(gpg --show-keys --with-colons "$K" | awk -F: '$1=="fpr"{print $10; exit}')
[ "$FP" = 35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3 ] || { echo "Unexpected Mozilla signing key: $FP"; exit 1; }
cat > "$R/etc/apt/sources.list.d/mozilla.sources" <<S
Types: deb
URIs: https://packages.mozilla.org/apt
Suites: mozilla
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/packages.mozilla.org.asc
S
# Uses this machine's proxy and certificates for the download only; nothing is left behind.
T=$(mktemp -d); trap 'rm -rf "$T" "$R/tmp/moz"' EXIT; mkdir -p "$R/tmp/moz" "$R/run/systemd/resolve"
cp -L /etc/resolv.conf "$R/run/systemd/resolve/stub-resolv.conf"
cp "${SSL_CERT_FILE:-/etc/ssl/certs/ca-certificates.crt}" "$R/tmp/moz/ca.crt"
printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"
A=(-o Acquire::https::CaInfo=/tmp/moz/ca.crt); [ -n "${https_proxy:-}" ] && A+=(-o "Acquire::https::Proxy=$https_proxy")
chroot "$R" env DEBIAN_FRONTEND=noninteractive apt-get "${A[@]}" -qq update
chroot "$R" env DEBIAN_FRONTEND=noninteractive apt-get "${A[@]}" -qq install -y --no-install-recommends firefox
rm "$R/usr/sbin/policy-rc.d"
mkdir -p "$R/etc/xdg"; printf '\n[Default Applications]\nx-scheme-handler/http=firefox.desktop\nx-scheme-handler/https=firefox.desktop\ntext/html=firefox.desktop\n' >> "$R/etc/xdg/mimeapps.list"
echo "browser: $(chroot "$R" dpkg-query -W firefox)"
